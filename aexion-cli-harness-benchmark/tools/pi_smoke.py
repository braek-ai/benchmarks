"""Smoke-test pi in non-interactive mode against Ollama.

Tries a few flag combinations and reports which one works.
"""
import os
import subprocess
import time

PI = r"C:\Users\<user>\AppData\Roaming\npm\pi.cmd"
ENV = dict(os.environ)
ENV["PI_OFFLINE"] = "1"  # skip startup network ops (update checks)

COMBOS = [
    # (label, args)
    ("A: provider+model+print",
     ["--provider", "ollama", "--model", "qwen3.8:27b", "--print",
      "Reply with exactly: PING"]),
    ("B: model only + print",
     ["--model", "ollama/qwen3.8:27b", "--print",
      "Reply with exactly: PING"]),
    ("C: provider+model+print (settings default model)",
     ["--provider", "ollama", "--print",
      "Reply with exactly: PING"]),
]

for label, args in COMBOS:
    print("=" * 70)
    print(label)
    print("args:", args)
    print("=" * 70)
    t0 = time.time()
    try:
        r = subprocess.run([PI] + args, capture_output=True, text=True,
                           timeout=180, shell=True, env=ENV,
                           cwd=r"C:\Users\<user>\aexion-cli-harness")
        dt = time.time() - t0
        print(f"exit: {r.returncode}  ({dt:.1f}s)")
        print("--- stdout (last 2000 chars) ---")
        print(r.stdout[-2000:])
        print("--- stderr (last 2000 chars) ---")
        print(r.stderr[-2000:])
    except subprocess.TimeoutExpired:
        print("TIMEOUT after 180s")
    except Exception as e:
        print("FAILED:", e)
    print()
