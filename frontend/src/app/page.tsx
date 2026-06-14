"use client";

import { useEffect, useRef, useState } from "react";

type Role = "user" | "assistant" | "thinking" | "error";
interface Message { id: number; role: Role; content: string; }

const PHASES = [
  { key: "MAP", emoji: "🗺️" },
  { key: "DEFINE", emoji: "📋" },
  { key: "PLAN", emoji: "🧩" },
  { key: "DEVELOP", emoji: "🛠️" },
  { key: "VERIFY", emoji: "✅" },
  { key: "REVIEW", emoji: "🔍" },
  { key: "SHIP", emoji: "🚀" },
];

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<"connected" | "busy" | "offline">("offline");
  const idRef = useRef(0);
  const chatRef = useRef<HTMLDivElement>(null);

  // Health check on mount
  useEffect(() => {
    fetch("/api/tgd/health")
      .then((r) => r.ok ? r.json() : null)
      .then((d) => setStatus(d?.ok ? "connected" : "offline"))
      .catch(() => setStatus("offline"));
  }, []);

  // Auto-scroll
  useEffect(() => {
    chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    setBusy(true);
    setStatus("busy");

    const userId = ++idRef.current;
    setMessages((m) => [...m, { id: userId, role: "user", content: text }]);

    // Buffer assistant message
    const asstId = ++idRef.current;
    let buffer = "";
    let isThinking = true;

    try {
      const resp = await fetch("/api/tgd/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          agent_id: "tgd_agent",
          session_id: `web-${Date.now()}`,
          threadId: `t-${userId}`,
          runId: `r-${userId}`,
          state: {},
          messages: [{ role: "user", id: `m-${userId}`, content: [{ type: "text", text }] }],
          tools: [],
          context: [],
          forwardedProps: {},
        }),
      });

      if (!resp.ok || !resp.body) {
        throw new Error(`HTTP ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value, { stream: true });
        for (const line of chunk.split("\n")) {
          if (!line.startsWith("data: ")) continue;
          const payload = line.slice(6).trim();
          if (!payload) continue;
          try {
            const ev = JSON.parse(payload);
            if (ev.type === "TEXT_MESSAGE_CONTENT") {
              if (isThinking) {
                // First content event — if it looks like a <think> block, mark as thinking
                if (buffer === "" && ev.delta?.includes("<think>")) {
                  setMessages((m) => [...m, { id: asstId, role: "thinking", content: ev.delta }]);
                } else {
                  isThinking = false;
                  setMessages((m) => [...m, { id: asstId, role: "assistant", content: ev.delta }]);
                }
              } else {
                setMessages((m) =>
                  m.map((msg) => msg.id === asstId ? { ...msg, content: msg.content + ev.delta } : msg)
                );
              }
              buffer += ev.delta;
            } else if (ev.type === "RUN_ERROR") {
              setMessages((m) => [...m, { id: ++idRef.current, role: "error", content: `❌ ${ev.message}` }]);
            }
          } catch { /* ignore parse errors */ }
        }
      }
    } catch (e: any) {
      setMessages((m) => [...m, { id: ++idRef.current, role: "error", content: `連線錯誤: ${e.message}` }]);
    } finally {
      setBusy(false);
      setStatus("connected");
    }
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <h1>tGD-Agent</h1>
        <div className="subtitle">7-phase product pipeline</div>
        <div className={`status ${status}`}>
          <span className="dot"></span>
          {status === "connected" && "Backend ready"}
          {status === "busy" && "Thinking..."}
          {status === "offline" && "Backend offline"}
        </div>
        <div className="phases">
          {PHASES.map((p) => (
            <div key={p.key} className="phase">
              <span className="phase-emoji">{p.emoji}</span>
              <span>{p.key}</span>
            </div>
          ))}
        </div>
      </aside>

      <main className="main">
        <div className="chat" ref={chatRef}>
          {messages.length === 0 && (
            <div className="message assistant">
              👋 歡迎使用 tGD-Agent！告訴我你想打造什麼產品，或輸入「進度」查看目前專案。
            </div>
          )}
          {messages.map((m) => (
            <div key={m.id} className={`message ${m.role}`}>{m.content}</div>
          ))}
        </div>
        <div className="composer">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && send()}
            placeholder="輸入訊息... (Enter 送出)"
            disabled={busy}
          />
          <button onClick={send} disabled={busy || !input.trim()}>
            {busy ? "..." : "送出"}
          </button>
        </div>
      </main>
    </div>
  );
}
