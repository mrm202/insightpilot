from typing import Any, Dict, List, Optional, Tuple

from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from utils.azure_openai_llm import AzureLLMFactory
from utils.logger import logger

# ---------------------------------------------------------------------------
# Keyword fast-path (unchanged from original)
# ---------------------------------------------------------------------------

# Explicitly define as a tuple
VISUALIZATION_KEYWORDS = (
    'chart', 'graph', 'plot', 'visualize', 'show', 'display',
    'diagram', 'figure', 'illustration', 'trend', 'over time',
    'timeline', 'progress', 'growth', 'historical', 'forecast',
    'prediction', 'compare', 'comparison', 'versus', 'vs',
    'difference', 'relative', 'percentage', 'proportion',
    'distribution', 'breakdown', 'by category', 'by region',
    'segmentation', 'top', 'bottom', 'ranking', 'order',
    'revenue', 'sales', 'profit', 'metrics', 'dso', 'performance'
)

# ---------------------------------------------------------------------------
# LLM structured-output schema
# ---------------------------------------------------------------------------

class _VisualizationDecision(BaseModel):
    should_visualize: bool
    reason: str


# ---------------------------------------------------------------------------
# LLM decision helper
# ---------------------------------------------------------------------------

def _llm_visualization_decision(
    query: str,
    current_tables: List[Dict[str, Any]],
    prior_tables: List[Dict[str, Any]],
    conversation_context: Optional[Dict[str, Any]] = None,
) -> Tuple[bool, str]:
    """
    Ask grok-3-mini whether the structured table data warrants a chart.

    Builds a compact prompt with column headers, row counts, and up to 3
    sample rows for current tables (prior tables: headers + row count only).
    Falls back gracefully if the LLM call fails.
    """
    current_parts: List[str] = []
    for i, table in enumerate(current_tables, start=1):
        headers = table.get("headers", [])
        rows = table.get("rows", [])
        sample = rows[:3]
        current_parts.append(
            f"Table {i}: {len(rows)} row(s), columns: {headers}\n"
            f"  Sample rows: {sample}"
        )

    prior_parts: List[str] = []
    for i, table in enumerate(prior_tables, start=1):
        headers = table.get("headers", [])
        rows = table.get("rows", [])
        prior_parts.append(
            f"Prior table {i}: {len(rows)} row(s), columns: {headers}"
        )

    current_section = "\n".join(current_parts) if current_parts else "None"
    prior_section = "\n".join(prior_parts) if prior_parts else "None"

    prompt = (
        "You are a data visualization assistant. Decide whether the result of "
        "the following database query should be rendered as a chart.\n\n"
        f"User query: {query}\n\n"
        f"Current result tables:\n{current_section}\n\n"
        f"Prior conversation tables:\n{prior_section}\n\n"
        "Decision rules:\n"
        "- Return should_visualize=true if the data has 2 or more rows/values "
        "that benefit from visual comparison (trends, rankings, distributions, "
        "comparisons across categories or time periods).\n"
        "- Return should_visualize=false for single-value results, lookup "
        "answers, or tables with only 1–2 rows that are already clear as text.\n"
        "- If only prior tables are available (no current table), return true "
        "only if the query appears to follow up on the prior visualization.\n"
        "Provide a concise reason (one sentence)."
    )

    if conversation_context:
        prompt += (
            f"\n\nConversation context:\n"
            f"- Summary: {conversation_context.get('summary', 'N/A')}\n"
            f"- Query pattern: {conversation_context.get('query_pattern', 'N/A')}\n"
            f"- Prior visualizations generated: {conversation_context.get('has_visualizations', False)}"
        )

    try:
        llm = AzureLLMFactory.create_structured_llm(
            schema=_VisualizationDecision,
            temperature=0.0,
            deployment_name="grok-3-mini",
        )
        decision: _VisualizationDecision = llm.invoke(prompt)
        logger.debug(
            f"LLM_VIZ_DECISION - should_visualize={decision.should_visualize}, "
            f"reason='{decision.reason}'"
        )
        return decision.should_visualize, decision.reason
    except Exception as exc:
        logger.warning(
            f"LLM visualization decision failed: {exc}. "
            "Falling back to data-presence heuristic."
        )
        fallback = bool(current_tables)
        return fallback, "LLM call failed; defaulted based on data presence."


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def should_visualize(
    query: str,
    sql_result: str,
    messages: Optional[List] = None,
    all_table_data: Optional[List[Dict[str, Any]]] = None,
    conversation_context: Optional[Dict[str, Any]] = None,
) -> Tuple[bool, str]:
    """
    Determine if data should be visualized.

    Uses keyword fast-paths for explicit requests, an error guard, then an
    LLM call (grok-3-mini) that reasons over the structured table_data entries
    accumulated across the session.

    Args:
        query (str): The user's original query.
        sql_result (str): The HTML/text output from the SQL agent.  Used only
            for error detection — table structure is no longer extracted from it.
        messages (list, optional): Full conversation message history from
            AgentState.  Prior HumanMessages are still scanned for explicit
            visualization keywords (fast-path).
        all_table_data (list, optional): The full accumulated ``table_data``
            list from ``AgentState``.  Each entry is a dict with keys
            ``message_id``, ``tables`` (list of ``{headers, rows}`` dicts),
            and ``chart_config``.  The last entry represents the current turn;
            all earlier entries represent prior turns.

    Returns:
        Tuple[bool, str]: (Should Visualize, Reason)
    """
    query_lower = (query or "").lower()
    result_str = str(sql_result or "")
    result_lower = result_str.lower()
    prior_messages = messages or []

    logger.debug(
        f"VIZ_POLICY_START - "
        f"Query: '{query[:50]}...', Result length: {len(result_str)}, "
        f"History messages: {len(prior_messages)}, "
        f"table_data entries: {len(all_table_data or [])}"
    )

    # 1️⃣ Explicit user request in current query (highest priority, no LLM)
    explicit_keywords = VISUALIZATION_KEYWORDS[:8]
    explicit_matches = [kw for kw in explicit_keywords if kw in query_lower]

    if explicit_matches:
        logger.debug(f"Explicit chart keywords found in query: {explicit_matches}")
        return True, (
            f"User explicitly requested a chart using keywords: "
            f"{', '.join(explicit_matches)}"
        )

    # 2️⃣ Conversation history checks (prior messages, excluding current one)
    prior_msgs = prior_messages[:-1]

    # 2a. Explicit visualization keywords in prior HumanMessages
    prior_human_texts = [
        m.content
        for m in prior_msgs
        if isinstance(m, HumanMessage) and isinstance(m.content, str)
    ]
    if prior_human_texts:
        history_lower = " ".join(prior_human_texts).lower()
        history_matches = [kw for kw in explicit_keywords if kw in history_lower]
        if history_matches:
            logger.debug(
                f"Explicit chart keywords found in conversation history: {history_matches}"
            )
            return True, (
                f"User previously requested visualization in this conversation "
                f"(keywords: {', '.join(history_matches)})"
            )

    # 3️⃣ Error detection (no LLM — avoid wasting a call on bad results)
    if any(err in result_lower for err in ["error", "no data", "failed"]):
        return False, "Result indicates an error or no data."

    # 4️⃣ Gather structured table data from the accumulated session list.
    #    The last entry is the current turn; everything before it is prior turns.
    all_entries: List[Dict[str, Any]] = all_table_data or []
    current_entry = all_entries[-1] if all_entries else {}
    prior_entries = all_entries[:-1]

    current_tables: List[Dict[str, Any]] = current_entry.get("tables", [])
    prior_tables: List[Dict[str, Any]] = [
        table
        for entry in prior_entries
        for table in entry.get("tables", [])
    ]

    if not current_tables and not prior_tables:
        logger.debug("No structured table data found in current result or history.")
        return False, "No structured table data found in current or prior results."

    # 5️⃣ LLM decision — grok-3-mini reasons over the structured data
    return _llm_visualization_decision(query, current_tables, prior_tables, conversation_context)
