"""Probe pi's installation: find its config files and show its CLI help.

Run:  python probe_pi.py
Paste the output back to the assistant.
"""
import os
import subprocess
import sys
from pathlib import Path

home = Path.home()

print("=" * 70)
print("1. Candidate pi config locations")
print("=" * 70)
candidates = [
    home / ".pi",
    home / ".config" / "pi",
    home / "AppData" / "Roaming" / "pi",
    home / "AppData" / "Local" / "pi",
    home / ".pi-coding-agent",
]
for c in candidates:
    if c.exists():
        print(f"\nFOUND: {c}")
        for p in sorted(c.rglob("*")):
            if p.is_file():
                print(f"  {p}  ({p.stat().st_size} bytes)")
                if p.suffix in (".json", ".yaml", ".yml", ".toml", ".env", ".conf", ".ini") and p.stat().st_size < 20000:
                    print("  --- content ---")
                    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                        print(f"  | {line}")
                    print("  --- end ---")
    else:
        print(f"missing: {c}")

print()
print("=" * 70)
print("2. pi --help")
print("=" * 70)
try:
    out = subprocess.run(["pi", "--help"], capture_output=True, text=True, timeout=30)
    print(out.stdout)
    if out.stderr:
        print("STDERR:", out.stderr)
except FileNotFoundError:
    print("pi not found on PATH")
except Exception as e:
    print(f"error running pi --help: {e}")

print()
print("=" * 70)
print("3. pi --version")
print("=" * 70)
try:
    out = subprocess.run(["pi", "--version"], capture_output=True, text=True, timeout=30)
    print(out.stdout or out.stderr)
except Exception as e:
    print(f"error: {e}")
