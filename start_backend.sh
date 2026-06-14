#!/bin/bash
# tGD-Agent backend launcher
# Forces HOME and sources Hermes OPENCODE_GO_API_KEY
export HOME="/Users/elon"
cd /Users/elon/tGD-Agent
exec python3.11 start_backend_wrapper.py
