#!/usr/bin/env bash
# tGD-Agent v0.4.0 — 一鍵安裝腳本
# 需要：Python 3.14+, Node.js 18+
set -e

echo "🚀 tGD-Agent v0.4.0 安裝開始"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# ── 檢查 Python 3.14 ──────────────────────────────────
echo ""
echo "📦 檢查 Python 版本..."
PYTHON=""
for cmd in python3.14 python3.14.6 python3; do
  if command -v "$cmd" &>/dev/null; then
    ver=$("$cmd" --version 2>&1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
    major=$(echo "$ver" | cut -d. -f1)
    minor=$(echo "$ver" | cut -d. -f2)
    if [ "$major" -ge 3 ] && [ "$minor" -ge 14 ]; then
      PYTHON="$cmd"
      echo "  ✅ 找到 $PYTHON ($ver)"
      break
    fi
  fi
done

if [ -z "$PYTHON" ]; then
  echo "  ❌ 找不到 Python 3.14+"
  echo ""
  echo "  安裝方式："
  echo "    macOS:   brew install python@3.14"
  echo "    Ubuntu:  sudo add-apt-repository ppa:deadsnakes/ppa && sudo apt install python3.14 python3.14-venv"
  echo "    其他:    https://www.python.org/downloads/"
  exit 1
fi

# ── 檢查 Node.js ──────────────────────────────────────
echo ""
echo "📦 檢查 Node.js..."
if ! command -v node &>/dev/null; then
  echo "  ❌ 找不到 Node.js"
  echo "  安裝方式：https://nodejs.org/"
  exit 1
fi
echo "  ✅ Node.js $(node --version)"

# ── 建 venv ───────────────────────────────────────────
echo ""
echo "🐍 建立 Python 3.14 虛擬環境..."
if [ ! -d ".venv-py314" ]; then
  "$PYTHON" -m venv .venv-py314
  echo "  ✅ .venv-py314 已建立"
else
  echo "  ⏭️  .venv-py314 已存在，跳過"
fi

source .venv-py314/bin/activate

# ── 裝 backend 依賴 ───────────────────────────────────
echo ""
echo "📦 安裝 backend 依賴..."
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
pip install --quiet a2ui-core==0.0.4 a2ui-agent-sdk==0.2.4 a2a-sdk==1.0.3
echo "  ✅ Backend 依賴安裝完成"

# ── 裝 frontend 依賴 ──────────────────────────────────
echo ""
echo "📦 安裝 frontend 依賴..."
cd frontend
npm install --silent 2>/dev/null
cd ..
echo "  ✅ Frontend 依賴安裝完成"

# ── 設定 .env ─────────────────────────────────────────
echo ""
echo "🔑 檢查 API Key..."
if [ ! -f ".env" ]; then
  if [ -f ".env.example" ]; then
    cp .env.example .env
    echo "  📝 已建立 .env（從 .env.example 複製）"
    echo "  ⚠️  請編輯 .env 設定 OPENAI_API_KEY"
  else
    echo "OPENAI_API_KEY=***" > .env
    echo "  📝 已建立空白 .env"
    echo "  ⚠️  請編輯 .env 設定 OPENAI_API_KEY"
  fi
else
  echo "  ✅ .env 已存在"
fi

# ── 驗證 ──────────────────────────────────────────────
echo ""
echo "🔍 驗證安裝..."
python -c "
import backend.a2ui_compat
from backend.server import app
from agents.tgd_agent.agent import root_agent
print(f'  ✅ Agent: {root_agent.name}')
print(f'  ✅ Tools: {len(root_agent.tools)}')
print(f'  ✅ Routes: {len([r for r in app.routes if hasattr(r, \"path\")])}')
" 2>/dev/null

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ 安裝完成！"
echo ""
echo "🚀 啟動方式："
echo "   bash run.sh"
echo ""
echo "   或者分開跑："
echo "   bash start_backend.sh          # terminal 1"
echo "   cd frontend && npm run dev     # terminal 2"
echo ""
echo "   然後開瀏覽器：http://localhost:3000"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
