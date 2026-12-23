"""
Graph state definitions and state-inspection utilities.
"""
from typing import TypedDict, Annotated, Optional, Dict, Any, List
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
import operator


def merge_dicts(a: Optional[Dict[str, Any]], b: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Merge two dictionaries"""
    if a is None:
        return b if b is not None else {}
    if b is None:
        return a
    return {**a, **b}

def replace_string(a: Optional[str], b: Optional[str]) -> str:
    """Last-write-wins reducer for strings to prevent concurrent update errors"""
    return b

def merge_table_data(
    current: List[Dict[str, Any]],
    update: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Reducer for the cumulative table_data list.

    Handles two kinds of updates:
    - Regular entries (no ``_update_latest`` key): appended to the list as a
      new SQL-result record ``{message_id, tables, chart_config}``.
    - Update entries (``_update_latest: True``): merged into the last existing
      entry instead of appended.  Used by the chart agent to attach
      ``chart_config`` to the entry that was just produced by the SQL agent.
    """
    result: List[Dict[str, Any]] = list(current or [])
    for item in (update or []):
        if item.get("_update_latest") and result:
            last = dict(result[-1])
            last.update({k: v for k, v in item.items() if k != "_update_latest"})
            result[-1] = last
        else:
            result.append({k: v for k, v in item.items() if k != "_update_latest"})
    return result


# ── Documentation TypedDict for context_data shape ────────

class ContextDataShape(TypedDict, total=False):
    """
    Expected shape of the context_data dict passed from service.py to the graph.
    Documentation only — not enforced at runtime.
    """
    previous_queries: List[str]
    session_turn_count: int
    previous_agent: Optional[str]
    previous_response_snippet: Optional[str]
    prior_table_data: List[Dict[str, Any]]
    current_message_id: str


# ── Graph State ───────────────────────────────────────────

class AgentState(TypedDict):
    """State definition for the agent graph."""
    messages: Annotated[List[BaseMessage], add_messages]
    query: str
    user_id: str
    session_id: str
    context_data: Optional[Dict[str, Any]]
    sql_result: Optional[str]
    table_data: Annotated[List[Dict[str, Any]], merge_table_data]
    should_visualize: bool
    visualization_reason: Optional[str]
    chart_config: Optional[Dict[str, Any]]
    metadata: Annotated[Dict[str, Any], merge_dicts]
    response: Annotated[Optional[str], replace_string]
    error: Optional[str]
    guardrail_triggered: bool
    conversation_context: Optional[Dict[str, Any]]
    agent_logs: Annotated[List[Dict[str, Any]], operator.add]
