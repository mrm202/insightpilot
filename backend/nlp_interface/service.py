# nlp_interface/service.py - Optimized version with enhanced logging
import json
import uuid
from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy import desc, inspect
import time
from langchain_core.messages import HumanMessage, SystemMessage

from utils.logger import logger
from .graph.workflow import run_agent
from .models import NLPQueryLog, ConversationSession, ChatMessage, FinancialTableMetadata
from .schemas import NLPQuery, ChartData
from .prompts import ERROR_RESPONSES
from utils.azure_openai_llm import AzureLLMFactory

class NLPService:
    """
    Optimized NLP Service with better caching and reduced redundancy.
    """

    def __init__(self, db: Session):
        self.db = db
        # self._initialize_components()
        self._database_schema_cache = None
        self._last_cache_time = None
        self.cache_duration = 300

    def ensure_chat_session(self, session_id: str, user_id: str) -> ConversationSession:
        """
        Ensure conversation session exists in DB. Called by process_nlp_query endpoint.
        """
        session = self.db.query(ConversationSession).filter(
            ConversationSession.id == session_id
        ).first()

        if not session:
            logger.info(f"Creating new conversation session: {session_id}")
            session = ConversationSession(
                id=session_id,
                user_id=user_id,
                created_by=user_id,
                is_active=True,
                turn_count=0,
            )
            self.db.add(session)
            self.db.commit()
        else:
            logger.info(f"Using existing conversation session: {session_id}")
        return session

    def save_chat_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: Dict[str, Any] = None,
        message_uuid: str = None,
        routed_to: str = None,
        message_order: int = 0,
    ) -> Optional[int]:
        """
        Save chat message to database.
        Called by process_nlp_query endpoint to save user message.
        Also called by execute_query_for_task to save AI response message.
        """
        try:
            session = self.db.query(ConversationSession).filter(
                ConversationSession.id == session_id
            ).first()

            if not session:
                logger.warning(f"Session {session_id} not found when saving {role} message")
                return None

            chat_message = ChatMessage(
                session_id=session_id,
                role=role,
                content=content,
                message_order=message_order,
                message_uuid=message_uuid,
                routed_to=routed_to,
                chat_metadata=metadata or {},
                created_at=datetime.utcnow()
            )

            self.db.add(chat_message)
            self.db.commit()
            return chat_message.id

        except Exception as e:
            self.db.rollback()
            return None

    def _build_response(self, agent_result: Dict[str, Any], start_time: datetime) -> Dict[str, Any]:
        """
        Build standardized response from agent result.
        """
        processing_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)

        response_data = {
            "response": agent_result.get("response", ""),
            "confidence_score": agent_result.get("metadata", {}).get("confidence", 0.9),
            "intent": agent_result.get("metadata", {}).get("intent", "general_query"),
            "entities": agent_result.get("metadata", {}).get("entities", []),
            "conversation_id": agent_result.get("session_id"),
            "processing_time_ms": processing_time_ms,
            "timestamp": datetime.now().isoformat(),
            "success": agent_result.get("success", True)
        }

        if agent_result.get("sql_result"):
            response_data["sql_result"] = agent_result["sql_result"]

        if agent_result.get("table_data") is not None:
            response_data["table_data"] = agent_result["table_data"]

        if agent_result.get("chart_config"):
            chart_model = ChartData(
                chart_type=agent_result["chart_config"].get("chart_type", "bar"),
                data=agent_result["chart_config"].get("data", []),
                config=agent_result["chart_config"].get("config"),
                summary=agent_result["chart_config"].get("summary", "")
            )

            response_data["chart"] = chart_model.model_dump()
            logger.info(
                f"Chart included in response: "
                f"{agent_result['chart_config'].get('chart_type')}"
            )

        if agent_result.get("error"):
            response_data["error"] = agent_result["error"]

        return response_data

    def _load_database_schema(self) -> Dict[str, Any]:
        """
        Load database schema with caching.
        """
        # Return cached schema if valid
        if self._database_schema_cache and self._last_cache_time and \
           (datetime.now().timestamp() - self._last_cache_time < self.cache_duration):
            logger.debug("Returning cached database schema")
            return self._database_schema_cache

        logger.info("Loading database schema...")
        try:
            # Try to get schema from FinancialTableMetadata
            schema_records = self.db.query(FinancialTableMetadata).all()

            if schema_records:
                logger.info(f"Found {len(schema_records)} schema records in FinancialTableMetadata")
                schema = {}
                for record in schema_records:
                    if record.column_name == "_metadata":
                        continue

                    if record.table_name not in schema:
                        schema[record.table_name] = []
                    schema[record.table_name].append({
                        "column_name": record.column_name,
                        "data_type": record.data_type,
                        "is_nullable": record.is_nullable,
                        "is_primary_key": record.is_primary_key,
                        "description": record.description,
                        "sample_data": record.sample_data
                    })
                self._database_schema_cache = schema
                self._last_cache_time = datetime.now().timestamp()
                logger.info(f"Loaded schema for {len(schema)} tables from metadata table")
                return schema

            # Fallback: inspect database directly
            logger.info("Falling back to direct database inspection")
            from database.session import get_read_only_engine
            engine = get_read_only_engine()
            inspector = inspect(engine)

            schema = {}
            tables_to_check = inspector.get_table_names()[:50]
            logger.info(f"Direct inspection found {len(tables_to_check)} tables to check")

            for table_name in tables_to_check:
                if table_name.startswith('sqlite_') or table_name in ['alembic_version']:
                    continue

                columns = []
                try:
                    for column in inspector.get_columns(table_name):
                        # FILTER: Skip metadata columns
                        if column['name'] == "_metadata":
                            continue

                        columns.append({
                            "column_name": column['name'],
                            "data_type": str(column['type']),
                            "is_nullable": column.get('nullable', True),
                            "is_primary_key": column.get('primary_key', False)
                        })

                    if columns:
                        schema[table_name] = columns
                        logger.debug(f"Added schema for table: {table_name} ({len(columns)} columns)")

                except Exception as e:
                    logger.warning(f"Failed to inspect columns for table {table_name}: {e}")
                    continue

            self._database_schema_cache = schema
            self._last_cache_time = datetime.now().timestamp()
            logger.info(f"Loaded schema for {len(schema)} tables via direct inspection")
            return schema

        except Exception as e:
            logger.error(f"Failed to load database schema: {e}")
            return {}

    def _get_schema_context(self) -> Dict[str, Any]:
        """
        Get database schema context for agents.
        """
        schema = self._load_database_schema()

        formatted_schema = {}
        for table_name, columns in schema.items():
            formatted_schema[table_name] = {
                "columns": columns,
                "primary_keys": [col["column_name"] for col in columns if col.get("is_primary_key")]
            }

        schema_context = {
            "tables": formatted_schema,
            "total_tables": len(formatted_schema),
            "essential_tables": ['invoices', 'accounts_receivable', 'customers', 'sales_orders']
        }

        logger.debug(f"Schema context prepared: {len(formatted_schema)} tables")
        return schema_context

    def _get_available_tables(self) -> List[str]:
        """
        Get list of available tables.
        """
        schema = self._load_database_schema()
        tables = list(schema.keys())
        logger.debug(f"Available tables: {len(tables)} tables")
        return tables

    def _create_error_response(self, e: Exception) -> Dict[str, Any]:
        """
        Create standardized error response.
        """
        error_message = str(e)
        logger.error(f"Creating error response: {error_message}")

        if "timeout" in error_message.lower():
            error_response = ERROR_RESPONSES.get("timeout")
        elif "database" in error_message.lower() or "connection" in error_message.lower():
            error_response = "Database connection issue."
        else:
            error_response = ERROR_RESPONSES.get("general")

        return {
            "response": error_response,
            "confidence_score": 0.0,
            "intent": "error",
            "timestamp": datetime.now().isoformat(),
            "success": False
        }

    def _generate_session_title(
        self,
        session_id: str,
        query_text: str,
        response_text: str,
    ) -> None:
        """Generate and persist a concise session title. Only called when title is None."""
        try:
            llm = AzureLLMFactory.create_llm(
                temperature=0.3,
                streaming=False,
                request_timeout=15,
                deployment_name="grok-3-mini",
            )
            prompt_messages = [
                SystemMessage(content=(
                    "You are a concise assistant. Given a user query and a response, "
                    "produce a session title of 3 to 7 words that captures the topic. "
                    "Return ONLY the title text — no quotes, no punctuation at the end, "
                    "no explanation."
                )),
                HumanMessage(content=(
                    f"User query: {query_text[:300]}\n\n"
                    f"Assistant response (excerpt): {response_text[:500]}\n\n"
                    "Title:"
                )),
            ]
            result = llm.invoke(prompt_messages)
            title = result.content.strip()[:255]

            if title:
                session = self.db.query(ConversationSession).filter(
                    ConversationSession.id == session_id
                ).first()
                if session and session.session_title is None:
                    session.session_title = title
                    self.db.commit()
                    logger.info(f"Session title generated for {session_id}: '{title}'")

        except Exception as e:
            logger.warning(f"Session title generation failed for {session_id}: {e}")

    def execute_query_for_task(
        self,
        user_id: str,
        session_id: str,
        query_text: str,
        turn_count: int = 0,
    ) -> Dict[str, Any]:
        """
        Run the LangGraph agent and persist the assistant response.
        Called by the Celery background task; the user message is already
        saved by the router before the task is enqueued.
        """
        start_time = datetime.now()

        # Get all previous messages in this session
        history_messages = self.db.query(ChatMessage).filter(
            ChatMessage.session_id == session_id
            ).order_by(
                ChatMessage.message_order
            ).all()

        # Extract previous-turn context for intent-aware routing
        previous_agent = None
        previous_response_snippet = None
        for msg in reversed(history_messages):
            if msg.role == "assistant":
                previous_agent = msg.routed_to
                previous_response_snippet = msg.content[:200] if msg.content else None
                break

        # Reconstruct prior table_data by collecting each turn's single entry.
        prior_table_data = []
        for msg in history_messages:
            if msg.role == "assistant":
                turn_entry = (msg.chat_metadata or {}).get("table_data")
                if turn_entry is not None:
                    prior_table_data.append(turn_entry)

        # Pre-generate a UUID that ties the table_data entry (written by the
        # SQL agent node) to the assistant ChatMessage we are about to save.
        current_message_id = str(uuid.uuid4())

        # Build the context object for the langgraph agent
        context = {
            "previous_queries": [msg.content for msg in history_messages if msg.role == "user"],
            "session_turn_count": len(history_messages),
            "previous_agent": previous_agent,
            "previous_response_snippet": previous_response_snippet,
            "prior_table_data": prior_table_data,
            "current_message_id": current_message_id,
        }

        logger.info(f"[Task] Starting LangGraph agent for session {session_id}")
        agent_result = run_agent(
            query=query_text,
            user_id=user_id,
            session_id=session_id,
            context=context,
            conversation_history=history_messages,
        )

        # Determine routing decision for this turn
        routed_to_value = (
            "guardrail_node" if agent_result.get("metadata", {}).get("guardrail_triggered")
            else "sql_agent" if agent_result.get("sql_result") is not None
            else "general_agent"
        )

        # Extract only the current turn's table_data entry (not the full cumulative list)
        current_turn_table_data = None
        result_table_data = agent_result.get("table_data", [])
        if result_table_data:
            for entry in reversed(result_table_data):
                if entry.get("message_id") == current_message_id:
                    current_turn_table_data = entry
                    break
            if current_turn_table_data is None:
                current_turn_table_data = result_table_data[-1] if result_table_data else None

        # Save assistant response with per-message metadata only
        self.save_chat_message(
            session_id,
            "assistant",
            agent_result.get("response", ""),
            metadata={
                "chart_config": agent_result.get("chart_config"),
                "table_data": current_turn_table_data,
            },
            message_uuid=current_message_id,
            routed_to=routed_to_value,
            message_order=turn_count * 2 + 1,
        )

        # Update session turn count
        session = self.db.query(ConversationSession).filter(
            ConversationSession.id == session_id
        ).first()
        if session:
            session.turn_count = turn_count + 1
            session.updated_at = datetime.utcnow()
            self.db.commit()

            # Auto-generate title on the very first completed turn
            if session.session_title is None:
                self._generate_session_title(
                    session_id=session_id,
                    query_text=query_text,
                    response_text=agent_result.get("response", ""),
                )

        result = self._build_response(agent_result, start_time)
        result["conversation_id"] = session_id
        return result

    def get_session_stats(self) -> Dict[str, Any]:
        """Get statistics about conversation sessions and queries."""
        total_sessions = self.db.query(ConversationSession).count()
        active_sessions = self.db.query(ConversationSession).filter(
            ConversationSession.is_active == True
        ).count()
        total_messages = self.db.query(ChatMessage).count()
        total_queries = self.db.query(NLPQueryLog).count()
        confidence_scores = [
            row[0] for row in self.db.query(NLPQueryLog.confidence_score).filter(
                NLPQueryLog.confidence_score.isnot(None)
            ).all()
        ]
        avg_confidence = (
            sum(confidence_scores) / len(confidence_scores)
            if confidence_scores else 0.0
        )
        return {
            "total_sessions": total_sessions,
            "active_sessions": active_sessions,
            "total_messages": total_messages,
            "total_queries": total_queries,
            "average_confidence": round(float(avg_confidence), 3),
            "available_tables": len(self._get_available_tables()),
        }

    @property
    def database_schema(self) -> Dict[str, Any]:
        """
        Property accessor for database schema with caching.
        """
        return self._load_database_schema()
