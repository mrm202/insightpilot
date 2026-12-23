# nlp_interface/graph/router.py
"""
Capability-based routing pipeline for the InsightPilot LangGraph agent.

    Stages:
      0. extract_intent  — LLM-based intent classification (grok-3-mini)
         Guardrail       — off-domain check (domain_confidence < 0.25)
      1. policy_route    — fast heuristic (data-access / conceptual / follow-up)
      2. llm_route       — structured LLM fallback
      3. arbitrate       — safety gate (confidence threshold)

    Returns:
        "sql_agent", "general_agent", or "guardrail_node"

Each stage produces a RoutingSignal. The entry point for the graph
is execute_routing_pipeline(), called by route_question() in nodes.py.
"""
from typing import Optional, Literal, Dict, Any
import time
import re
from pydantic import BaseModel, Field

from utils.logger import logger
from utils.azure_openai_llm import AzureLLMFactory
from ..prompts import ROUTER_SYSTEM_PROMPT

# ── Constants ─────────────────────────────────────────────

ROUTER_VERSION = "4.0"

VALID_DESTINATIONS = ("sql_agent", "general_agent")

_CONFIDENCE_THRESHOLD = 0.75

_DOMAIN_CONFIDENCE_GUARDRAIL = 0.25


# ── Models ────────────────────────────────────────────────

class IntentContext(BaseModel):
    """
    Lightweight conversation context extracted BEFORE routing.
    Produced by extract_intent(), consumed by policy_route() and llm_route().
    """
    requires_data_access: bool = False
    topic_overlap_score: float = 0.0
    is_follow_up: bool = False
    previous_agent: Optional[str] = None
    domain_confidence: float = 1.0

class RoutingSignal(BaseModel):
    """
    Internal routing contract produced by every routing stage.
    This represents *routing intent*, not graph execution.
    """
    destination: Literal["sql_agent", "general_agent"]
    source: Literal["policy", "llm", "fallback"]
    confidence: float
    reasoning: Optional[str] = None


class RouteDecision(BaseModel):
    """
    Structured output schema for the LLM routing call.
    Used with AzureLLMFactory.create_structured_llm().
    """
    destination: Literal["sql_agent", "general_agent"] = Field(
        description="The agent best suited to handle the user's query."
    )
    reasoning: str = Field(
        description="Brief explanation of why this agent was selected."
    )
    confidence: float = Field(
        description="Confidence score between 0.0 and 1.0.",
        ge=0.0,
        le=1.0
    )


class IntentClassification(BaseModel):
    """
    Structured output schema for the LLM intent classification call.
    Used with AzureLLMFactory.create_structured_llm().
    """
    requires_data_access: bool = Field(
        description=(
            "True if answering the query requires retrieving, calculating, "
            "aggregating, filtering, or modifying structured financial data "
            "from database tables. False if the query can be answered from "
            "general knowledge alone."
        )
    )
    is_follow_up: bool = Field(
        description=(
            "True if the query is a continuation of a previous conversation "
            "turn — e.g. it uses pronouns like 'it', 'this', 'those', "
            "references 'the table', 'the data', 'the results', or asks "
            "to drill down, break down, or refine a previous answer. "
            "False if the query introduces a new, independent topic."
        )
    )
    domain_confidence: float = Field(
        description=(
            "Confidence between 0.0 and 1.0 that this query falls within "
            "the financial analysis domain (invoices, AR, AP, revenue, "
            "purchases, DSO, customers, suppliers, financial metrics, or "
            "general financial knowledge). 0.0 = completely unrelated to "
            "finance. 1.0 = clearly a financial query."
        ),
        ge=0.0,
        le=1.0,
    )


# ── Intent Classifier Prompt ─────────────────────────────

_INTENT_CLASSIFIER_PROMPT = """\
You are an intent classifier for a financial AI assistant.

Given a user query and optional conversation context, determine:
1. Whether the query requires structured data access from financial database tables.
2. Whether the query is a follow-up to a previous conversation turn.
3. How confident you are that this query falls within the financial analysis domain.

FINANCIAL DOMAIN includes:
- Invoices, accounts receivable (AR), accounts payable (AP)
- Revenue, sales, purchases, expenses, margins, profits
- DSO (Days Sales Outstanding), aging analysis, cash flow
- Customers, suppliers, balances, outstanding amounts
- Financial regulations, concepts, definitions, best practices
- Greetings and pleasantries (these are in-domain with domain_confidence ~0.5)

OUT OF DOMAIN includes:
- Sports, entertainment, cooking, travel, politics
- Software engineering, coding help
- Medical, legal advice (non-financial)
- Any topic unrelated to finance or business analytics

DATA ACCESS SIGNALS:
- Query references specific financial entities (invoices, customers, AR, etc.) \
combined with operations (calculate, total, show, list, compare, etc.)
- Query asks "why" about data-grounded trends
- Query starts with data retrieval verbs (list, show, get, fetch)
- Query references modifying data (add, update, delete)

FOLLOW-UP SIGNALS:
- Uses pronouns referencing previous context: "it", "this", "that", "those", "these"
- References previous output: "this table", "the data", "those results", "the chart"
- Short continuation fragments starting with "and", "but", "also"
- Asks to drill down, break down, or refine previous results

{context_block}"""


# ── Stage 0: Intent Extraction ────────────────────────────
_STOPWORDS = {"the", "a", "an", "is", "are", "of", "to", "and", "for", "in", "on", "by", "with"}

_DATA_ENTITY_KEYWORDS = [
    "invoice", "invoices", "ar", "accounts receivable", "revenue", "sales",
    "payments", "balance", "amount", "customer", "customers", "supplier",
    "suppliers", "accounts payable", "purchase", "dso", "receivable",
    "payable", "outstanding", "overdue", "aging", "credit", "debit",
]

_DATA_OPERATION_KEYWORDS = [
    # Read/analysis operations
    "calculate", "total", "sum", "average", "count", "how many",
    "list", "show", "get", "fetch", "compare", "trend", "top",
    "percentage", "proportion", "breakdown", "distribution",
    "filter", "rank", "sort", "group", "aggregate",
    # Modification operations
    "add", "insert", "update", "modify", "change", "edit",
    "remove", "delete", "drop", "alter", "set",
]

_CONCEPTUAL_KEYWORDS = [
    "what is", "what are", "define", "definition", "explain",
    "meaning of", "concept of", "theory", "principle",
    "best practice", "standard", "regulation", "policy",
    "how does", "how do", "difference between",
]

def _tokenize(text: str) -> set[str]:
    words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())
    return {w for w in words if w not in _STOPWORDS}


def _topic_overlap(query: str, previous: Optional[str]) -> float:
    if not previous:
        return 0.0
    q_tokens = _tokenize(query)
    p_tokens = _tokenize(previous)

    if not q_tokens:
        return 0.0

    overlap = q_tokens.intersection(p_tokens)
    return len(overlap) / len(q_tokens)


def _is_clearly_conceptual(query: str) -> bool:
    """Check if a query is purely conceptual/definitional with no dataset reference."""
    q = query.lower()

    if not any(kw in q for kw in _CONCEPTUAL_KEYWORDS):
        return False

    # Not conceptual if it references actual dataset anchors
    _dataset_anchors = [
        "our", "my", "the company", "last quarter", "last month",
        "last year", "this quarter", "this month", "this year",
        "q1", "q2", "q3", "q4", "fy", "ytd",
    ]
    if any(anchor in q for anchor in _dataset_anchors):
        return False

    # Not conceptual if it has both entity and operation keywords (implies data query)
    if any(kw in q for kw in _DATA_ENTITY_KEYWORDS):
        if any(kw in q for kw in _DATA_OPERATION_KEYWORDS):
            return False

    return True


def _extract_intent(
    query: str,
    previous_agent: Optional[str],
    previous_response_snippet: Optional[str],
    previous_queries: Optional[list[str]] = None,
    conversation_context: Optional[Dict[str, Any]] = None,
) -> IntentContext:
    """
    LLM-based intent extraction using grok-3-mini structured output.
    Makes exactly one LLM call to classify requires_data_access,
    is_follow_up, and domain_confidence simultaneously.
    Falls back to conservative defaults on LLM failure.
    """
    # Topic overlap (lightweight drift detection signal)
    overlap_score = _topic_overlap(query, previous_response_snippet)

    # Build context block for the classifier prompt
    if previous_agent:
        snippet = previous_response_snippet or "N/A"
        recent_qs = (previous_queries or [])[-3:]
        history_lines = ""
        if recent_qs:
            history_lines = "\nRecent user queries (oldest first):\n" + "\n".join(
                f"  - {q}" for q in recent_qs
            )
        context_block = (
            "CONVERSATION CONTEXT:\n"
            f"- Previous agent used: {previous_agent}\n"
            f'- Previous response started with: "{snippet}"\n'
            f"{history_lines}\n"
        )
    else:
        context_block = "CONVERSATION CONTEXT:\n- This is the first message in the conversation.\n"

    # Enrich with compressed conversation context when available
    if conversation_context:
        context_block += (
            f"\n- Conversation summary: {conversation_context.get('summary', 'N/A')}"
            f"\n- Active topics: {', '.join(conversation_context.get('active_topics', []))}"
            f"\n- Query pattern: {conversation_context.get('query_pattern', 'N/A')}"
            f"\n- Has prior data results: {conversation_context.get('has_data_results', False)}"
            "\n"
        )

    prompt_text = _INTENT_CLASSIFIER_PROMPT.format(context_block=context_block)

    try:
        structured_llm = AzureLLMFactory.create_structured_llm(
            schema=IntentClassification,
            temperature=0.0,
            deployment_name="grok-3-mini",
        )

        start_time = time.time()
        classification: IntentClassification = structured_llm.invoke([
            {"role": "system", "content": prompt_text},
            {"role": "user", "content": query},
        ])
        duration_ms = int((time.time() - start_time) * 1000)

        is_follow_up = classification.is_follow_up

        # Drift guard: override LLM follow-up with topic overlap
        if overlap_score < 0.2:
            is_follow_up = False
        elif overlap_score >= 0.5:
            is_follow_up = True

        logger.info(
            f"INTENT_LLM | data_access={classification.requires_data_access} | "
            f"follow_up={is_follow_up} (raw={classification.is_follow_up}) | "
            f"domain_conf={classification.domain_confidence:.2f} | "
            f"overlap={overlap_score:.2f} | "
            f"duration={duration_ms}ms"
        )

        return IntentContext(
            requires_data_access=classification.requires_data_access,
            topic_overlap_score=overlap_score,
            is_follow_up=is_follow_up,
            previous_agent=previous_agent,
            domain_confidence=classification.domain_confidence,
        )

    except Exception as err:
        logger.warning(
            f"LLM intent extraction failed ({type(err).__name__}: {err}). "
            "Falling back to conservative defaults."
        )
        return IntentContext(
            requires_data_access=False,
            topic_overlap_score=overlap_score,
            is_follow_up=False,
            previous_agent=previous_agent,
            domain_confidence=1.0,
        )


# ── Stage 1: Policy Router (Pure Function) ────────────────
def _policy_route(query: str, intent_ctx: IntentContext) -> Optional[RoutingSignal]:
    """
    Deterministic capability-based routing. No LLM call.

    Returns a RoutingSignal if a rule matches with high confidence,
    or None if no heuristic is applicable (defers to LLM router).
    """
    q = query.lower()

    # Rule 0: Follow-up continuity — route to previous agent
    if (
        intent_ctx.is_follow_up
        and intent_ctx.previous_agent is not None
        and intent_ctx.previous_agent in VALID_DESTINATIONS
    ):
        return RoutingSignal(
            destination=intent_ctx.previous_agent,
            source="policy",
            confidence=0.85,
            reasoning=f"Follow-up detected, continuing with {intent_ctx.previous_agent}",
        )

    # Rule 1: Data access required → sql_agent
    if intent_ctx.requires_data_access:
        return RoutingSignal(
            destination="sql_agent",
            source="policy",
            confidence=0.85,
            reasoning="Query requires structured data access",
        )

    # Rule 2: Clearly conceptual → general_agent
    if _is_clearly_conceptual(q):
        return RoutingSignal(
            destination="general_agent",
            source="policy",
            confidence=0.80,
            reasoning="Query is conceptual/definitional, no data access needed",
        )

    # Ambiguous — defer to LLM
    return None


# ── Stage 2: LLM Router (Structured, Secondary) ──────────

def llm_route(
    query: str,
    intent_ctx: IntentContext,
    previous_response_snippet: Optional[str] = None,
    previous_queries: Optional[list[str]] = None,
    conversation_context: Optional[Dict[str, Any]] = None,
) -> RoutingSignal:
    """
    Structured LLM routing call using the RouteDecision schema.

    Only called when policy_route() returns None.
    Falls back to _fallback_route() on any failure.
    """
    try:
        structured_llm = AzureLLMFactory.create_structured_llm(
            schema=RouteDecision,
            temperature=0.0,
            deployment_name="grok-3-mini",
        )

        # Build context-aware system prompt
        system_content = ROUTER_SYSTEM_PROMPT
        if intent_ctx.previous_agent:
            snippet = previous_response_snippet or "N/A"
            recent_qs = (previous_queries or [])[-3:]
            history_block = ""
            if recent_qs:
                history_block = "\nRecent user queries (oldest first):\n" + "\n".join(
                    f"  - {q}" for q in recent_qs
                )
            system_content += (
                f"\n\nCONVERSATION CONTEXT:"
                f"\n- Previous agent: {intent_ctx.previous_agent}"
                f'\n- Previous response started with: "{snippet}"'
                f"{history_block}"
                f"\n\nIf the current query references objects from the previous turn "
                f"(e.g., 'this table', 'the data', pronouns), route to the same agent "
                f"unless the topic has clearly changed."
            )

        if conversation_context:
            system_content += (
                f"\n- Conversation summary: {conversation_context.get('summary', 'N/A')}"
                f"\n- Active topics: {', '.join(conversation_context.get('active_topics', []))}"
                f"\n- Query pattern: {conversation_context.get('query_pattern', 'N/A')}"
            )

        start_time = time.time()
        decision: RouteDecision = structured_llm.invoke([
            {"role": "system", "content": system_content},
            {"role": "user", "content": query},
        ])
        duration_ms = int((time.time() - start_time) * 1000)

        # Clamp to valid destinations defensively
        destination = (
            decision.destination
            if decision.destination in VALID_DESTINATIONS
            else "general_agent"
        )

        logger.info(
            f"LLM_ROUTE | Destination={destination} | "
            f"Confidence={decision.confidence:.2f} | "
            f"Duration={duration_ms}ms | "
            f"Reasoning={decision.reasoning[:80]}"
        )

        return RoutingSignal(
            destination=destination,
            source="llm",
            confidence=decision.confidence,
            reasoning=decision.reasoning,
        )

    except Exception as err:
        logger.warning(
            f"LLM routing failed ({type(err).__name__}: {err}). "
            "Falling back to keyword routing."
        )
        return _fallback_route(query)


# ── Fallback: Keyword Scoring ─────────────────────────────

def _fallback_route(query: str) -> RoutingSignal:
    """
    Deterministic keyword-scoring fallback.
    Invoked when the LLM routing call fails.
    """
    q = query.lower()

    sql_keywords = [
        "calculate", "total", "sum", "avg", "count", "sales", "revenue",
        "profit", "list", "top", "trend", "how many", "database", "invoices",
        "orders", "pareto", "concentration", "distribution", "proportion",
        "represent", "breakdown", "ar", "accounts receivable", "balance",
    ]

    sql_score = sum(3 for w in sql_keywords if w in q)

    if sql_score > 0:
        return RoutingSignal(
            destination="sql_agent",
            source="fallback",
            confidence=min(0.8, sql_score / 15.0),
            reasoning=f"Keyword fallback matched with score {sql_score}",
        )

    return RoutingSignal(
        destination="general_agent",
        source="fallback",
        confidence=0.5,
        reasoning="No keywords matched, defaulting to general_agent",
    )


# ── Stage 3: Arbitration Gate ─────────────────────────────

def _arbitrate(signal: RoutingSignal) -> str:
    """
    Safety gate. If confidence is below threshold for sql_agent,
    override to general_agent.

    Returns the final destination string (a valid graph node name).
    """
    if signal.confidence < _CONFIDENCE_THRESHOLD and signal.destination == "sql_agent":
        logger.info(
            f"ARBITRATE | Overriding {signal.destination} -> general_agent "
            f"(confidence {signal.confidence:.2f} < {_CONFIDENCE_THRESHOLD})"
        )
        return "general_agent"

    return signal.destination


# ── Pipeline Orchestrator ─────────────────────────────────

def execute_routing_pipeline(
    query: str,
    previous_agent: Optional[str] = None,
    previous_response_snippet: Optional[str] = None,
    previous_queries: Optional[list[str]] = None,
    conversation_context: Optional[Dict[str, Any]] = None,
) -> str:
    # ── Stage 0: Intent Extraction (LLM-based) ─────────────
    intent_ctx = _extract_intent(
        query=query,
        previous_agent=previous_agent,
        previous_response_snippet=previous_response_snippet,
        previous_queries=previous_queries,
        conversation_context=conversation_context,
    )

    logger.info(
        f"INTENT_EXTRACT | "
        f"requires_data={intent_ctx.requires_data_access} | "
        f"follow_up={intent_ctx.is_follow_up} | "
        f"overlap={intent_ctx.topic_overlap_score:.2f} | "
        f"domain_conf={intent_ctx.domain_confidence:.2f} | "
        f"prev_agent={intent_ctx.previous_agent}"
    )

    # ── Guardrail: Off-domain check ──────────────────────
    if (
        intent_ctx.domain_confidence < _DOMAIN_CONFIDENCE_GUARDRAIL
        and not intent_ctx.is_follow_up
    ):
        logger.info(
            f"GUARDRAIL_TRIGGERED | domain_confidence={intent_ctx.domain_confidence:.2f} "
            f"< threshold={_DOMAIN_CONFIDENCE_GUARDRAIL} | Returning guardrail_node"
        )
        return "guardrail_node"

    # ── Stage 1: Policy Route ─────────────────────────────
    signal = _policy_route(query, intent_ctx)

    if signal is None:
        # ── Stage 2: LLM Route ────────────────────────────
        signal = llm_route(query, intent_ctx, previous_response_snippet, previous_queries=previous_queries, conversation_context=conversation_context)

    # ── Stage 3: Arbitration (final authority) ────────────
    destination = _arbitrate(signal)

    logger.info(
        f"ROUTING_COMPLETE | "
        f"v={ROUTER_VERSION} | "
        f"dest={destination} | "
        f"source={signal.source} | "
        f"conf={signal.confidence:.2f}"
    )

    return destination