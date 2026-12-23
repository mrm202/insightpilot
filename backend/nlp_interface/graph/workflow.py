# nlp_interface/graph/workflow.py
"""
Main agent workflow creation with enhanced logging
"""
from typing import Dict, Any, List
from datetime import datetime
import time
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.runnables import RunnableConfig
from langsmith import traceable

from utils.logger import logger
from ..models import ChatMessage
from .state import AgentState
from .nodes import (
    initialize_agent,
    execute_sql_query,
    execute_general_query,
    decide_visualization,
    analyze_for_chart,
    format_response,
    handle_error,
    route_question,
    guardrail_node,
)

def create_agent_graph() -> StateGraph:
    """Create the main LangGraph agent workflow"""
    logger.info("Creating LangGraph agent workflow")

    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("initialize", initialize_agent)
    workflow.add_node("sql_agent", execute_sql_query)
    workflow.add_node("decide_visualization", decide_visualization)
    workflow.add_node("chart_agent", analyze_for_chart)
    workflow.add_node("format_response", format_response)
    workflow.add_node("handle_error", handle_error)
    workflow.add_node("guardrail_node", guardrail_node)
    workflow.add_node("general_agent", execute_general_query)

    # Set entry point
    workflow.set_entry_point("initialize")

    # Add conditional routing
    workflow.add_conditional_edges(
        "initialize",
        route_question,
        {
            "sql_agent": "sql_agent",
            "general_agent": "general_agent",
            "guardrail_node": "guardrail_node",
        }
    )

    # Guardrail node always forwards to format_response
    workflow.add_edge("guardrail_node", "format_response")

    # General agent always forwards to format_response
    workflow.add_edge("general_agent", "format_response")

    # --- ROUTING LOGIC ---
    def route_sql_agent(state: AgentState) -> str:
        if state.get("error"):
            return "handle_error"
        return "decide_visualization"

    workflow.add_conditional_edges(
        "sql_agent",
        route_sql_agent,
        {
            "handle_error": "handle_error",
            "decide_visualization": "decide_visualization"
        }
    )

    def route_visualization(state: AgentState) -> str:
        if state.get("error"):
            return "handle_error"
        if state.get("should_visualize"):
            return "chart_agent"
        return "format_response"

    workflow.add_conditional_edges(
        "decide_visualization",
        route_visualization,
        {
            "handle_error": "handle_error",
            "chart_agent": "chart_agent",
            "format_response": "format_response",
        }
    )

    def route_chart_agent(state: AgentState) -> str:
        if state.get("error"):
            logger.info(f"Chart Agent routing to error handler: {state.get('error')}")
            return "handle_error"
        logger.info("Chart Agent routing to format response")
        return "format_response"

    workflow.add_conditional_edges(
        "chart_agent",
        route_chart_agent,
        {"handle_error": "handle_error", "format_response": "format_response"}
    )

    # Final edges
    workflow.add_edge("format_response", END)
    workflow.add_edge("handle_error", END)

    logger.info("Agent workflow created successfully")
    return workflow.compile()

# Create singleton agent graph
agent_graph = create_agent_graph()
logger.info("Singleton agent graph created")

@traceable(
    name="insightpilot_run_agent",
    metadata={
        "service": "backend",
        "component": "langgraph",
    },
)
def run_agent(
    query: str,
    user_id: str,
    session_id: str,
    context: Dict[str, Any] = None,
    conversation_history: List[ChatMessage] = None,
) -> Dict[str, Any]:
    """Run the LangGraph agent synchronously"""

    start_time = datetime.now()
    logger.info(f"RUN_AGENT_START - Query: '{query[:50]}...', User: {user_id}, Session: {session_id}")

    try:
        # Prepare messages
        messages = []
        if conversation_history:
            for msg in conversation_history[-6:]:  # Last 6 messages
                if msg.role == "user":
                    messages.append(HumanMessage(content=msg.content))
                elif msg.role == "assistant":
                    messages.append(AIMessage(content=msg.content))

        messages.append(HumanMessage(content=query))

        # Prepare initial state
        initial_state = {
            "messages": messages,
            "query": query,
            "user_id": user_id,
            "session_id": session_id,
            "context_data": context,
            "sql_result": None,
            "table_data": (context or {}).get("prior_table_data", []),
            "should_visualize": False,
            "visualization_reason": None,
            "chart_config": None,
            "metadata": {},
            "response": None,
            "error": None,
            "guardrail_triggered": False,
            "conversation_context": None,
            "agent_logs": []
        }

        # Run the agent graph synchronously
        logger.info("Invoking agent graph...")
        graph_start_time = time.time()
        config = RunnableConfig(
            run_name="InsightPilot Query",
            tags=["insightpilot", "fpna", f"user:{user_id}"],
            metadata={
                "user_id": user_id,
                "session_id": session_id,
                "query_preview": query[:200],
                "has_history": bool(conversation_history),
            },
        )

        result = agent_graph.invoke(initial_state, config=config)
        graph_duration_ms = int((time.time() - graph_start_time) * 1000)

        logger.info(f"RUN_AGENT_COMPLETE - Duration: {graph_duration_ms}ms")

        # Extract response
        final_response = result.get("response", "No response generated.")

        output = {
            "response": final_response,
            "success": True,
            "session_id": session_id,
            "sql_result": result.get("sql_result"),
            "table_data": result.get("table_data"),
            "chart_config": result.get("chart_config"),
            "metadata": result.get("metadata", {})
        }

        if result.get("error"):
            output["success"] = False
            output["error"] = result.get("error")

        return output

    except Exception as e:
        logger.error(f"RUN_AGENT_ERROR - {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e),
            "response": "<p style='color:red'>An unexpected error occurred processing your request.</p>"
        }
