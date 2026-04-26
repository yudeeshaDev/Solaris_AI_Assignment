from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from solaris_support.agents.billing import billing_agent
from solaris_support.agents.router import router_node
from solaris_support.agents.technical import technical_agent
from solaris_support.graph.state import AgentState
from solaris_support.rag.vector_store import build_or_load_vectorstore


def build_app():
    vectorstore = build_or_load_vectorstore()
    retriever = vectorstore.as_retriever(
        search_type="mmr",
        search_kwargs={"k": 6, "fetch_k": 20},
    )

    workflow = StateGraph(AgentState)
    workflow.add_node("router", router_node)
    workflow.add_node("technical", lambda state: technical_agent(state, retriever))
    workflow.add_node("billing", billing_agent)

    workflow.set_entry_point("router")
    workflow.add_conditional_edges(
        "router",
        lambda state: state["next_step"],
        {"technical": "technical", "billing": "billing"},
    )
    workflow.add_edge("technical", END)
    workflow.add_edge("billing", END)

    memory = MemorySaver()
    return workflow.compile(checkpointer=memory)
