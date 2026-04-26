import os
import socket

from flask import Flask, jsonify, request
from langchain_core.messages import HumanMessage

from solaris_support.graph.workflow import build_app

app = Flask(__name__)
graph_app = None
startup_error = None


def _mask_key_preview(api_key: str) -> str:
    if not api_key:
        return "(missing)"
    if len(api_key) <= 8:
        return "*" * len(api_key)
    return f"{api_key[:4]}...{api_key[-4:]}"


def _build_graph_or_capture_error() -> None:
    global graph_app, startup_error
    try:
        graph_app = build_app()
        startup_error = None
    except Exception as exc:  # noqa: BLE001
        graph_app = None
        api_key = os.getenv("GOOGLE_API_KEY", "").strip()
        startup_error = (
            "Backend failed to initialize. Most common cause is invalid GOOGLE_API_KEY. "
            f"Current key preview: {_mask_key_preview(api_key)}. "
            "Set a valid Gemini API key in .env and restart backend."
        )
        app.logger.exception("Graph initialization failed: %s", exc)


_build_graph_or_capture_error()


@app.get("/")
def index():
    """API-only: chat UI is the React app under `ui/`."""
    return jsonify(
        {
            "service": "solaris-support",
            "endpoints": {"chat": "POST /chat (JSON: thread_id, message)"},
        }
    )


@app.post("/chat")
def chat():
    if startup_error:
        return jsonify({"error": startup_error}), 503

    payload = request.get_json(force=True)
    thread_id = payload.get("thread_id", "demo-user-1")
    message = payload.get("message", "").strip()
    if not message:
        return jsonify({"error": "Message is required"}), 400

    config = {"configurable": {"thread_id": thread_id}}
    route = "unknown"
    final_reply = "No response generated."

    try:
        events = graph_app.stream({"messages": [HumanMessage(content=message)]}, config=config)
        for event in events:
            for node_name, node_output in event.items():
                if node_name == "router":
                    route = node_output.get("next_step", "unknown")
                if "messages" in node_output:
                    final_reply = node_output["messages"][-1].content
        return jsonify({"route": route, "reply": final_reply})
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500


def _pick_port(host: str, preferred: int) -> int:
    candidates = [preferred, 5050, 8000, 8502, 8787, 9000]
    for port in candidates:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, port))
                return port
            except OSError:
                continue
    raise RuntimeError("No allowed local port found. Try setting APP_PORT manually.")


if __name__ == "__main__":
    host = os.getenv("APP_HOST", "127.0.0.1")
    preferred_port = int(os.getenv("APP_PORT", "5000"))
    port = _pick_port(host, preferred_port)
    if startup_error:
        print(startup_error)
    print(f"Starting Solaris demo at http://{host}:{port}")
    app.run(host=host, port=port, debug=False)
