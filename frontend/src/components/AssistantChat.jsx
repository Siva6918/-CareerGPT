import { useEffect, useRef, useState } from "react";
import "./AssistantChat.css";

export default function AssistantChat({ api }) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef(null);

  useEffect(() => {
    if (!open) return;
    api
      .get("/api/assistant/history")
      .then((r) => setMessages(Array.isArray(r.data?.messages) ? r.data.messages : []))
      .catch(() => {});
  }, [open, api]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [messages, busy, open]);

  async function send(e) {
    e?.preventDefault();
    const message = text.trim();
    if (!message || busy) return;
    setText("");
    setMessages((m) => [...m, { role: "user", content: message }]);
    setBusy(true);
    try {
      const r = await api.post("/api/assistant/chat", { message }, { timeout: 60000 });
      setMessages((m) => [...m, { role: "assistant", content: r.data?.reply || "No reply returned." }]);
    } catch {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: "I couldn't reply just now. Please try again." },
      ]);
    } finally {
      setBusy(false);
    }
  }

  async function forget() {
    if (!window.confirm("Delete this chat and everything the assistant remembered from it?")) return;
    try {
      await api.delete("/api/assistant/memory");
      setMessages([]);
    } catch {
      // keep existing messages if request fails
    }
  }

  if (!open) {
    return (
      <button
        type="button"
        className="ac-fab"
        onClick={() => setOpen(true)}
        aria-label="Open assistant"
        title="CareerGPT Assistant"
      >
        💬
      </button>
    );
  }

  return (
    <section className="ac-panel" aria-label="CareerGPT Assistant">
      <header>
        <strong>CareerGPT Assistant</strong>
        <span>
          <button type="button" onClick={forget}>
            Forget me
          </button>
          <button type="button" onClick={() => setOpen(false)} aria-label="Close assistant">
            ✕
          </button>
        </span>
      </header>
      <div className="ac-list">
        {!messages.length && (
          <p className="ac-hint">
            Ask about this site, your progress, how to improve, or anything else.
          </p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`ac-msg ${m.role}`}>
            {m.content}
          </div>
        ))}
        {busy && <div className="ac-msg assistant">Typing…</div>}
        <div ref={bottom} />
      </div>
      <form onSubmit={send}>
        <textarea
          rows={2}
          value={text}
          maxLength={4000}
          placeholder="Type a message"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              send(e);
            }
          }}
        />
        <button type="submit" disabled={busy || !text.trim()}>
          Send
        </button>
      </form>
    </section>
  );
}
