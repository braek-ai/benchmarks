"""run_ollama.py - run the benchmark against a local Ollama model (no env-var setup needed).

Usage:
  python run_ollama.py                         # aexion-cli, all tasks
  python run_ollama.py --tasks T03_JSON_RESILIENCE
  python run_ollama.py --only aexion-cli,aider

Defaults can still be overridden from the shell (BENCH_MODEL, BENCH_API_BASE, ...).
"""
import os
import sys

os.environ.setdefault("BENCH_API_BASE", "http://localhost:11434/v1")
os.environ.setdefault("BENCH_MODEL", "qwen3.8:27b")
os.environ.setdefault("BENCH_API_KEY", "ollama")          # Ollama ignores it, clients want one
os.environ.setdefault("BENCH_TASK_TIMEOUT", "300")        # local 27B is much slower than cloud

import runner  # noqa: E402  (must import after env is set: config reads env at import time)

if __name__ == "__main__":
    if "--only" not in sys.argv:
        sys.argv += ["--only", "aexion-cli"]
    sys.exit(runner.main())
