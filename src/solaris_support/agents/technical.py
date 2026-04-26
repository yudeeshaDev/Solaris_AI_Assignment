from langchain_core.messages import AIMessage, HumanMessage

from solaris_support.config import AGENT_MODEL
from solaris_support.graph.state import AgentState
from solaris_support.llm import invoke_with_model_fallback


def _latest_user_text(state: AgentState) -> str:
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            return msg.content
    return ""


def _format_conversation(state: AgentState) -> str:
    lines: list[str] = []
    for m in state["messages"]:
        if isinstance(m, HumanMessage):
            lines.append(f"Customer: {m.content}")
        elif isinstance(m, AIMessage):
            lines.append(f"Assistant: {m.content}")
    return "\n".join(lines)


def technical_agent(state: AgentState, retriever) -> dict:
    question = _latest_user_text(state)
    history = _format_conversation(state)

    retrieved_docs = retriever.invoke(question)
    context = "\n\n".join(doc.page_content for doc in retrieved_docs)

    prompt = (
        "You are Solaris Technical Support.\n"
        "Use the conversation history and the knowledge-base context below.\n"
        "For follow-ups, memory questions, or anything that depends on earlier turns, rely on the conversation history.\n"
        "For product specs, cleaning, and technical facts, rely on the context when it is relevant.\n"
        "If the answer is not in the context or history, say so clearly.\n\n"
        f"Conversation:\n{history}\n\n"
        f"Knowledge-base context:\n{context}\n\n"
        "Answer the customer's latest message (last Customer line above)."
    )
    answer = invoke_with_model_fallback(
        prompt=prompt, temperature=0.0, preferred_model=AGENT_MODEL
    )
    return {"messages": [AIMessage(content=answer)]}
