from typing import Dict, Any, List, Optional, Tuple, Set
from datetime import datetime
import re
import time
import json
from html.parser import HTMLParser
from sqlalchemy import inspect, text, func, select, Table, MetaData, and_, case
from langchain_community.utilities.sql_database import SQLDatabase
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import SystemMessage, HumanMessage

from database.session import get_read_only_engine
from utils.logger import logger
from utils.azure_openai_llm import AzureLLMFactory
from .base import BaseAgent
from ..prompts import SQL_AGENT_SYSTEM_PROMPT

class SQLAgent(BaseAgent):
    """
    SQL Agent using LangGraph's prebuilt ReAct agent with optimized schema caching.
    Enhanced with dynamic column filtering based on data availability (Text2SQL Logic).
    """

    FINANCIAL_TABLES: Tuple[str, ...] = (
        "invoices",
        "accounts_receivable",
        "customers",
        "purchase_registers",
        "suppliers",
        "accounts_payable",
    )

    def __init__(self, engine=None):
        super().__init__("SQLAgent")
        self.engine = engine or get_read_only_engine()

        self.allowed_tables = list(self.FINANCIAL_TABLES)
        self._table_info_cache = None
        self._schema_string_cache = None
        self._last_cache_time = None
        self.cache_duration = 300

        # self.default_agent_runner = self._initialize_agent_runner()

        logger.info(f"SQLAgent initialized with static tables: {self.allowed_tables}")

    def _initialize_llm(self, temperature: float = 0.7):
        """
        Use lower temperature for SQL generation precision.
        Factory will override to 1.0 if reasoning model is detected.
        """
        return AzureLLMFactory.create_llm(temperature=0.2)

    def _get_clean_table_info(self, table_names: List[str], active_columns_map: Dict[str, List[str]] = None) -> Dict[str, str]:
        """
        Get enhanced schema information (DDL + Sample Data) for SQLToolkit.
        Args:
            table_names: List of tables to include.
            active_columns_map: Optional Dictionary {table_name: [list_of_valid_columns]}.
                                If provided, ONLY these columns will appear in the DDL.
        """
        # If no active column filtering is requested, use cache
        if active_columns_map is None and self._table_info_cache and self._last_cache_time and \
           (time.time() - self._last_cache_time < self.cache_duration):
            return self._table_info_cache

        logger.info(f"Generating schema DDL for {len(table_names)} tables (Filtered: {active_columns_map is not None})...")

        custom_table_info = {}
        inspector = inspect(self.engine)

        with self.engine.connect() as connection:
            for table in table_names:
                try:
                    columns = inspector.get_columns(table)
                    column_defs = []

                    # Determine allowed columns for this table
                    allowed_cols_set = None
                    if active_columns_map and table in active_columns_map:
                        allowed_cols_set = set(active_columns_map[table])

                    for col in columns:
                        col_name = col['name']
                        # FILTER: Skip metadata columns
                        if col_name == "_metadata":
                            continue

                        # FILTER: Skip columns not in active list (if filtering is enabled)
                        if allowed_cols_set is not None and col_name not in allowed_cols_set:
                            continue

                        col_str = f"{col_name} {col['type']}"
                        if not col.get('nullable', True):
                            col_str += " NOT NULL"
                        if col.get('comment'):
                            col_str += f" -- {col['comment']}"
                        column_defs.append(col_str)

                    # If filtering removed all columns, skip table or warn
                    if not column_defs:
                        logger.warning(f"Table {table} has no active columns after filtering. Skipping DDL generation.")
                        continue

                    ddl = f"CREATE TABLE {table} (\n  " + ",\n  ".join(column_defs)

                    # Add Primary Key
                    try:
                        pk = inspector.get_pk_constraint(table)
                        if pk and pk['constrained_columns']:
                            # Only include PK if all PK cols are active/visible
                            pk_cols = pk['constrained_columns']
                            if allowed_cols_set is None or all(c in allowed_cols_set for c in pk_cols):
                                ddl += f",\n  PRIMARY KEY ({', '.join(pk_cols)})"
                    except Exception as e:
                        logger.debug(f"No primary key for {table}: {e}")

                    ddl += "\n);"

                    # Add Sample Data
                    try:
                        # Fetch sample only for valid columns
                        select_cols = "*"
                        if allowed_cols_set:
                            select_cols = ", ".join([f'"{c}"' for c in allowed_cols_set])

                        sample_query = text(f'SELECT {select_cols} FROM "{table}" LIMIT 2')
                        sample_result = connection.execute(sample_query)
                        rows = []
                        for row in sample_result.mappings():
                            row_dict = dict(row)
                            if "_metadata" in row_dict:
                                del row_dict["_metadata"]
                            rows.append(row_dict)

                        if rows:
                            sample_str = "\n".join([str(row) for row in rows])
                            ddl += f"\n/* Sample Data:\n{sample_str}\n*/"
                    except Exception as e:
                        ddl += f"\n-- Could not fetch sample data: {e}"

                    custom_table_info[table] = ddl

                except Exception as e:
                    logger.warning(f"Failed to get schema for {table}: {e}")

        # Update cache ONLY if this was a generic request (no filtering)
        if active_columns_map is None:
            self._table_info_cache = custom_table_info

        return custom_table_info

    def _get_full_schema_context(self, table_names: List[str], active_columns_map: Dict[str, List[str]] = None) -> str:
        """
        Generate detailed schema text for System Prompt.
        Respects active_columns_map to hide empty/null columns.
        """
        # Return cache if generic request
        if active_columns_map is None and self._schema_string_cache and self._last_cache_time and \
           (time.time() - self._last_cache_time < self.cache_duration):
            return self._schema_string_cache

        inspector = inspect(self.engine)
        schema_parts = []

        for table in table_names:
            try:
                columns = inspector.get_columns(table)
                try:
                    table_comment = inspector.get_table_comment(table)
                    t_comment_text = table_comment.get('text') if table_comment else None
                except (AttributeError, NotImplementedError):
                    t_comment_text = None

                table_header = f"TABLE: {table}"
                if t_comment_text:
                    table_header += f" -- Comment: {t_comment_text}"

                # Determine allowed columns
                allowed_cols_set = None
                if active_columns_map and table in active_columns_map:
                    allowed_cols_set = set(active_columns_map[table])

                col_defs = []
                for col in columns:
                    if col['name'] == "_metadata":
                        continue

                    # Filtering Logic
                    if allowed_cols_set is not None and col['name'] not in allowed_cols_set:
                        continue

                    col_name = col['name']
                    col_type = str(col['type'])
                    col_comment = col.get('comment')

                    col_def = f" - {col_name} ({col_type})"
                    if col_comment:
                        col_def += f" -- {col_comment}"
                    if col.get('primary_key'):
                        col_def += " [PK]"

                    col_defs.append(col_def)

                if col_defs:
                    schema_parts.append(f"{table_header}\n" + "\n".join(col_defs))

            except Exception as e:
                logger.warning(f"Failed to inspect full details for table {table}: {e}")
                continue

        full_text = "\n\n".join(schema_parts)
        if active_columns_map is None:
            self._schema_string_cache = full_text
        return full_text

    def _initialize_agent_runner(
        self,
        active_columns_map: Dict[str, List[str]] = None,
        conversation_context: Optional[Dict] = None,
    ):
        # Get filtered or generic table info (DDL)
        clean_table_info = self._get_clean_table_info(self.allowed_tables, active_columns_map)

        # Get filtered or generic full context (Text)
        full_schema_context = self._get_full_schema_context(self.allowed_tables, active_columns_map)

        system_instructions = SQL_AGENT_SYSTEM_PROMPT.format(
            table_list=", ".join(self.allowed_tables),
            schema_context=full_schema_context
        )

        system_instructions += f"""
        DATABASE CONTEXT:
        - Total Accessible Tables: {len(self.allowed_tables)}
        - Database Dialect: {self.engine.dialect.name}

        CRITICAL RULES:
        1. Analyze schema before generating SQL.
        2. Use LIMIT 10 if no limit specified.
        3. Format money in AED.
        4. OUTPUT FORMAT: Your final answer MUST be valid HTML. Use <table> with border="1" for any data display.
           - Do NOT include any text explaining the formula or process.
           - Do NOT include markdown blocks.

        ### COMPLEX CALCULATION PROTOCOLS (MUST FOLLOW FOR ACCURACY):

        1. PARETO / CONCENTRATION / 80-20 ANALYSIS:
           If the user asks "Do X% of customers represent Y% of AR?" or similar concentration questions, you MUST NOT guess. You MUST execute the following calculation logic in your SQL:

           Step A: Calculate TOTAL AR for the entire portfolio (Denominator).
           Step B: Calculate AR per Customer and Order by AR DESC.
           Step C: Calculate the cutoff for the Top X% of customers (Count * X/100).
           Step D: Sum the AR of those specific Top X% customers (Numerator).
           Step E: Result = Numerator / Denominator.

           Example Logic for "Top 20% of customers":
           WITH CustomerAR AS (
               SELECT customer_id, SUM(balance_due) as cust_ar
               FROM accounts_receivable GROUP BY customer_id
           ),
           RankedAR AS (
               SELECT cust_ar,
                      PERCENT_RANK() OVER (ORDER BY cust_ar DESC) as pct_rank
               FROM CustomerAR
           )
           SELECT
               SUM(cust_ar) FILTER (WHERE pct_rank <= 0.20) as top_20_ar,
               SUM(cust_ar) as total_ar,
               (SUM(cust_ar) FILTER (WHERE pct_rank <= 0.20) / SUM(cust_ar)) * 100 as concentration_pct
           FROM RankedAR;

           Always provide the exact calculated percentage in your answer.
        """

        if conversation_context:
            system_instructions += f"""
        CONVERSATION CONTEXT:
        Summary: {conversation_context.get('summary', 'N/A')}
        Active topics: {', '.join(conversation_context.get('active_topics', []))}
        Query pattern: {conversation_context.get('query_pattern', 'N/A')}
        Prior data results exist: {conversation_context.get('has_data_results', False)}

        IMPORTANT: The user may reference data from previous queries using phrases like
        "this table", "the data", "those results", "add more to this". Use the conversation
        context above to understand what they are referring to.
        """

        try:
            # Create LLM HERE (local variable)
            llm = AzureLLMFactory.create_llm(temperature=0.2)

            sql_db = SQLDatabase(
                self.engine,
                include_tables=self.allowed_tables,
                sample_rows_in_table_info=0,
                custom_table_info=clean_table_info,
                view_support=False
            )

            toolkit = SQLDatabaseToolkit(db=sql_db, llm=llm)
            tools = toolkit.get_tools()

            agent_runner = create_react_agent(
                llm,
                tools,
                prompt=SystemMessage(content=system_instructions)
            )

            return agent_runner

        except Exception as e:
            logger.error(f"Failed to create SQL agent runner: {e}")
            return None

    def _analyze_temporal_context(self, query: str) -> Dict[str, Any]:
        """
        Uses LLM to extract the time period from the query.
        Returns: { 'has_period': bool, 'start_date': str, 'end_date': str }
        """
        prompt = f"""
        Analyze the following user query and extract the specific date range or time period mentioned.
        Query: "{query}"

        Identify the Start Date and End Date in 'YYYY-MM-DD' format.
        If the query refers to "Q1 2024", return 2024-01-01 and 2024-03-31.
        If it says "last month", calculate based on current date {datetime.now().strftime('%Y-%m-%d')}.
        If NO specific time period is mentioned, return nulls.

        Return JSON: {{ "has_period": boolean, "start_date": "YYYY-MM-DD" or null, "end_date": "YYYY-MM-DD" or null }}
        """
        try:
            llm = AzureLLMFactory.create_llm(temperature=0.2)
            response = llm.invoke(prompt)
            content = response.content.replace('```json', '').replace('```', '').strip()
            return json.loads(content)
        except Exception as e:
            logger.warning(f"Temporal analysis failed: {e}")
            return {"has_period": False}

    def _identify_date_column(self, table: str, columns: List[str]) -> Optional[str]:
        """
        Uses LLM to identify the best date column for filtering.
        """
        prompt = f"""
        Analyze the table '{table}' with columns: {json.dumps(columns)}.
        Identify the single best DATE or TIMESTAMP column to use for filtering data by a time period (e.g., creation date, transaction date).
        Return ONLY the column name. If no suitable column exists, return 'None'. Do not output markdown or explanations.
        """
        try:
            llm = AzureLLMFactory.create_llm(temperature=0.2)
            response = llm.invoke(prompt)
            col_name = response.content.strip().replace("'", "").replace('"', "").replace("`", "")
            if col_name.lower() == 'none' or col_name not in columns:
                return None
            return col_name
        except Exception as e:
            logger.warning(f"LLM date column identification failed for {table}: {e}")
            return None

    def _get_active_columns_for_period(self, start_date: str, end_date: str) -> Dict[str, List[str]]:
        """
        Queries each allowed table to find columns that are NOT NULL and NOT EMPTY within the given period.
        Uses LLM to identify date columns dynamically to avoid hardcoding.
        Returns: Dictionary of {table_name: [list_of_valid_column_names]}
        """
        active_columns_map = {}
        inspector = inspect(self.engine)
        logger.info(f"Filtering columns for period: {start_date} to {end_date}")

        # 1. Gather column info for all tables
        table_columns = {}
        for table in self.allowed_tables:
            try:
                columns_info = inspector.get_columns(table)
                table_columns[table] = columns_info
            except Exception as e:
                logger.warning(f"Failed to inspect columns for {table}: {e}")

        # 2. Identify Date Columns sequentially using LLM
        tables_to_process = []
        date_cols = []
        for table, columns_info in table_columns.items():
            col_names = [c['name'] for c in columns_info]
            tables_to_process.append(table)
            date_cols.append(self._identify_date_column(table, col_names))

        table_date_map = dict(zip(tables_to_process, date_cols))

        # 3. Build and execute counting queries
        with self.engine.connect() as conn:
            for table in tables_to_process:
                try:
                    date_col = table_date_map.get(table)
                    columns_info = table_columns[table]

                    # If no date column identified by LLM, skip filtering (keep all columns)
                    if not date_col:
                        active_columns_map[table] = [c['name'] for c in columns_info]
                        continue

                    # Build Query to count non-null/non-empty values for each column
                    select_exprs = []
                    col_names_checked = []

                    for col in columns_info:
                        c_name = col['name']
                        c_type = str(col['type']).lower()
                        col_names_checked.append(c_name)

                        # Logic: Count 1 if (NOT NULL) AND (Not Empty String if string type)
                        if 'char' in c_type or 'text' in c_type or 'string' in c_type:
                            # Count non-null AND non-empty strings
                            expr = func.count(case((and_(text(f'"{c_name}" IS NOT NULL'), text(f'CAST("{c_name}" AS TEXT) != \'\'')), 1)))
                        else:
                            # Just count non-nulls for numbers/dates
                            expr = func.count(text(f'"{c_name}"'))

                        select_exprs.append(expr.label(f"count_{c_name}"))

                    if not select_exprs:
                        continue

                    query = select(*select_exprs).select_from(text(f'"{table}"')).where(
                        and_(text(f'"{date_col}" >= :start'), text(f'"{date_col}" <= :end'))
                    )

                    result = conn.execute(query, {"start": start_date, "end": end_date}).fetchone()

                    # 4. Filter Columns
                    valid_cols = []
                    if result:
                        for idx, count_val in enumerate(result):
                            if count_val > 0:
                                valid_cols.append(col_names_checked[idx])

                    # Optimization: If NO columns have data (count=0 for all), table is empty for period.
                    # If we hide all columns, the agent sees an empty table schema (or just PK) and fails
                    # to generate a query like "SELECT SUM(total_amount)..." because it thinks the column doesn't exist.
                    # FIX: Fallback to ALL columns so the agent can still query the table (and get 0/Null).
                    if not valid_cols:
                        valid_cols = [c['name'] for c in columns_info]

                    active_columns_map[table] = valid_cols

                except Exception as e:
                    logger.warning(f"Column filtering failed for table {table}: {e}")
                    # Fallback: include all
                    active_columns_map[table] = [c['name'] for c in table_columns.get(table, [])]

        return active_columns_map

    def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        start_time = datetime.now()
        query = input_data.get("query", "")
        conversation_context = input_data.get("conversation_context")
        runner_to_use = None

        try:
            temporal_context = self._analyze_temporal_context(query)

            if temporal_context.get("has_period") and temporal_context.get("start_date"):
                start_date = temporal_context["start_date"]
                end_date = temporal_context["end_date"]

                logger.info(f"Temporal context detected: {start_date} to {end_date}. Generating dynamic schema...")

                active_columns = self._get_active_columns_for_period(start_date, end_date)

                runner_to_use = self._initialize_agent_runner(
                    active_columns_map=active_columns,
                    conversation_context=conversation_context,
                )

            else:
                runner_to_use = self._initialize_agent_runner(
                    conversation_context=conversation_context,
                )

        except Exception as e:
            logger.error(f"Dynamic schema generation failed: {e}. Falling back to default.")
            runner_to_use = self._initialize_agent_runner(
                conversation_context=conversation_context,
            )

        if not runner_to_use:
            return {
                "success": False,
                "error": "Agent runner initialization failed",
                "result": "<p style='color:red'>Database agent could not be started.</p>",
            }

        try:
            invoke_result = runner_to_use.invoke(
                {"messages": [HumanMessage(content=query)]}
            )
            messages = invoke_result.get("messages", [])
            final_message = messages[-1] if messages else None
            response_text = getattr(final_message, "content", "") if final_message else ""

            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            has_data = bool(response_text and len(response_text.strip()) > 10)

            return {
                "success": True,
                "result": response_text,
                "has_data": has_data,
                "execution_time_ms": duration_ms,
                "row_count": self._extract_row_count(response_text),
                "sql_generated": [],
                "table_data": self._extract_table_data(response_text),
            }

        except Exception as e:
            logger.error(f"SQLAgent execution error: {e}", exc_info=True)
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            return {
                "success": False,
                "error": str(e),
                "result": f"<p style='color:red'>I encountered an error while processing your request: {e}</p>",
                "execution_time_ms": duration_ms,
            }

    def _extract_row_count(self, result: str) -> int:
        """
        Extract row count from textual result.
        """
        if not result:
            return 0

        patterns = [
            r'(\d+)\s+rows?\b',
            r'\[\s*(\d+)\s+rows?\s*\]',
            r'Returned\s+(\d+)\s+rows?',
        ]

        for pattern in patterns:
            match = re.search(pattern, result, re.IGNORECASE)
            if match:
                try:
                    return int(match.group(1))
                except ValueError:
                    continue
        return 0

    def _extract_table_data(self, html_str: str) -> List[Dict[str, Any]]:
        """
        Parse HTML tables from the LLM response and return structured data.

        Returns a list of table dicts, each with:
          - "headers": list of column name strings
          - "rows": list of dicts mapping header -> cell value
        Returns an empty list if no tables are found or parsing fails.
        """
        if not html_str:
            return []

        class _TableParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.tables: List[Dict[str, Any]] = []
                self._current_headers: List[str] = []
                self._current_rows: List[Dict[str, Any]] = []
                self._current_row_cells: Optional[List[Tuple[str, bool]]] = None  # (text, is_header)
                self._cell_parts: Optional[List[str]] = None
                self._is_header_cell: bool = False
                self._in_table: bool = False

            def handle_starttag(self, tag, attrs):
                if tag == "table":
                    self._in_table = True
                    self._current_headers = []
                    self._current_rows = []
                elif tag == "tr" and self._in_table:
                    self._current_row_cells = []
                elif tag in ("th", "td") and self._current_row_cells is not None:
                    self._cell_parts = []
                    self._is_header_cell = (tag == "th")

            def handle_endtag(self, tag):
                if tag == "table" and self._in_table:
                    self.tables.append({
                        "headers": self._current_headers,
                        "rows": self._current_rows,
                    })
                    self._in_table = False
                elif tag == "tr" and self._current_row_cells is not None:
                    row_cells = self._current_row_cells
                    self._current_row_cells = None
                    if not row_cells:
                        return
                    texts = [c[0] for c in row_cells]
                    is_header_row = all(c[1] for c in row_cells)
                    if is_header_row:
                        self._current_headers = texts
                    else:
                        if self._current_headers:
                            row_dict = {
                                self._current_headers[i] if i < len(self._current_headers) else f"col_{i}": v
                                for i, v in enumerate(texts)
                            }
                        else:
                            row_dict = {f"col_{i}": v for i, v in enumerate(texts)}
                        self._current_rows.append(row_dict)
                elif tag in ("th", "td") and self._cell_parts is not None:
                    text = "".join(self._cell_parts).strip()
                    if self._current_row_cells is not None:
                        self._current_row_cells.append((text, self._is_header_cell))
                    self._cell_parts = None

            def handle_data(self, data):
                if self._cell_parts is not None:
                    self._cell_parts.append(data)

        try:
            parser = _TableParser()
            parser.feed(html_str)
            return parser.tables
        except Exception as e:
            logger.warning(f"_extract_table_data failed: {e}")
            return []
