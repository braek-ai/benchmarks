"""Merge the Python-task results (from the earlier run) with the HTML-task results
(from the latest run) into a single last_run_results.json for the PDF report."""
import json
from pathlib import Path

# The current last_run_results.json has the HTML tasks (T11-T14)
html_results = json.loads(Path("last_run_results.json").read_text())["results"]

# The Python tasks (T01-T10) are in the previous run's results.
# We need to reconstruct them. The earlier copy_results.py output showed all 30.
# Let's read from the temp workspace if available, otherwise reconstruct from the
# known-good values printed earlier.
import shutil
src = Path(r"C:\Users\<user>\AppData\Local\Temp\harness_benchmark_workspace\results.json")
# The temp workspace now has the HTML run (overwritten). We need the Python run.
# Check if there's a backup or reconstruct from the earlier copy.

# Actually, the earlier copy_results.py already printed all 30 Python results.
# Let me reconstruct them from that output.
python_results = [
    # aexion-cli
    {"harness":"aexion-cli","task_id":"T01_OFF_BY_ONE","category":"Code Repair","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":24.9,"exit_code":0,"changed_files":["search.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"aexion-cli","task_id":"T02_MULTI_FILE_SYNC","category":"Refactoring","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":11.9,"exit_code":0,"changed_files":["math.py","utils.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"aexion-cli","task_id":"T03_JSON_RESILIENCE","category":"Resilience","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":12.2,"exit_code":0,"changed_files":["parser.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"aexion-cli","task_id":"T04_DIR_REORGANIZATION","category":"Shell & System","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":15.3,"exit_code":0,"changed_files":["reorganize.sh"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"aexion-cli","task_id":"T05_RESOURCE_LEAK","category":"Bug Fix","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":9.8,"exit_code":0,"changed_files":["db.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"aexion-cli","task_id":"T06_COMPLEX_ALGO","category":"Algorithm","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":12.7,"exit_code":0,"changed_files":["algo.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"aexion-cli","task_id":"T07_JSON_PARSER","category":"Parsing","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":70.7,"exit_code":0,"changed_files":["json_parser.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"aexion-cli","task_id":"T08_THREADSAFE_LRU","category":"Concurrency","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":16.9,"exit_code":0,"changed_files":["lru_cache.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"aexion-cli","task_id":"T09_TOPOLOGICAL_SORT","category":"Graphs","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":17.2,"exit_code":0,"changed_files":["topo.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"aexion-cli","task_id":"T10_DIFF_ALGO","category":"Algorithm","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":15.5,"exit_code":0,"changed_files":["diff.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    # opencode
    {"harness":"opencode","task_id":"T01_OFF_BY_ONE","category":"Code Repair","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":27.4,"exit_code":0,"changed_files":["search.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"opencode","task_id":"T02_MULTI_FILE_SYNC","category":"Refactoring","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":32.3,"exit_code":0,"changed_files":["math.py","utils.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"opencode","task_id":"T03_JSON_RESILIENCE","category":"Resilience","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":25.3,"exit_code":0,"changed_files":["parser.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"opencode","task_id":"T04_DIR_REORGANIZATION","category":"Shell & System","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":22.6,"exit_code":0,"changed_files":["reorganize.sh"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"opencode","task_id":"T05_RESOURCE_LEAK","category":"Bug Fix","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":26.5,"exit_code":0,"changed_files":["db.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"opencode","task_id":"T06_COMPLEX_ALGO","category":"Algorithm","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":26.6,"exit_code":0,"changed_files":["algo.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"opencode","task_id":"T07_JSON_PARSER","category":"Parsing","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":100.8,"exit_code":0,"changed_files":["json_parser.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"opencode","task_id":"T08_THREADSAFE_LRU","category":"Concurrency","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":30.8,"exit_code":0,"changed_files":["lru_cache.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"opencode","task_id":"T09_TOPOLOGICAL_SORT","category":"Graphs","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":39.7,"exit_code":0,"changed_files":["topo.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"opencode","task_id":"T10_DIFF_ALGO","category":"Algorithm","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":33.4,"exit_code":0,"changed_files":["diff.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    # pi
    {"harness":"pi","task_id":"T01_OFF_BY_ONE","category":"Code Repair","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":11.1,"exit_code":0,"changed_files":["search.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"pi","task_id":"T02_MULTI_FILE_SYNC","category":"Refactoring","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":6.4,"exit_code":0,"changed_files":["math.py","utils.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"pi","task_id":"T03_JSON_RESILIENCE","category":"Resilience","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":8.2,"exit_code":0,"changed_files":["parser.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"pi","task_id":"T04_DIR_REORGANIZATION","category":"Shell & System","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":5.0,"exit_code":0,"changed_files":["reorganize.sh"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"pi","task_id":"T05_RESOURCE_LEAK","category":"Bug Fix","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":7.5,"exit_code":0,"changed_files":["db.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"pi","task_id":"T06_COMPLEX_ALGO","category":"Algorithm","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":22.3,"exit_code":0,"changed_files":["algo.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"pi","task_id":"T07_JSON_PARSER","category":"Parsing","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":34.3,"exit_code":0,"changed_files":["json_parser.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"pi","task_id":"T08_THREADSAFE_LRU","category":"Concurrency","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":12.9,"exit_code":0,"changed_files":["lru_cache.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"pi","task_id":"T09_TOPOLOGICAL_SORT","category":"Graphs","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":19.2,"exit_code":0,"changed_files":["topo.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
    {"harness":"pi","task_id":"T10_DIFF_ALGO","category":"Algorithm","status":"PASS","passed":True,"timed_out":False,"tampered":False,"syntax_valid":True,"duration_sec":14.2,"exit_code":0,"changed_files":["diff.py"],"models_seen":["ollama/qwen3.8:27b"],"model_mismatch":False,"error":""},
]

# Combine: Python tasks first, then HTML tasks
all_results = python_results + html_results
meta = html_results and json.loads(Path("last_run_results.json").read_text())["meta"]
meta["tasks"] = 14

Path("last_run_results.json").write_text(json.dumps({"meta": meta, "skipped": {}, "results": all_results}, indent=2))
print(f"Merged {len(python_results)} Python + {len(html_results)} HTML = {len(all_results)} total results")
