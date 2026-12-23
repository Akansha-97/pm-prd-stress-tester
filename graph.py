import os
from typing import TypedDict, List
from pydantic import BaseModel, Field
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END


# ---------------------------------------------------------
# 1. Pydantic Schema for Structured Red-Team Output
# ---------------------------------------------------------
class RedTeamAudit(BaseModel):
    readiness_score: float = Field(
        ...,
        ge=0.0,
        le=10.0,
        description="Readiness score from 0.0 to 10.0 evaluating security, GDPR, edge cases, and feasibility.",
    )
    passed: bool = Field(
        ...,
        description="True ONLY if readiness_score >= 7.5 and no critical blockers remain.",
    )
    blockers: List[str] = Field(
        default_factory=list,
        description="Concrete, actionable gaps the PRD Drafter must fix before sign-off.",
    )
    markdown_report: str = Field(
        ...,
        description="Executive-ready Markdown audit detailing risks, compliance checks, and scoring rationale.",
    )


# ---------------------------------------------------------
# 2. Shared Graph State
# ---------------------------------------------------------
class GraphState(TypedDict):
    raw_feedback: str
    product_context: str  # <-- Add this line
    discovery_output: str
    prd_draft: str
    red_team_audit: str
    red_team_score: float
    red_team_blockers: List[str]
    revision_count: int
    final_document: str


# ---------------------------------------------------------
# 3. LLM Factory
# ---------------------------------------------------------
def get_llm():
    return ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        temperature=0.2,
        max_retries=3,
        google_api_key=os.environ.get("GOOGLE_API_KEY"),
    )


def extract_text(content) -> str:
    """Safely extracts plain text from Gemini response content blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in content
        )
    return str(content)

def format_product_context(state: GraphState) -> str:
    ctx = state.get("product_context", "").strip()
    if not ctx:
        return ""
    return (
        "\n\n---\n"
        "EXISTING PRODUCT DOCUMENTATION (Ground Truth):\n"
        f"{ctx}\n"
        "---\n"
        "IMPORTANT: Do NOT propose features that already exist unless they are broken or need enhancement. "
        "Explicitly flag conflicts with existing architecture, pricing tiers, or permissions.\n"
    )

# ---------------------------------------------------------
# 4. Agent Nodes
# ---------------------------------------------------------
def discovery_node(state: GraphState) -> dict:
    llm = get_llm()
    messages = [
        SystemMessage(
            content=(
                "You are a Principal Product Discovery Analyst. Synthesize the raw feedback CSV "
                "into top problem clusters, cite exact ticket IDs from the input, quantify frequency "
                "and severity, and recommend the #1 highest-impact theme to solve. "
                "Never invent ticket IDs that are not present in the CSV."
            )
        ),
        HumanMessage(content=f"Raw feedback CSV:\n\n{state['raw_feedback']}"),
    ]
    res = llm.invoke(messages)
    return {
        "discovery_output": extract_text(res.content),
        "revision_count": 0,
    }


def drafter_node(state: GraphState) -> dict:
    llm = get_llm()
    current_rev = state.get("revision_count", 0)
    blockers = state.get("red_team_blockers", [])

    # First pass: draft from Discovery. Revision pass: address Red-Team blockers.
    if current_rev == 0 or not blockers:
        prompt = (
            f"Create a crisp, executive-ready Enterprise PRD based on this discovery synthesis.\n\n"
            f"Include: Problem Statement, JTBD, Scope (In/Out), Functional Requirements, "
            f"Success Metrics, Rollout Plan, and Risk Mitigations. Cite exact ticket IDs.\n\n"
            f"Discovery Synthesis:\n{state['discovery_output']}"
        )
    else:
        blocker_text = "\n".join(f"- {b}" for b in blockers)
        prompt = (
            f"Your previous PRD draft failed the Red-Team Audit (Score: {state['red_team_score']} / 10).\n"
            f"Revise the PRD to explicitly resolve EVERY blocker below while keeping all valid ticket citations:\n\n"
            f"Blockers to Resolve:\n{blocker_text}\n\n"
            f"Previous PRD Draft:\n{state['prd_draft']}"
        )

    messages = [
        SystemMessage(
            content=(
                "You are a Staff Technical Product Manager. Write clear, actionable, "
                "engineering-ready PRDs in clean Markdown."
            )
        ),
        HumanMessage(content=prompt),
    ]
    res = llm.invoke(messages)
    return {
        "prd_draft": extract_text(res.content),
        "revision_count": current_rev + 1,
    }


def red_team_node(state: GraphState) -> dict:
    llm = get_llm()
    structured_llm = llm.with_structured_output(RedTeamAudit)

    messages = [
        SystemMessage(
            content=(
                "You are an adversarial Principal Security Architect & Compliance Lead. "
                "Audit the PRD draft rigorously for GDPR/PII compliance, IAM/RBAC, failure modes, "
                "edge cases, and measurability. Do NOT rubber-stamp weak drafts. "
                "Only mark passed=True if readiness_score >= 7.5."
            )
        ),
        HumanMessage(
            content=(
                f"Revision Attempt: {state.get('revision_count', 1)}\n\n"
                f"PRD Draft to Audit:\n{state['prd_draft']}"
            )
        ),
    ]

    audit: RedTeamAudit = structured_llm.invoke(messages)

    return {
        "red_team_audit": audit.markdown_report,
        "red_team_score": round(audit.readiness_score, 1),
        "red_team_blockers": audit.blockers,
    }


def compiler_node(state: GraphState) -> dict:
    final_doc = (
        f"# Enterprise PRD (Final)\n\n"
        f"> **Red-Team Readiness Score:** {state['red_team_score']} / 10 "
        f"| **Revisions Completed:** {state['revision_count']}\n\n"
        f"{state['prd_draft']}\n\n"
        f"---\n\n"
        f"## Red-Team Security & Compliance Audit\n\n"
        f"{state['red_team_audit']}\n"
    )
    return {"final_document": final_doc}


# ---------------------------------------------------------
# 5. Conditional Routing Logic (Capped at 2 Revisions)
# ---------------------------------------------------------
MAX_REVISIONS = 2
PASS_THRESHOLD = 7.5


def should_revise(state: GraphState) -> str:
    score = state.get("red_team_score", 0.0)
    revisions = state.get("revision_count", 0)

    if score < PASS_THRESHOLD and revisions < MAX_REVISIONS:
        return "revise"
    return "compile"


# ---------------------------------------------------------
# 6. Build the Cyclical StateGraph
# ---------------------------------------------------------
def build_graph():
    workflow = StateGraph(GraphState)

    workflow.add_node("discovery", discovery_node)
    workflow.add_node("drafter", drafter_node)
    workflow.add_node("red_team", red_team_node)
    workflow.add_node("compiler", compiler_node)

    workflow.set_entry_point("discovery")
    workflow.add_edge("discovery", "drafter")
    workflow.add_edge("drafter", "red_team")

    workflow.add_conditional_edges(
        "red_team",
        should_revise,
        {
            "revise": "drafter",
            "compile": "compiler",
        },
    )

    workflow.add_edge("compiler", END)
    return workflow.compile()
