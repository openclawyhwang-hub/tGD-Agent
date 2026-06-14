"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { useA2ui } from "../hooks/useA2ui";
import { A2uiRenderer } from "../components/A2uiRenderer";

type Role = "user" | "assistant" | "thinking" | "error";
interface Message { id: number; role: Role; content: string; }
interface Session {
  id: string;
  lastUpdate: number;
  events: number;
  stateKeys: string[];
}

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

// ─── Reconstruct messages from backend session events ────────────
// Backend returns ADK-style events: {author, content: {role, parts: [{text}|{function_call}|{function_response}]}}
function eventsToMessages(events: any[]): Message[] {
  const out: Message[] = [];
  let counter = 0;

  for (const ev of events || []) {
    if (!ev) continue;
    const content = ev.content;
    if (!content || !content.parts) continue;
    const role: Role = (ev.author && ev.author !== "user") ? "assistant" : "user";
    for (const part of content.parts) {
      // Plain text
      if (part.text) {
        const text = String(part.text);
        // Detect thinking blocks
        if (role === "assistant" && text.includes("<think>")) {
          // Split at </think>
          const closeIdx = text.indexOf("</think>");
          if (closeIdx !== -1) {
            const thinkPart = text.slice(0, closeIdx + 8);
            const realPart = text.slice(closeIdx + 8).trim();
            out.push({ id: ++counter, role: "thinking", content: thinkPart });
            if (realPart) {
              out.push({ id: ++counter, role: "assistant", content: realPart });
            }
          } else {
            out.push({ id: ++counter, role: "thinking", content: text });
          }
        } else {
          out.push({ id: ++counter, role, content: text });
        }
      }
      // Function call → show as assistant "calling tool" line
      if (part.function_call) {
        const fc = part.function_call;
        const args = JSON.stringify(fc.args || {}, null, 2);
        out.push({
          id: ++counter,
          role: "thinking",
          content: `🔧 **tool call:** \`${fc.name}\`\n\`\`\`json\n${args}\n\`\`\``,
        });
      }
      // Function response → tool result line
      if (part.function_response) {
        const fr = part.function_response;
        const resp = typeof fr.response === "string" ? fr.response : JSON.stringify(fr.response || {}, null, 2);
        out.push({
          id: ++counter,
          role: "thinking",
          content: `📥 **${fr.name}** →\n\`\`\`\n${resp.slice(0, 800)}${resp.length > 800 ? "\n…" : ""}\n\`\`\``,
        });
      }
    }
  }
  return out;
}

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<"connected" | "busy" | "offline">("offline");
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeThread, setActiveThread] = useState<string>(genThreadId());
  const [loading, setLoading] = useState(false);

  // Per-session message cache so switching is instant; populated on first switch from backend
  const cacheRef = useRef<Map<string, Message[]>>(new Map());
  const idRef = useRef(0);
  const chatRef = useRef<HTMLDivElement>(null);
  const activeThreadRef = useRef(activeThread);
  activeThreadRef.current = activeThread;

  // A2UI integration
  const { surfaces, processMessages, getSurface } = useA2ui();

  // Health check
  useEffect(() => {
    fetch("/api/tgd/health")
      .then((r) => r.ok ? r.json() : null)
      .then((d) => setStatus(d?.ok ? "connected" : "offline"))
      .catch(() => setStatus("offline"));
  }, []);

  const refreshSessions = useCallback(async () => {
    try {
      const r = await fetch(`/api/tgd/sessions?user_id=${USER_ID}`);
      if (!r.ok) return;
      const d = await r.json();
      const list: Session[] = (d.sessions || []).map((s: any) => ({
        id: s.id,
        lastUpdate: s.last_update_time || 0,
        events: s.events_count || 0,
        stateKeys: s.state_keys || [],
      }));
      // Active = has events OR has state
      list.forEach((s) => {
        (s as any)._active = s.events > 0 || s.stateKeys.length > 0;
      });
      list.sort((a: any, b: any) => {
        if (a._active && !b._active) return -1;
        if (!a._active && b._active) return 1;
        return b.lastUpdate - a.lastUpdate;
      });
      setSessions(list);
    } catch { /* ignore */ }
  }, []);

  useEffect(() => { refreshSessions(); }, [refreshSessions]);

  // Auto-scroll
  useEffect(() => {
    chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  // Load messages for a threadId from cache or backend
  const loadMessagesFor = useCallback(async (threadId: string): Promise<Message[]> => {
    if (cacheRef.current.has(threadId)) {
      return cacheRef.current.get(threadId)!;
    }
    try {
      const r = await fetch(`/api/tgd/sessions/${encodeURIComponent(threadId)}?user_id=${USER_ID}`);
      if (!r.ok) return [];
      const d = await r.json();
      const events: any[] = d.events || [];
      const msgs = eventsToMessages(events);
      cacheRef.current.set(threadId, msgs);
      return msgs;
    } catch {
      return [];
    }
  }, []);

  // New session
  const newSession = useCallback(async () => {
    if (busy) return;
    // Cache current messages before clearing
    if (messages.length > 0) {
      cacheRef.current.set(activeThread, messages);
    }
    setMessages([]);
    setActiveThread(genThreadId());
  }, [busy, messages, activeThread]);

  // Switch session — restore from cache, hydrate from backend if cold
  const switchSession = useCallback(async (sid: string) => {
    if (busy || sid === activeThread) return;
    // Save current session's messages to cache
    if (messages.length > 0) {
      cacheRef.current.set(activeThread, messages);
    }
    setActiveThread(sid);
    // Instant from cache
    if (cacheRef.current.has(sid)) {
      setMessages(cacheRef.current.get(sid)!);
    } else {
      // Hydrate from backend
      setLoading(true);
      const msgs = await loadMessagesFor(sid);
      setMessages(msgs);
      setLoading(false);
    }
  }, [busy, activeThread, messages, loadMessagesFor]);

  // Delete session
  const deleteSession = useCallback(async (sid: string) => {
    if (busy) return;
    if (!confirm(`Delete session "${sid}"?`)) return;
    try {
      await fetch(`/api/tgd/sessions/${encodeURIComponent(sid)}?user_id=${USER_ID}`, {
        method: "DELETE",
      });
      cacheRef.current.delete(sid);
      await refreshSessions();
      if (activeThread === sid) {
        const remaining = sessions.filter((s) => s.id !== sid);
        setActiveThread(remaining[0]?.id || genThreadId());
        setMessages([]);
      }
    } catch { /* ignore */ }
  }, [busy, activeThread, sessions, refreshSessions]);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    setInput("");
    setBusy(true);
    setStatus("busy");

    const userId = ++idRef.current;
    const threadId = activeThreadRef.current;
    const userMsg: Message = { id: userId, role: "user", content: text };
    setMessages((m) => {
      const next = [...m, userMsg];
      cacheRef.current.set(threadId, next);
      return next;
    });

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
            if (ev.type === "CUSTOM" && ev.name === "a2ui") {
              // A2UI surface message from backend
              try {
                const a2uiMsgs = JSON.parse(ev.value);
                processMessages(Array.isArray(a2uiMsgs) ? a2uiMsgs : [a2uiMsgs]);
              } catch { /* ignore A2UI parse errors */ }
            } else if (ev.type === "TEXT_MESSAGE_CONTENT") {
              setMessages((m) => {
                if (isThinking) {
                  if (ev.delta?.includes("<think>")) {
                    isThinking = false;
                    const next = [...m, { id: asstId, role: "thinking" as Role, content: ev.delta }];
                    cacheRef.current.set(threadId, next);
                    return next;
                  } else {
                    isThinking = false;
                    const next = [...m, { id: asstId, role: "assistant" as Role, content: ev.delta }];
                    cacheRef.current.set(threadId, next);
                    return next;
                  }
                } else {
                  const next = m.map((msg) =>
                    msg.id === asstId ? { ...msg, content: msg.content + ev.delta } : msg
                  );
                  cacheRef.current.set(threadId, next);
                  return next;
                }
              });
            } else if (ev.type === "RUN_ERROR") {
              setMessages((m) => {
                const next = [...m, { id: ++idRef.current, role: "error" as Role, content: `❌ ${ev.message}` }];
                cacheRef.current.set(threadId, next);
                return next;
              });
            }
          } catch { /* ignore parse errors */ }
        }
      }
      refreshSessions();
    } catch (e: any) {
      setMessages((m) => {
        const next = [...m, { id: ++idRef.current, role: "error" as Role, content: `連線錯誤: ${e.message}` }];
        cacheRef.current.set(threadId, next);
        return next;
      });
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
            <button className="icon-btn" onClick={newSession} title="New session" disabled={busy}>+</button>
          </div>
          <div className="session-list">
            {sessions.length === 0 && (
              <div className="session-empty">No sessions yet. Send a message to create one.</div>
            )}
            {sessions.map((s) => {
              const isActive = s.id === activeThread;
              const isActiveSession = s.events > 0 || s.stateKeys.length > 0;
              return (
                <div
                  key={s.id}
                  className={`session-item ${isActive ? "active" : ""}`}
                  onClick={() => switchSession(s.id)}
                >
                  <div className="session-info">
                    <div className="session-id">
                      {isActiveSession && <span className="session-dot" />}
                      {s.id.length > 18 ? s.id.slice(0, 16) + "…" : s.id}
                    </div>
                    <div className="session-meta">
                      {s.events > 0 ? `${s.events} evt` : "new"}
                    </div>
                  </div>
                  <button
                    className="session-del"
                    onClick={(e) => { e.stopPropagation(); deleteSession(s.id); }}
                    title="Delete session"
                  >×</button>
                </div>
              );
            })}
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
          {loading && <span className="thread-loading">⏳ loading…</span>}
        </div>
        <div className="chat" ref={chatRef}>
          {messages.length === 0 && !loading && (
            <div className="message assistant">
              👋 歡迎使用 tGD-Agent！告訴我你想打造什麼產品，或輸入「進度」查看目前專案。
              <br /><br />
              <em>左側有 {sessions.length} 個 session，點 + 開新對話，點現有 session 可切換查看歷史訊息。</em>
            </div>
          )}
          {loading && (
            <div className="message thinking">⏳ Loading session history…</div>
          )}
          {messages.map((m) => (
            <div key={m.id} className={`message ${m.role}`}>{m.content}</div>
          ))}
          {surfaces.size > 0 && (
            <div className="a2ui-surfaces">
              {Array.from(surfaces.values()).map((surf: any) => (
                <div key={surf.id} className="a2ui-surface-wrapper">
                  <A2uiRenderer surface={surf} />
                </div>
              ))}
            </div>
          )}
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
