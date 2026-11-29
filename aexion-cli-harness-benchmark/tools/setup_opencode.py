"""
setup_opencode.py - Configure opencode (V1) for the benchmark:
  1. Add qwen3.8:27b to the Ollama model list (with _launch)
  2. Set V1 permission rules so opencode can edit/write/shell without prompting
Run once:  python setup_opencode.py
"""
import json
from pathlib import Path

CONFIG = Path.home() / ".config" / "opencode" / "opencode.json"
MODEL = "qwen3.8:27b"

cfg = json.loads(CONFIG.read_text(encoding="utf-8"))

# --- 1. Model ---
ollama = cfg.setdefault("provider", {}).setdefault("ollama", {})
models = ollama.setdefault("models", {})
if MODEL not in models:
    models[MODEL] = {"name": MODEL}
for old in list(models):
    if old != MODEL:
        models[old].pop("_launch", None)
models[MODEL]["_launch"] = True

# --- 2. Permissions (V1 format: singular "permission" object) ---
# Remove any V2 "permissions" array that would break V1.
cfg.pop("permissions", None)
cfg["permission"] = {
    "edit": "allow",
    "bash": "allow",
    "webfetch": "allow",
    "websearch": "allow",
}

CONFIG.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
print(f"Updated opencode config: {CONFIG}")
print("\n" + CONFIG.read_text(encoding="utf-8"))
