"""
tGD-Agent Backend Server — AG-UI protocol endpoint for the tgd_agent.

Run directly:
    python -m backend.server

Or via the wrapper (loads Hermes OPENCODE_GO_API_KEY automatically):
    bash start_backend.sh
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

# ── AG-UI middleware ─────────────────────────────────────────────
tgd_adk_agent = ADKAgent(
    adk_agent=root_agent,
    app_name="tgd_agent",
    user_id="default_user",
    session_timeout_seconds=7200,
    use_in_memory_services=True,
)

app = FastAPI(
    title="tGD-Agent API",
    description="tGD 7-phase product pipeline agent powered by Google ADK + AG-UI",
    version="0.1.0",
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
    }


@app.get("/health")
def health():
    return {"ok": True}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
