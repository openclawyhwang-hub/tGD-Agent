#!/bin/bash
# tGD-Agent backend launcher (v0.4.0)
# Forces HOME, sources Hermes OPENCODE_GO_API_KEY, uses .venv-py314 (Python 3.14.6)
# for A2UI v0.9 + a2ui-agent-sdk 0.2.4 + a2a-sdk 1.0.3 compat support.
export HOME="/Users/elon"
cd /Users/elon/tGD-Agent
exec ./.venv-py314/bin/python start_backend_wrapper.py
