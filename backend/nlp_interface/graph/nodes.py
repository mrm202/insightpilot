# nlp_interface/graph/nodes.py
"""
LangGraph Nodes Module - Graph node functions for the InsightPilot agent workflow.
"""
from typing import Dict, Any, Optional, List
from datetime import datetime
import time
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
from pprint import pformat

from utils.logger import logger
from utils.azure_openai_llm import AzureLLMFactory
from database.session import engine
from ..tools import (
    SQLQueryTool,
    ChartAnalysisTool,
    should_visualize
)
from .state import AgentState
from .router import execute_routing_pipeline

# ── Memory Compression Schema ────────────────────────────

class CompressedContext(BaseModel):
    """Structured output schema for conversation context compression."""
    summary: str = Field(
        description=(
            "2-3 sentence summary capturing the user's goals, "
            "key questions asked, and findings so far."
        )
    )
    active_topics: List[str] = Field(
        description=(
            "Active financial topics being explored (e.g., "
            "'accounts receivable aging', 'top customers by revenue'). Max 5."
        )
    )
    query_pattern: str = Field(
        description=(
            "Dominant query pattern: 'exploration' (new/broad questions), "
            "'drill_down' (deeper into same topic), 'comparison' (comparing data), "
            "'trend_analysis' (temporal patterns), 'conceptual' (knowledge questions)."
        )
    )


_CONTEXT_COMPRESSION_PROMPT = """\
You are a context compression agent for a financial analytics AI assistant.

Your job is to analyze a conversation history between a user and the assistant and produce a concise structured summary that preserves the key analytical context needed for follow-up queries.

Focus on the USER'S BUSINESS INTENT and the DATA ANALYSIS being performed.

Important rules:
- Prioritize the **most recent turns** when determining the current focus.
- Ignore greetings, small talk, or meta questions unrelated to financial analysis.
- Infer intent from both **user queries and the assistant's results** (tables, metrics, charts).
- Prefer **specific financial topics** over generic ones.
- Do NOT repeat the conversation verbatim.
- The output must remain concise but preserve analytical context.

Return exactly three fields:

1. summary
A concise 2–3 sentence description capturing:
- the user's main analytical goal
- the key financial questions asked
- what insights, tables, or charts have already been produced.

Focus on **what the user is trying to understand about their financial data**.

2. active_topics
A list of up to 5 precise financial analysis topics currently being explored.

Guidelines:
- Prefer concrete analytical topics.
- Include entities or metrics when possible.

Good examples:
- "accounts receivable aging distribution"
- "overdue invoices by customer"
- "top customers by revenue"
- "DSO trend by month"
- "invoice aging buckets"

Avoid vague topics like:
- "finance"
- "customers"
- "revenue"

3. query_pattern
Determine the dominant analytical pattern across the session.

Choose exactly ONE of the following:

exploration  
User is discovering information broadly or asking initial overview questions.

drill_down  
User is progressively narrowing focus within the same dataset or topic.

comparison  
User compares entities, segments, customers, time periods, or categories.

trend_analysis  
User is analyzing time-based patterns or changes over time.

conceptual  
User asks definitions or conceptual financial questions without retrieving data.

If multiple patterns appear, select the **dominant pattern in the most recent turns**.

CONVERSATION HISTORY:
{history_block}
"""


def _compress_conversation_context(
    context_data: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """
    Generate compressed conversation context via grok-3-mini structured output.
    Returns None if insufficient history (< 2 turns) or on LLM failure.
    """
    turn_count = context_data.get("session_turn_count", 0)
    if turn_count < 2:
        return None

    previous_queries = context_data.get("previous_queries", [])
    prior_table_data = context_data.get("prior_table_data", [])
    previous_agent = context_data.get("previous_agent")

    # Build compact history string from queries + result metadata
    history_lines: List[str] = []
    for i, q in enumerate(previous_queries, start=1):
        history_lines.append(f"Turn {i} — User: {q}")

    for i, entry in enumerate(prior_table_data, start=1):
        tables = entry.get("tables", [])
        chart = entry.get("chart_config")
        if tables:
            table_descs = []
            for t in tables:
                headers = t.get("headers", [])
                row_count = len(t.get("rows", []))
                table_descs.append(
                    f"  Table: {row_count} rows, columns: {headers}"
                )
            history_lines.append(
                f"Turn {i} — SQL result:\n" + "\n".join(table_descs)
            )
        if chart and chart.get("should_chart"):
            history_lines.append(
                f"Turn {i} — Chart generated: {chart.get('chart_type', 'unknown')}"
            )

    if previous_agent:
        history_lines.append(f"Last agent used: {previous_agent}")

    history_block = "\n".join(history_lines) if history_lines else "Minimal history."

    # Deterministic fields
    has_data_results = len(prior_table_data) > 0
    has_visualizations = any(
        (entry.get("chart_config") or {}).get("should_chart", False)
        for entry in prior_table_data
    )

    try:
        structured_llm = AzureLLMFactory.create_structured_llm(
            schema=CompressedContext,
            temperature=0.0,
            deployment_name="grok-3-mini",
        )

        start_time = time.time()
        prompt_text = _CONTEXT_COMPRESSION_PROMPT.format(
            history_block=history_block
        )
        result: CompressedContext = structured_llm.invoke(prompt_text)
        duration_ms = int((time.time() - start_time) * 1000)

        compressed = {
            "summary": result.summary,
            "active_topics": result.active_topics[:5],
            "query_pattern": result.query_pattern,
            "has_data_results": has_data_results,
            "has_visualizations": has_visualizations,
        }

        logger.info(
            f"CONTEXT_COMPRESSION | duration={duration_ms}ms | "
            f"topics={result.active_topics[:5]} | pattern={result.query_pattern}"
        )
        return compressed

    except Exception as err:
        logger.warning(
            f"Context compression failed ({type(err).__name__}: {err}). "
            "Proceeding without compressed context."
        )
        return None


# Global Tool Registry with lazy initialization
sql_tool = None
chart_tool = None

def initialize_tools() -> None:
    """Initialize global tool instances lazily."""
    global sql_tool, chart_tool
    if sql_tool is None or chart_tool is None:
        logger.info("Initializing global tools...")
        sql_tool = SQLQueryTool(engine)
        chart_tool = ChartAnalysisTool()
        logger.info("Global tools initialized.")

def route_question(state: AgentState) -> str:
    """
    Route the user's question to the appropriate graph node.

    This is the conditional-edge function called by LangGraph after
    the 'initialize' node. It delegates to the multi-stage routing
    pipeline in router.py and guarantees a valid node name is returned.

    Returns:
        "sql_agent", "general_agent", or "guardrail_node"
    """
    try:
        query = (state.get("query") or "").strip()
        messages = state.get("messages") or []

        logger.info(f"Router received query: '{query}'")

        # Guard: empty query or malformed messages -> safe default
        if not query or not messages or not isinstance(messages[-1], HumanMessage):
            logger.info("Invalid or missing user message. Routing to general_agent.")
            return "general_agent"

        context_data = state.get("context_data") or {}
        conversation_context = state.get("conversation_context")
        return execute_routing_pipeline(
            query,
            previous_agent=context_data.get("previous_agent"),
            previous_response_snippet=context_data.get("previous_response_snippet"),
            previous_queries=context_data.get("previous_queries"),
            conversation_context=conversation_context,
        )

    except Exception as err:
        logger.error(f"route_question() unexpected error: {err}", exc_info=True)
        return "general_agent"

def initialize_agent(state: AgentState) -> Dict[str, Any]:
    """
    Initialize execution context node.

    Context data is built by service.py from the database (ChatMessage table)
    and passed through workflow.py as state["context_data"]. This node uses it
    as-is — no ContextManager/Redis call needed.
    """
    session_id = state.get('session_id', 'unknown')
    user_id = state.get('user_id', 'unknown')
    logger.info(f"Initializing Session: {session_id} for user: {user_id}")

    initialize_tools()

    # context_data is already populated by service.py → workflow.py from the database
    context_data = state.get("context_data") or {}

    # Generate compressed conversation context for downstream consumers
    conversation_context = _compress_conversation_context(context_data)

    return {
        "context_data": context_data,
        "conversation_context": conversation_context,
        "agent_logs": [{
            "stage": "initialize",
            "timestamp": datetime.now().isoformat(),
            "session_id": session_id,
            "user_id": user_id,
            "has_conversation_context": conversation_context is not None,
        }]
    }

def execute_sql_query(state: AgentState) -> Dict[str, Any]:
    """Node for SQL Agent execution."""
    initialize_tools()
    query = state.get("query", "")
    logger.info(f"Executing SQL Agent Node for query: '{query[:50]}...'")

    start_time = time.time()
    conversation_context = state.get("conversation_context")
    result = sql_tool.execute({
        "query": state["query"],
        "conversation_context": conversation_context,
    })
    duration_ms = int((time.time() - start_time) * 1000)

    logger.info(
        f"SQL_NODE_COMPLETED - Duration: {duration_ms}ms, Success: {result.get('success')}, "
        f"HasData: {result.get('has_data', False)}"
    )

    if result.get("success"):
        current_message_id = (state.get("context_data") or {}).get("current_message_id")
        return {
            "sql_result": result.get("result"),
            "table_data": [{
                "message_id": current_message_id,
                "tables": result.get("table_data", []),
                "chart_config": None,
            }],
            "metadata": {
                "intent": "sql_query",
                "sql_queries": result.get("sql_generated", []),
                "execution_time_ms": result.get("execution_time_ms", 0),
                "row_count": result.get("row_count", 0)
            }
        }
    else:
        logger.warning(f"SQL_NODE_FAILED - Error: {result.get('error', 'Unknown error')}")
        return {
            "error": result.get("error", "SQL execution failed"),
            "sql_result": result.get("result", "<p style='color:red'>Error executing query</p>")
        }

def decide_visualization(state: AgentState) -> Dict[str, Any]:
    sql_result = state.get("sql_result")
    query = state.get("query", "")

    if not sql_result:
        return {
            "should_visualize": False,
            "visualization_reason": "No SQL result present"
        }

    messages = state.get("messages") or []
    all_table_data = state.get("table_data") or []
    conversation_context = state.get("conversation_context")
    should_vis, reason = should_visualize(query, sql_result, messages, all_table_data, conversation_context)
    
    # Log result and input to should_visualize function for debugging.
    logger.info(f"decide visualization result: {should_vis}\nData: {pformat(all_table_data)}")

    return {
        "should_visualize": should_vis,
        "visualization_reason": reason
    }

def analyze_for_chart(state: AgentState) -> Dict[str, Any]:
    """Node for Chart Agent execution."""
    initialize_tools()

    # Use structured table_data from the current turn rather than raw HTML sql_result.
    all_table_data = state.get("table_data") or []
    current_entry = all_table_data[-1] if all_table_data else {}
    current_tables = current_entry.get("tables", [])

    if not current_tables:
        logger.info("Skipping chart analysis - no structured table data available")
        return {
            "chart_config": None,
            "table_data": [{"_update_latest": True, "chart_config": None}],
        }

    query = state.get("query", "")
    logger.info(f"Executing Chart Agent Node for query: '{query[:50]}...'")

    start_time = time.time()
    chart_config = chart_tool.analyze(query, current_tables)
    duration_ms = int((time.time() - start_time) * 1000)

    has_chart = chart_config is not None and chart_config.get("should_chart", False)

    return {
        "chart_config": chart_config,
        # Link the chart back to the latest table_data entry so consumers can
        # tell at a glance whether a chart was produced for that SQL result.
        "table_data": [{"_update_latest": True, "chart_config": chart_config if has_chart else None}],
        "metadata": {
            "has_chart": has_chart,
            "chart_type": chart_config.get("chart_type") if has_chart else None,
        },
    }

def execute_general_query(state: AgentState) -> Dict[str, Any]:
    """
    General agent node: handles conceptual financial, accounting, and business
    knowledge queries that do NOT require database access.
    """

    query = state.get("query", "")
    messages = state.get("messages") or []
    context_data = state.get("context_data") or {}

    previous_agent = context_data.get("previous_agent")
    previous_response_snippet = context_data.get("previous_response_snippet")
    conversation_context = state.get("conversation_context")

    logger.info(f"Executing General Agent Node for query: '{query[:50]}...'")

    # Build context section from compressed context or raw fallback
    if conversation_context:
        context_section = (
            f"Conversation summary: {conversation_context.get('summary', 'N/A')}\n"
            f"Active topics: {', '.join(conversation_context.get('active_topics', []))}\n"
            f"Query pattern: {conversation_context.get('query_pattern', 'N/A')}\n"
            f"Prior data results exist: {conversation_context.get('has_data_results', False)}"
        )
    else:
        context_section = (
            f"Previous agent: {previous_agent}\n"
            f"Previous response context:\n"
            f"{previous_response_snippet}"
        )

    system_prompt = f"""
You are a Financial Co-Pilot designed to help with financial and corporate accounting questions.

Your role:
- Answer conceptual questions about finance, accounting, financial analysis, and business performance.
- Provide clear explanations, guidance, and best practices.
- Use the conversation context when the user asks follow-up questions.

DOMAIN SCOPE:
You specialize in:
- financial accounting
- corporate finance
- AR/AP
- financial metrics
- financial reporting
- revenue recognition
- business financial analysis

If a question is slightly broader (economics, business strategy, interest rates, etc.) you may still answer if it relates to companies or financial performance.


CONTEXT AWARENESS:
The user may ask follow-up questions referencing earlier responses using phrases like "that", "this", "those numbers", etc.

Use the previous assistant response and conversation history to resolve these references when generating your answer.

{context_section}


RESPONSE STYLE:
- Be concise and professional.
- Focus on clear financial reasoning and practical understanding.
- Prefer structured explanations when helpful.
- Avoid unnecessary verbosity.

STRICT OUTPUT FORMAT:
Return **valid inner HTML only**.

Do NOT return:
- Markdown
- code blocks
- backticks
- JSON
- plain text outside HTML

Allowed HTML elements:
<p>, <ul>, <ol>, <li>, <strong>, <em>, <h3>

Formatting Rules:

1) Use <h3>Summary</h3> when:
   - explaining financial concepts
   - giving interpretation or conclusions
   - answering analytical or multi-part conceptual questions

2) Use bullet points when explaining:
   - steps
   - components of a concept
   - advantages / disadvantages
   - multiple financial factors

3) For short direct answers:
Return a single paragraph.

Example:

<p>Revenue recognition determines when a company records revenue in its financial statements. Under IFRS and GAAP, revenue is recognized when performance obligations are satisfied.</p>

4) If the explanation normally involves formulas or calculations:
Explain the concept in words instead of using mathematical notation, LaTeX, or equations.

Example:

<h3>Summary</h3>
<p>Days Sales Outstanding (DSO) measures the average number of days it takes a company to collect payment after a sale. A lower DSO typically indicates more efficient receivable management and stronger cash flow.</p>

<ul>
<li><strong>High DSO</strong> may indicate slow customer payments or weak credit control.</li>
<li><strong>Low DSO</strong> suggests efficient collections and faster cash conversion.</li>
</ul>

Do not mention these formatting rules in the response.

Answer the user's question using financial expertise and the conversation context.
"""

    try:
        llm = AzureLLMFactory.create_llm()

        start_time = time.time()

        llm_messages = [{"role": "system", "content": system_prompt}] + [
            {
                "role": "user" if isinstance(m, HumanMessage) else "assistant",
                "content": m.content,
            }
            for m in messages
        ]

        result = llm.invoke(llm_messages)

        duration_ms = int((time.time() - start_time) * 1000)

        response_text = result.content if hasattr(result, "content") else str(result)

        logger.info(f"GENERAL_AGENT_COMPLETED - Duration: {duration_ms}ms")

        return {
            "response": response_text,
            "metadata": {
                "intent": "general_query",
                "execution_time_ms": duration_ms,
            },
        }

    except Exception as err:
        logger.error(f"GENERAL_AGENT_ERROR - {err}", exc_info=True)
        return {"error": f"General agent failed: {err}"}


def guardrail_node(state: AgentState) -> Dict[str, Any]:
    """
    Guardrail node: sets guardrail_triggered flag and forwards to format_response.
    Invoked when the routing pipeline detects an off-domain query.
    """
    query = state.get("query", "")
    logger.info(f"GUARDRAIL_NODE | Blocking off-domain query: '{query[:80]}...'")

    return {
        "guardrail_triggered": True,
        "response": "<p>I am sorry, that's not what I do, I am a Financial Co-Pilot.</p>",
        "metadata": {
            "guardrail_triggered": True,
            "routing_decision": "guardrail_node",
        },
        "agent_logs": [{
            "stage": "guardrail",
            "timestamp": datetime.now().isoformat(),
            "action": "blocked_off_domain_query",
            "query_preview": query[:100],
        }],
    }

def format_response(state: AgentState) -> Dict[str, Any]:
    """Final node to prepare the response text."""
    query = state.get("query", "")
    if state.get("error"):
        logger.info(f"Formatting error response for query: '{query[:50]}...'")
        return handle_error(state)

    logger.info(f"Formatting final response for query: '{query[:50]}...'")
    start_time = time.time()

    # Priority: agent response (general_agent / guardrail_node) > SQL result > fallback
    response = state.get("response") or state.get("sql_result") or "<p>No response generated.</p>"

    response_source = (
        "agent_response" if state.get("response")
        else "sql_result" if state.get("sql_result")
        else "fallback"
    )
    logger.info(f"FORMAT_NODE | source={response_source}")

    # Append chart notification only when the chart agent confirmed a chart was produced
    chart_config = state.get("chart_config")
    if chart_config and chart_config.get("should_chart", False):
        chart_type = chart_config.get("chart_type", "chart")
        response += f"<p><em>I've also prepared a <strong>{chart_type}</strong> visualization of this data.</em></p>"

    duration_ms = int((time.time() - start_time) * 1000)
    logger.info(f"FORMAT_NODE_COMPLETED - Duration: {duration_ms}ms, Response length: {len(response)} chars")

    return {"response": response}

def handle_error(state: AgentState) -> Dict[str, Any]:
    """Global error handling node."""
    error_msg = state.get("error", "Unknown error")
    logger.error(f"Workflow error: {error_msg}")

    # Default message wrapped in HTML
    friendly_msg = f"<p>I encountered an error: {error_msg}</p>"

    # Error classification
    if "timeout" in error_msg.lower():
        friendly_msg = "<p style='color:red'>The request took too long to complete.</p>"
        logger.warning("Timeout error detected")
    elif "database" in error_msg.lower():
        friendly_msg = "<p style='color:red'>I'm having trouble connecting to the financial database.</p>"
        logger.warning("Database error detected")

    return {
        "response": friendly_msg,
        "metadata": {
            "error": True,
            "error_msg": error_msg
        }
    }
