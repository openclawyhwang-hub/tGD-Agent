"use client";

import { useEffect, useRef, useState } from "react";

type Role = "user" | "assistant" | "thinking" | "error";
interface Message { id: number; role: Role; content: string; }
interface Session { id: string; lastUpdate: number; events: number; active: boolean; }

const PHASES = [
  { key: "MAP", emoji: "🗺️" },
  { key: "DEFINE", emoji: "📋" },
  { key: "PLAN", emoji: "🧩" },
  { key: "DEVELOP", emoji: "🛠️" },
  { key: "VERIFY", emoji: "✅" },
  { key: "REVIEW", emoji: "🔍" },
  { key: "SHIP", emoji: "🚀" },
];

const USER_ID = "elon"; // hardcoded for now; in real use, pull from auth/SSO

function genThreadId() {
  return `s-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
}

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<"connected" | "busy" | "offline">("offline");
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeThread, setActiveThread] = useState<string>(genThreadId());
  const idRef = useRef(0);
  const chatRef = useRef<HTMLDivElement>(null);
  const activeThreadRef = useRef(activeThread);
  activeThreadRef.current = activeThread;

  // Health check
  useEffect(() => {
    fetch("/api/tgd/health")
      .then((r) => r.ok ? r.json() : null)
      .then((d) => setStatus(d?.ok ? "connected" : "offline"))
      .catch(() => setStatus("offline"));
  }, []);

  // Load sessions list
  const refreshSessions = async () => {
    try {
      const r = await fetch(`/api/tgd/sessions?user_id=${USER_ID}`);
      if (!r.ok) return;
      const d = await r.json();
      const list: Session[] = (d.sessions || []).map((s: any) => {
        const stateKeys = s.state_keys || [];
        // Active proxy: session has been touched recently (state has keys OR events exist)
        const hasState = stateKeys.length > 0;
        return {
          id: s.id,
          lastUpdate: s.last_update_time || 0,
          events: s.events_count || 0,
          active: hasState,
        };
      });
      // Sort: active sessions first, then by recency
      list.sort((a, b) => {
        if (a.active && !b.active) return -1;
        if (!a.active && b.active) return 1;
        return b.lastUpdate - a.lastUpdate;
      });
      setSessions(list);
      // Auto-select most recent active if none selected
      setActiveThread((cur) =>
        list.find((s) => s.id === cur) ? cur : (list[0]?.id || genThreadId())
      );
    } catch { /* ignore */ }
  };

  useEffect(() => { refreshSessions(); }, []);

  // Auto-scroll
  useEffect(() => {
    chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  // New session
  const newSession = async () => {
    setMessages([]);
    setActiveThread(genThreadId());
  };

  // Switch session — clear messages (each session loads its own on first AG-UI run)
  const switchSession = (sid: string) => {
    if (busy) return;
    setMessages([]);
    setActiveThread(sid);
  };

  // Delete session
  const deleteSession = async (sid: string) => {
    if (busy) return;
    if (!confirm(`Delete session "${sid}"?`)) return;
    try {
      await fetch(`/api/tgd/sessions/${encodeURIComponent(sid)}?user_id=${USER_ID}`, {
        method: "DELETE",
      });
      await refreshSessions();
      if (activeThread === sid) {
        const remaining = sessions.filter((s) => s.id !== sid);
        setActiveThread(remaining[0]?.id || genThreadId());
        setMessages([]);
      }
    } catch { /* ignore */ }
  };

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    setBusy(true);
    setStatus("busy");

    const userId = ++idRef.current;
    const threadId = activeThreadRef.current;
    setMessages((m) => [...m, { id: userId, role: "user", content: text }]);

    const asstId = ++idRef.current;
    let isThinking = true;

    try {
      const resp = await fetch("/api/tgd/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          agent_id: "tgd_agent",
          session_id: threadId,
          threadId,
          runId: `r-${userId}`,
          state: {},
          messages: [{ role: "user", id: `m-${userId}`, content: [{ type: "text", text }] }],
          tools: [],
          context: [],
          forwardedProps: { user_id: USER_ID },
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
                if (ev.delta?.includes("<think>")) {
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
            } else if (ev.type === "RUN_ERROR") {
              setMessages((m) => [...m, { id: ++idRef.current, role: "error", content: `❌ ${ev.message}` }]);
            }
          } catch { /* ignore */ }
        }
      }
      // Refresh session list (new session may have been created)
      refreshSessions();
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

        <div className="section">
          <div className="section-header">
            <span>Sessions ({sessions.length})</span>
            <button className="icon-btn" onClick={newSession} title="New session">+</button>
          </div>
          <div className="session-list">
            {sessions.length === 0 && (
              <div className="session-empty">No sessions yet. Send a message to create one.</div>
            )}
            {sessions.map((s) => (
              <div
                key={s.id}
                className={`session-item ${s.id === activeThread ? "active" : ""}`}
                onClick={() => switchSession(s.id)}
              >
                <div className="session-info">
                  <div className="session-id">
                    {s.active && <span className="session-dot" />}
                    {s.id.length > 16 ? s.id.slice(0, 14) + "…" : s.id}
                  </div>
                  <div className="session-meta">
                    {s.events > 0 ? `${s.events} ${s.events === 1 ? "event" : "events"}` : "new"}
                  </div>
                </div>
                <button
                  className="session-del"
                  onClick={(e) => { e.stopPropagation(); deleteSession(s.id); }}
                  title="Delete session"
                >×</button>
              </div>
            ))}
          </div>
        </div>

        <div className="section">
          <div className="section-header"><span>Phases</span></div>
          <div className="phases">
            {PHASES.map((p) => (
              <div key={p.key} className="phase">
                <span className="phase-emoji">{p.emoji}</span>
                <span>{p.key}</span>
              </div>
            ))}
          </div>
        </div>
      </aside>

      <main className="main">
        <div className="thread-header">
          <span className="thread-label">Session</span>
          <code className="thread-id">{activeThread}</code>
          <span className="thread-user">user: <strong>{USER_ID}</strong></span>
        </div>
        <div className="chat" ref={chatRef}>
          {messages.length === 0 && (
            <div className="message assistant">
              👋 歡迎使用 tGD-Agent！告訴我你想打造什麼產品，或輸入「進度」查看目前專案。
              <br /><br />
              <em>你目前有 {sessions.length} 個 session，最多 20 個並行。點左側 + 開始新對話。</em>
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
