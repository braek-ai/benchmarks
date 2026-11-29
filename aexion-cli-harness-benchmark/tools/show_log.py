"""Print the latest pi task log (it lives in %TEMP%, outside the harness dir)."""
from pathlib import Path

log = Path(r"C:\Users\<user>\AppData\Local\Temp\harness_benchmark_workspace\reports\logs\pi\T03_JSON_RESILIENCE.log")
text = log.read_text(encoding="utf-8", errors="replace")
print(f"--- {log} ({len(text)} chars) ---")
print(text[:4000])
print("...")
print(text[-1500:])
