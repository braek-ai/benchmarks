import shutil, json
from pathlib import Path

src = Path(r"C:\Users\<user>\AppData\Local\Temp\harness_benchmark_workspace\results.json")
dst = Path(__file__).parent / "last_run_results.json"
if src.exists():
    shutil.copy2(src, dst)
    data = json.loads(dst.read_text())
    print(f"Copied {len(data['results'])} results")
    for r in data["results"]:
        print(f"  {r['harness']:<12} {r['task_id']:<24} {r['status']:<20} {r['duration_sec']:.1f}s")
else:
    print("results.json not found")
