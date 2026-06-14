"""
tGD-Agent Backend Server — AG-UI protocol endpoint for the tgd_agent.

ADK 2.0 / ag-ui-adk 0.6.5 multi-session setup:
  - user_id_extractor: pull user_id from RunAgentInput.forwardedProps
  - use_thread_id_as_session_id: AG-UI threadId == ADK session_id (1:1)
  - app_name_extractor: pull app_name from forwardedProps or default
  - max_sessions_per_user: cap concurrent sessions (LRU eviction)
  - InMemorySessionService: shared across all users in process
  - InMemoryMemoryService: long-term memory per user (cross-session recall)
  - InMemoryArtifactService: per-session artifacts

Run directly:
    python -m backend.server
"""
import os
import sys
from pathlib import Path

# Add repo root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# ── Configure model credentials for ADK ──────────────────────────
# Load OPENCODE_GO_API_KEY from Hermes .env if not already set
if "OPENAI_API_KEY" not in os.environ:
    _env_file = Path.home() / ".hermes" / "profiles" / "long" / ".env"
    if _env_file.exists():
        PREFIX = "OPENCODE_GO_API_KEY"
        try:
            for _line in _env_file.read_text().splitlines():
                _line = _line.strip()
                if _line.startswith(PREFIX + "="):
                    _ak = _line.split("=", 1)[1].strip().strip('"').strip("'")
                    if _ak:
                        os.environ["OPENAI_API_KEY"] = _ak
                        os.environ["OPENAI_API_BASE"] = "https://opencode.ai/zen/go/v1"
                    break
        except Exception:
            pass

from fastapi import FastAPI
from ag_ui_adk import ADKAgent, add_adk_fastapi_endpoint
import uvicorn

from agents.tgd_agent.agent import root_agent

# ── ADK 2.0 multi-session extractors ────────────────────────────
DEFAULT_APP = "tgd_agent"
DEFAULT_USER = "default_user"
MAX_SESSIONS_PER_USER = int(os.environ.get("TGD_MAX_SESSIONS", "20"))


def _extract_user_id(run_input) -> str:
    """
    Pull user_id from forwardedProps (set by frontend), else default.

    Frontend can set this to enable multi-user isolation:
        forwardedProps: { "user_id": "elon" }

    Falls back to "default_user" if not provided (single-user mode).
    """
    fp = getattr(run_input, "forwarded_props", None) or {}
    if isinstance(fp, dict):
        uid = fp.get("user_id") or fp.get("userId")
        if uid and isinstance(uid, str):
            return uid.strip()[:128]  # sanitise
    return DEFAULT_USER


def _extract_app_name(run_input) -> str:
    """Optional per-session app name override (e.g. 'tgd-staging' vs 'tgd-prod')."""
    fp = getattr(run_input, "forwarded_props", None) or {}
    if isinstance(fp, dict):
        app = fp.get("app_name") or fp.get("appName")
        if app and isinstance(app, str):
            return app.strip()[:64]
    return DEFAULT_APP


# ── AG-UI middleware: ADK 2.0 native multi-session ───────────────
tgd_adk_agent = ADKAgent(
    adk_agent=root_agent,

    # Dynamic identity per request
    user_id=None,  # required to be None when extractor is set
    user_id_extractor=_extract_user_id,
    app_name=None,
    app_name_extractor=_extract_app_name,

    # 1:1 thread ↔ session (AG-UI threadId IS the ADK session id)
    use_thread_id_as_session_id=True,

    # In-memory services (per-process; replace with persistent for prod)
    use_in_memory_services=True,

    # Session lifecycle
    session_timeout_seconds=7200,  # 2h
    cleanup_interval_seconds=300,  # 5m
    max_sessions_per_user=MAX_SESSIONS_PER_USER,
    delete_session_on_cleanup=True,
    save_session_to_memory_on_cleanup=True,  # long-term memory on session end

    # Execution limits
    execution_timeout_seconds=600,
    tool_timeout_seconds=300,
    max_concurrent_executions=20,

    # Predictive state (allow client to declare state shape)
    # predict_state=[...]  # add as needed

    # Emit periodic message snapshots (debug-friendly)
    emit_messages_snapshot=False,
)

app = FastAPI(
    title="tGD-Agent API",
    description="tGD 7-phase product pipeline agent powered by Google ADK 2.2 + AG-UI 0.6.5",
    version="0.2.0",
)

# Mount the AG-UI endpoint at /
add_adk_fastapi_endpoint(app, tgd_adk_agent, path="/")


@app.get("/")
def root():
    return {
        "agent": "tgd_agent",
        "model": os.environ.get("TGD_MODEL", "openai/minimax-m3"),
        "status": "ready",
        "protocol": "AG-UI",
        "adk_version": "2.2.0",
        "multi_session": True,
        "max_sessions_per_user": MAX_SESSIONS_PER_USER,
    }


@app.get("/health")
async def health():
    """Health + active session stats (async to support ADK 2.x session APIs)."""
    active = -1
    try:
        ss = _get_session_service()
        if ss is not None and hasattr(ss, "list_sessions"):
            try:
                sess_list = await ss.list_sessions(app_name=DEFAULT_APP, user_id=DEFAULT_USER)
                active = len(getattr(sess_list, "sessions", []) or [])
            except Exception:
                active = -1
    except Exception:
        active = -1
    return {
        "ok": True,
        "active_sessions_estimate": active,
        "user_id_extractor": "forwardedProps.user_id (default: default_user)",
    }


# ── Session management (ADK 2.0) ────────────────────────────────
from fastapi import HTTPException
from typing import Optional


def _get_session_service():
    """Resolve the session service from ADKAgent via its session manager."""
    sm = getattr(tgd_adk_agent, "_session_manager", None)
    if sm is not None:
        ss = getattr(sm, "_session_service", None) or getattr(sm, "session_service", None)
        if ss is not None:
            return ss
    for attr in ("_session_service", "session_service"):
        ss = getattr(tgd_adk_agent, attr, None)
        if ss is not None:
            return ss
    raise HTTPException(status_code=503, detail="Session service not available")


@app.get("/sessions")
async def list_sessions(user_id: Optional[str] = None, app_name: Optional[str] = None):
    """
    List all active sessions for a user.
    Defaults: user_id=default_user, app_name=tgd_agent.
    """
    ss = _get_session_service()
    uid = user_id or DEFAULT_USER
    app = app_name or DEFAULT_APP
    try:
        # ADK 2.2 / ag-ui-adk 0.6.5 RequestStateSessionService: list_sessions(*, app_name, user_id)
        result = await ss.list_sessions(app_name=app, user_id=uid)
        sessions = getattr(result, "sessions", []) or []
        return {
            "user_id": uid,
            "app_name": app,
            "count": len(sessions),
            "sessions": [
                {
                    "id": s.id,
                    "last_update_time": s.last_update_time,
                    "events_count": len(getattr(s, "events", []) or []),
                    "state_keys": list((getattr(s, "state", {}) or {}).keys()),
                }
                for s in sessions
            ],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"list_sessions failed: {e}")


@app.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    user_id: Optional[str] = None,
    app_name: Optional[str] = None,
):
    """Read full state of a specific session."""
    ss = _get_session_service()
    uid = user_id or DEFAULT_USER
    app = app_name or DEFAULT_APP
    try:
        sess = await ss.get_session(app_name=app, user_id=uid, session_id=session_id)
        if sess is None:
            raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
        return {
            "id": sess.id,
            "user_id": sess.user_id,
            "app_name": sess.app_name,
            "state": getattr(sess, "state", {}) or {},
            "events_count": len(getattr(sess, "events", []) or []),
            "last_update_time": getattr(sess, "last_update_time", None),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"get_session failed: {e}")


@app.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    user_id: Optional[str] = None,
    app_name: Optional[str] = None,
):
    """Kill a session explicitly (force cleanup)."""
    ss = _get_session_service()
    uid = user_id or DEFAULT_USER
    app = app_name or DEFAULT_APP
    try:
        await ss.delete_session(app_name=app, user_id=uid, session_id=session_id)
        return {"ok": True, "deleted": session_id, "user_id": uid, "app_name": app}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"delete_session failed: {e}")


if __name__ == "__main__":
    port = int(os.environ.get("TGD_BACKEND_PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
