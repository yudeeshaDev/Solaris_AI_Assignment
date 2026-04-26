from langchain_core.messages import AIMessage, HumanMessage

from solaris_support.config import AGENT_MODEL
from solaris_support.graph.state import AgentState
from solaris_support.llm import invoke_with_model_fallback


def _latest_user_text(state: AgentState) -> str:
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            return msg.content
    return ""


def billing_agent(state: AgentState) -> dict:
    question = _latest_user_text(state)
    prompt = (
        "You are Solaris Billing Support.\n"
        "Handle billing/refund/payment policy queries only.\n"
        "If asked about technical diagnostics, ask to connect technical support.\n\n"
        f"Customer question: {question}"
    )
    answer = invoke_with_model_fallback(
        prompt=prompt, temperature=0.1, preferred_model=AGENT_MODEL
    )
    return {"messages": [AIMessage(content=answer)]}
