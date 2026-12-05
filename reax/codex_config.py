"""Register the local REAX stdio server with the Codex CLI."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from .datasets import PACKAGE_PARENT

LAUNCH = "import runpy, sys; sys.path.insert(0, sys.argv.pop(1)); runpy.run_module('reax', run_name='__main__')"


def connect():
    codex = shutil.which("codex")
    if not codex:
        raise ValueError("Install the Codex CLI and run this command again")
    database = str(Path(os.environ.get("REAX_DB", ".reax/lab.sqlite3")).expanduser().resolve())
    args = ["-I", "-B", "-c", LAUNCH, str(PACKAGE_PARENT), "mcp"]
    listing = subprocess.run([codex, "mcp", "list", "--json"], check=True, capture_output=True, text=True)
    if any(item.get("name") == "reax-lab" for item in json.loads(listing.stdout)):
        saved = subprocess.run([codex, "mcp", "get", "reax-lab", "--json"], check=True,
                               capture_output=True, text=True)
        transport = json.loads(saved.stdout)["transport"]
        if transport.get("command") != sys.executable or transport.get("args") != args or (
            (transport.get("env") or {}).get("REAX_DB") != database
        ):
            raise ValueError("Another reax-lab server is already registered. Review it with codex mcp get reax-lab")
    else:
        subprocess.run([codex, "mcp", "add", "reax-lab", "--env", f"REAX_DB={database}",
                        "--", sys.executable, *args], check=True, stdout=sys.stderr)
    return {"server": "reax-lab", "database": database, "usage": "Start a new Codex session to load the server."}
