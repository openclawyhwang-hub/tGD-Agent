# tGD-Agent

**tGD 7-phase product pipeline, agentified.**

Forked from [openclawyhwang-hub/tGD](https://github.com/openclawyhwang-hub/tGD), wrapped as a Google ADK agent with AG-UI protocol and a custom Next.js frontend.

## Architecture

```
┌──────────────────┐   AG-UI/SSE    ┌──────────────────┐
│  Next.js Frontend│ ◄────────────► │  FastAPI Backend │
│  localhost:3000  │   /api/tgd/*   │  localhost:8000  │
└──────────────────┘   rewrite      └────────┬─────────┘
                                             │
                                             ▼
                                    ┌──────────────────┐
                                    │  Google ADK      │
                                    │  tgd_agent       │
                                    │  (minimax-m3)    │
                                    └────────┬─────────┘
                                             │
                                             ▼
                                    ┌──────────────────┐
                                    │  OpenCode Go API │
                                    │  7 phase tools   │
                                    └──────────────────┘
```

## 7-Phase Pipeline

| Phase | Tool | Artifact |
|-------|------|----------|
| 🗺️ MAP | `map_phase` | `MAP.md` |
| 📋 DEFINE | `define_phase` | `PRD.md` |
| 🧩 PLAN | `plan_phase` | `TASKS.md` |
| 🛠️ DEVELOP | `develop_phase` | `DEVLOG.md` |
| ✅ VERIFY | `verify_phase` | `TEST-REPORT.md` |
| 🔍 REVIEW | `review_phase` | `REVIEW.md` |
| 🚀 SHIP | `ship_phase` | `RELEASE.md` |

## Quick Start

```bash
# 1. Install deps
pip install -r requirements.txt
cd frontend && npm install && cd ..

# 2. Set up API key (uses Hermes OPENCODE_GO_API_KEY by default)
cp .env.example .env
# edit .env: set OPENAI_API_KEY=... (or OPENCODE_GO_API_KEY from Hermes)

# 3. Run
bash run.sh
# → Backend: http://localhost:8000
# → Frontend: http://localhost:3000
```

Or run separately:
```bash
bash start_backend.sh  # terminal 1
cd frontend && npx next dev --port 3000  # terminal 2
```

## Environment

| Variable | Default | Description |
|----------|---------|-------------|
| `TGD_MODEL` | `openai/minimax-m3` | Agent model (litellm format) |
| `OPENAI_API_KEY` | (from Hermes) | OpenAI-compatible API key |
| `OPENAI_API_BASE` | `https://opencode.ai/zen/go/v1` | API endpoint |
| `TGD_BACKEND_PORT` | `8000` | Backend port |

## Development

- **Backend**: `backend/server.py` (AG-UI middleware)
- **Agent**: `agents/tgd_agent/agent.py` (Google ADK Agent)
- **Tools**: `agents/tgd_agent/tools/phase_tools.py` (7 phase functions)
- **Frontend**: `frontend/src/app/` (Next.js 14 App Router)
- **Artifact output**: `projects/<project-name>/<PHASE>.md`

## Sign-off Protocol

Each artifact has a `## Sign-off` section at the bottom. tGD-Agent blocks
phase transitions until the previous phase's sign-offs are complete.

| Role | Phases |
|------|--------|
| **PM** | DEFINE (PRD), SHIP (final) |
| **DEV** | PLAN, DEVELOP, REVIEW |
| **QA** | VERIFY, REVIEW |

## Cron Automation

See `.claude/commands/` for slash commands. Scheduled jobs run hourly via
Hermes cron, delivering to Slack `#tgd-agent` channel.

## License

MIT (inherited from upstream tGD).
