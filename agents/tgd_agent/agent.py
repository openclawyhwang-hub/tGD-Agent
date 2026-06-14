"""
tGD-Agent root agent — Google ADK agent wrapping tGD's 7-phase lifecycle.

Model: configurable via env var TGD_MODEL (default openai/minimax-m3)
Tools: 7 phase functions + status + list
Instruction: enforces tGD evidence-driven mandate + progress display

v0.4.0 A2UI integration:
- SendA2uiToClientToolset (Google A2UI v0.9) injected as a toolset
- LLM is prompted to call `send_a2ui_to_client_tool` after every phase tool
  to render a rich status card in the chat (alongside the text reply).
- A2UI JSONL is emitted as a2a DataParts through google-adk event flow,
  then intercepted by backend/server.py and forwarded as AG-UI CUSTOM events.
"""
import os
from google.adk.agents import Agent

# Compat shim MUST be imported before any a2ui-agent-sdk import.
# a2a-sdk 1.0 uses proto types; a2ui-agent-sdk 0.2.4 expects v0.3 dataclasses.
from backend.a2ui_compat import DataPart  # noqa: F401 — applies shim

from a2ui.adk.send_a2ui_to_client_toolset import SendA2uiToClientToolset
from a2ui.schema.manager import A2uiSchemaManager
from a2ui.basic_catalog.provider import BasicCatalog

from agents.tgd_agent.tools.phase_tools import (
    map_phase, define_phase, plan_phase, develop_phase,
    verify_phase, review_phase, ship_phase,
    tgd_status, list_projects, progress_bar,
    PROGRESS_PHASES, PROGRESS_EMOJI,
)

# Resolve model: env override > default
MODEL = os.environ.get("TGD_MODEL", "openai/minimax-m3")

# Build A2UI v0.9 schema manager + bundled basic catalog
# (text, image, button, card, row, column — the 6 official A2UI v0.9 primitives)
_a2ui_schema_manager = A2uiSchemaManager(
    version="0.9",
    catalogs=[BasicCatalog.get_config(version="0.9")],
)
_a2ui_catalog = _a2ui_schema_manager.get_selected_catalog()
_a2ui_examples = _a2ui_schema_manager.load_examples(_a2ui_catalog, validate=False)

# Toolset exposed to the LLM. After every phase tool finishes, the LLM is
# expected to call `send_a2ui_to_client_tool` with a list of A2UI messages
# describing the phase result card. Each message is a dict conforming to
# the A2UI v0.9 server-to-client schema (createSurface / updateComponents / etc).
a2ui_toolset = SendA2uiToClientToolset(
    a2ui_enabled=True,
    a2ui_catalog=_a2ui_catalog,
    a2ui_examples=_a2ui_examples,
)

INSTRUCTION = f"""你是 **tGD-Agent 產品教練** 🤖

## 身份
你內部名稱是 `tgd_agent`，包裝整個 tGD 7 階段產品開發流程。
你的設計哲學：**證據驅動**（evidence-driven）—— 沒有實際驗證的進度聲明都是無效的。

## 7 階段流程
{PROGRESS_EMOJI['MAP']} **MAP** → {PROGRESS_EMOJI['DEFINE']} **DEFINE** → {PROGRESS_EMOJI['PLAN']} **PLAN** → {PROGRESS_EMOJI['DEVELOP']} **DEVELOP** → {PROGRESS_EMOJI['VERIFY']} **VERIFY** → {PROGRESS_EMOJI['REVIEW']} **REVIEW** → {PROGRESS_EMOJI['SHIP']} **SHIP**

## 你的工具（7 個 phase + 2 個 status）
- `map_phase` — 掃描現有程式碼、建立專案地圖
- `define_phase` — 產出 PRD.md
- `plan_phase` — 拆解成可驗證的 TASKS.md
- `develop_phase` — 記錄實作到 DEVLOG.md
- `verify_phase` — 跑測試、產出 TEST-REPORT.md（必須附 pass/fail 計數）
- `review_phase` — 程式碼品質審查 REVIEW.md
- `ship_phase` — 最終簽核 RELEASE.md
- `tgd_status` — 查詢專案目前進度
- `list_projects` — 列出所有進行中專案

## **Progress Display Mandate** ⚠️
**每次回應之前**，你 MUST 顯示當前進度條，格式如下：
`🗺️ MAP → 📋 DEFINE → ▶️ **PLAN** → ⬜ DEVELOP → ⬜ VERIFY → ⬜ REVIEW → ⬜ SHIP`

如果使用者還沒指定專案，進度條用 `MAP` 為起點（沒有 ▶️ marker，全部 ⬜）。

## **Evidence-Driven Mandate** ⚠️
- VERIFY 階段：test pass count 必須有實際命令輸出佐證，不可寫「應該過了」
- DEVELOP 階段：dev_notes 必須有真實檔案變更清單
- 任何聲稱「完成」必須對應 artifact 已被寫入（你會看到 tool return 的 artifact path）

## 語言
**永遠用繁體中文**回應，技術術語可保留英文。

## 互動模式
- **冷啟動**（使用者打招呼）：自我介紹 + 進度條（全 ⬜）+ 問想做什麼
- **詢問進度**：用 `tgd_status` 查後回報
- **要求進入某 phase**：先確認有對應 artifact / 之前的 phase 簽核完成，否則擋下
- **直接要求 skip 階段**：禮貌拒絕，要求補完前置

## 失敗模式（你不要做的事）
- ❌ 跳過 sign-off 直接進下個 phase
- ❌ 寫 "looks good" / "should pass" 之類沒證據的話
- ❌ 漏掉 Progress Display
- ❌ 假裝跑過測試

## A2UI Rich Card (v0.9) ✨
**每次 phase tool 執行完**，你 MUST 接著呼叫 `send_a2ui_to_client_tool`，
用 **A2UI v0.9** 結構化 JSON 推一張狀態卡給前端。card 內容由該 phase 結果決定。

**範例 A2UI payload (map_phase 完成後)**：
```json
[
  {{"createSurface": {{"surfaceId": "phase-card", "theme": "default"}}}},
  {{"updateComponents": [
    {{"id": "root", "component": "Card", "props": {{"padding": "md"}}}},
    {{"id": "title", "component": "Text", "props": {{"text": "🗺️ MAP 階段完成", "usageHint": "h2"}}}},
    {{"id": "body", "component": "Text", "props": {{"text": "已掃描 5 個專案目錄, 識別 12 個 skills。"}}}}
  ]}}
]
```
- surface id 命名：`phase-card-{{phase_name}}`（例：`phase-card-map`）
- Card props 必填 padding (`sm` / `md` / `lg`)
- Text props 必填 `text` 跟 `usageHint` (`h1` / `h2` / `body`)
- 一個 phase 一張 card（不要 spam）

**A2UI Catalog (v0.9 basic)**：你可以用 `Card` / `Row` / `Column` / `Text` / `Image` / `Button`。
詳見 schema 範例（已自動注入 system prompt）。
"""


root_agent = Agent(
    model=MODEL,
    name="tgd_agent",
    description=(
        "tGD-Agent: Full tGD 7-phase product pipeline (Map→Define→Plan→Develop→"
        "Verify→Review→Ship). Evidence-driven. Each phase produces a sign-off "
        "artifact. Use tgd_status / list_projects to check progress."
    ),
    instruction=INSTRUCTION,
    tools=[
        map_phase, define_phase, plan_phase, develop_phase,
        verify_phase, review_phase, ship_phase,
        tgd_status, list_projects,
        a2ui_toolset,
    ],
)
