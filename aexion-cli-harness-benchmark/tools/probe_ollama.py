"""probe_ollama.py - check the Ollama server and list installed models (safe to delete)."""
import json
import sys
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:11434"

for path in ("/api/tags", "/v1/models"):
    try:
        with urllib.request.urlopen(BASE + path, timeout=10) as r:
            data = json.load(r)
        print(f"== {path} OK")
        if path == "/api/tags":
            for m in data.get("models", []):
                print("  ", m.get("name"), "|", m.get("details", {}).get("parameter_size"),
                      "|", m.get("details", {}).get("quantization_level"))
        else:
            for m in data.get("data", []):
                print("  ", m.get("id"))
    except Exception as e:
        print(f"== {path} FAILED: {e!r}")
