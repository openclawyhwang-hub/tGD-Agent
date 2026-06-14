"""
Wrapper to start tGD-Agent backend with correct HOME and OPENCODE_GO_API_KEY.

Hermes profile isolation breaks Path.home() in spawned processes, so we force
HOME=/Users/elon and source the key directly from Hermes' .env file.
"""
import os
import sys
from pathlib import Path

# Force HOME to real user home (Hermes profile isolation breaks Path.home())
os.environ["HOME"] = "/Users/elon"

# Load OPENCODE_GO_API_KEY from Hermes .env
env_file = Path("/Users/elon/.hermes/profiles/long/.env")
if env_file.exists() and "OPENAI_API_KEY" not in os.environ:
    PREFIX = "OPENCODE_GO_API_KEY"
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if line.startswith(PREFIX + "="):
            ak = line.split("=", 1)[1].strip().strip('"').strip("'")
            if ak:
                os.environ["OPENAI_API_KEY"] = ak
                os.environ["OPENAI_API_BASE"] = "https://opencode.ai/zen/go/v1"
                print(f"[tGD-Agent] Loaded OPENAI_API_KEY (len={len(ak)})")
                break

# Now import and run the server
sys.path.insert(0, "/Users/elon/tGD-Agent")
os.chdir("/Users/elon/tGD-Agent")

import uvicorn
from backend.server import app

if __name__ == "__main__":
    port = int(os.environ.get("TGD_BACKEND_PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
