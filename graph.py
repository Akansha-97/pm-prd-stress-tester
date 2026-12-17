from typing import TypedDict
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END
import prompts

load_dotenv()

llm = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.2)

# 1. Define Shared Graph State
class WorkflowState(TypedDict):
    raw_feedback: str
    discovery_output: str
    prd_draft: str
    red_team_audit: str

# 2. Define Agent Nodes
def discovery_node(state: WorkflowState):
    response = llm.invoke([
        SystemMessage(content=prompts.DISCOVERY_PROMPT),
        HumanMessage(content=f"Analyze this feedback:\n{state['raw_feedback']}")
    ])
    return {"discovery_output": response.content}

def prd_drafter_node(state: WorkflowState):
    response = llm.invoke([
        SystemMessage(content=prompts.PRD_DRAFTER_PROMPT),
        HumanMessage(content=f"Discovery Synthesis:\n{state['discovery_output']}")
    ])
    return {"prd_draft": response.content}

def red_team_node(state: WorkflowState):
    response = llm.invoke([
        SystemMessage(content=prompts.RED_TEAM_CRITIC_PROMPT),
        HumanMessage(content=f"Audit this PRD:\n{state['prd_draft']}")
    ])
    return {"red_team_audit": response.content}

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
