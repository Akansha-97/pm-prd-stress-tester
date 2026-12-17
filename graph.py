from typing import TypedDict
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END
import prompts

load_dotenv()

llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    temperature=0.2,
    timeout=30,
    max_retries=1,
)


def extract_text(content) -> str:
    """Safely extract plain Markdown string from LangChain/Gemini responses."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and "text" in item:
                parts.append(item["text"])
            else:
                parts.append(str(item))
        return "\n".join(parts)
    return str(content)


# 1. Define Shared Graph State
class WorkflowState(TypedDict):
    raw_feedback: str
    discovery_output: str
    prd_draft: str
    red_team_audit: str
    final_document: str


# 2. Define Agent Nodes
def discovery_node(state: WorkflowState):
    response = llm.invoke([
        SystemMessage(content=prompts.DISCOVERY_PROMPT),
        HumanMessage(content=f"Analyze this feedback:\n{state['raw_feedback']}")
    ])
    return {"discovery_output": extract_text(response.content)}


def prd_drafter_node(state: WorkflowState):
    response = llm.invoke([
        SystemMessage(content=prompts.PRD_DRAFTER_PROMPT),
        HumanMessage(content=f"Discovery Synthesis:\n{state['discovery_output']}")
    ])
    return {"prd_draft": extract_text(response.content)}


def red_team_node(state: WorkflowState):
    response = llm.invoke([
        SystemMessage(content=prompts.RED_TEAM_CRITIC_PROMPT),
        HumanMessage(content=f"Audit this PRD:\n{state['prd_draft']}")
    ])
    audit_text = extract_text(response.content)

    # Compile single polished downloadable PRD document
    final_doc = (
        "# Product Requirements Document (PRD)\n\n"
        "---\n\n"
        "## Executive Discovery Synthesis\n\n"
        f"{state['discovery_output']}\n\n"
        "---\n\n"
        f"{state['prd_draft']}\n\n"
        "---\n\n"
        "## Appendix: Red-Team Security & Compliance Audit\n\n"
        f"{audit_text}\n"
    )
    return {
        "red_team_audit": audit_text,
        "final_document": final_doc,
    }


# 3. Compile the Graph
def build_graph():
    builder = StateGraph(WorkflowState)
    builder.add_node("discovery", discovery_node)
    builder.add_node("drafter", prd_drafter_node)
    builder.add_node("red_team", red_team_node)

    builder.set_entry_point("discovery")
    builder.add_edge("discovery", "drafter")
    builder.add_edge("drafter", "red_team")
    builder.add_edge("red_team", END)

    return builder.compile()
