from typing import Literal

from langchain_core.messages import HumanMessage

from solaris_support.config import ROUTER_MODEL
from solaris_support.graph.state import AgentState
from solaris_support.llm import invoke_with_model_fallback


def _latest_user_text(state: AgentState) -> str:
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            return msg.content
    return ""


def route_intent(state: AgentState) -> Literal["technical", "billing"]:
    user_text = _latest_user_text(state)

    prompt = (
        "You are an intent router for Solaris support.\n"
        "Choose one label only:\n"
        "- technical: troubleshooting, maintenance, specs, error codes, product behavior, and conversation-memory questions (like name recall)\n"
        "- billing: refund, invoice, payment, credit, return policy disputes\n\n"
        f"User message: {user_text}\n\n"
        "Return exactly one word: technical or billing."
    )
    result = invoke_with_model_fallback(
        prompt=prompt, temperature=0, preferred_model=ROUTER_MODEL
    ).strip().lower()
    return "billing" if "billing" in result else "technical"


def router_node(state: AgentState) -> dict:
    decision = route_intent(state)
    return {"next_step": decision}
