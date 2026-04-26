import { useMemo, useState } from "react";

const QUICK_REPLIES = [
  "How do I clean my solar panels safely?",
  "My inverter shows an error. What should I check?",
];

function App() {
  const [threadId, setThreadId] = useState("user-1");
  const [message, setMessage] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hi! I am Solaris Support. Ask me technical or billing questions.",
      route: null,
    },
  ]);

  const canSend = useMemo(
    () => message.trim().length > 0 && !isSending,
    [message, isSending],
  );

  async function sendMessage(textToSend) {
    const clean = textToSend.trim();
    if (!clean || isSending) {
      return;
    }

    setIsSending(true);
    setMessages((prev) => [...prev, { role: "user", text: clean, route: null }]);
    setMessage("");

    try {
      const response = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          thread_id: threadId.trim() || "user-1",
          message: clean,
        }),
      });

      const data = await response.json();
      if (!response.ok || data.error) {
        throw new Error(data.error || "Request failed");
      }

      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: data.reply, route: data.route || "unknown" },
      ]);
    } catch (error) {
      const msg = error instanceof Error ? error.message : String(error);
      const isKeyOrInit =
        /GOOGLE_API_KEY|Backend failed to initialize|UNAUTHENTICATED/i.test(msg);
      const isNetwork =
        error instanceof TypeError && /fetch|Failed to fetch|NetworkError/i.test(msg);

      if (import.meta.env.DEV) {
        console.error("[solaris-support-ui] chat request failed", error);
      }

      let userText =
        "Something went wrong. Please try again in a moment.";
      if (isKeyOrInit) {
        userText =
          "The assistant is temporarily unavailable. Please try again later.";
      } else if (isNetwork) {
        userText =
          "Could not reach the service. Check your connection and try again.";
      }

      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: userText, route: null },
      ]);
    } finally {
      setIsSending(false);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    sendMessage(message);
  }

  function handleQuickReply(text) {
    sendMessage(text);
  }

  return (
    <div className="page">
      <div className="chat-shell">
        <header className="chat-header">
          <div className="brand-dot" />
          <div>
            <h1>Solaris Support</h1>
            <p>Interactive multi-agent</p>
          </div>
        </header>

        <div className="thread-row">
          <label htmlFor="thread-id">Thread ID</label>
          <input
            id="thread-id"
            value={threadId}
            onChange={(event) => setThreadId(event.target.value)}
            placeholder="user-1"
          />
          <button
            type="button"
            className="ghost"
            onClick={() =>
              setMessages([
                {
                  role: "assistant",
                  text: "Chat cleared. Continue with same thread for memory or switch thread ID for a fresh conversation.",
                  route: null,
                },
              ])
            }
          >
            Clear chat
          </button>
        </div>

        <section className="messages">
          {messages.map((msg, idx) => (
            <article key={`${msg.role}-${idx}`} className={`bubble ${msg.role}`}>
              <p>{msg.text}</p>
              {msg.route ? <span className="route">Route: {msg.route}</span> : null}
            </article>
          ))}
        </section>

        <div className="quick-replies">
          {QUICK_REPLIES.map((text) => (
            <button
              key={text}
              type="button"
              disabled={isSending}
              onClick={() => handleQuickReply(text)}
            >
              {text}
            </button>
          ))}
        </div>

        <form className="composer" onSubmit={handleSubmit}>
          <input
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            placeholder="Ask technical or billing question..."
            disabled={isSending}
          />
          <button type="submit" disabled={!canSend}>
            {isSending ? "Sending..." : "Send"}
          </button>
        </form>
      </div>
    </div>
  );
}

export default App;
