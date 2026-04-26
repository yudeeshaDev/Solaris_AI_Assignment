from collections.abc import Iterable

from langchain_google_genai import ChatGoogleGenerativeAI


def _candidate_models(preferred: str) -> list[str]:
    fallback = [
        preferred,
        "gemini-2.5-flash",
        "gemini-1.5-flash",
    ]
    seen = set()
    ordered = []
    for model in fallback:
        if model and model not in seen:
            seen.add(model)
            ordered.append(model)
    return ordered


def invoke_with_model_fallback(prompt: str, temperature: float, preferred_model: str) -> str:
    errors: list[str] = []
    for model in _candidate_models(preferred_model):
        try:
            llm = ChatGoogleGenerativeAI(model=model, temperature=temperature)
            return llm.invoke(prompt).content
        except Exception as exc:  # noqa: BLE001
            message = str(exc)
            # Keep trying only for model availability/access style errors.
            retriable_markers: Iterable[str] = (
                "NOT_FOUND",
                "not found",
                "no longer available",
                "permission",
                "PERMISSION_DENIED",
            )
            if any(marker in message for marker in retriable_markers):
                errors.append(f"{model}: {message}")
                continue
            raise
    raise RuntimeError(
        "No accessible Gemini chat model found. Tried: "
        + ", ".join(_candidate_models(preferred_model))
    ) from Exception(" | ".join(errors))
