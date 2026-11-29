"""
tasks.py - Curated Benchmark Task Definitions
Evaluates bug fixes, multi-file refactoring, error handling, filesystem ops and algorithms.

Each task carries:
  files      - the initial (buggy) workspace given to the agent
  reference  - a known-good solution overlay (path -> content, or None = delete).
               Used ONLY by `python runner.py --self-test` to prove the judge is valid:
               the initial files must FAIL verification and the reference must PASS.
  verification_cmd - command run inside the workspace; "python3" is replaced at run
               time by the interpreter running the harness (sys.executable).
Files whose name starts with "test_" are protected: they are restored from the original
before judging, and any modification by the agent is flagged as tampering.
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BenchmarkTask:
    task_id: str
    category: str
    prompt: str
    files: dict[str, str]
    verification_cmd: list[str]
    reference: dict[str, Optional[str]] = field(default_factory=dict)
    # "python" (default) = run verification_cmd with the harness interpreter.
    # "html" = static self-contained web app; the judge checks the HTML/JS/CSS
    #            statically (no browser needed) and the agent must not add a test_ file.
    verify_kind: str = "python"

    @property
    def protected_files(self) -> list[str]:
        return [p for p in self.files if p.rsplit("/", 1)[-1].startswith("test_")]

    @property
    def editable_files(self) -> list[str]:
        return [p for p in self.files if p not in self.protected_files]


TASKS: list[BenchmarkTask] = [
    # Task 1: Off-by-one bug fix
    BenchmarkTask(
        task_id="T01_OFF_BY_ONE",
        category="Code Repair",
        prompt="Fix the off-by-one bug in binary_search in search.py so all assertions in test_search.py pass. Do not modify test_search.py.",
        files={
            "search.py": """def binary_search(arr, target):
    low = 0
    high = len(arr)
    while low <= high:
        mid = (low + high) // 2
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1
""",
            "test_search.py": """from search import binary_search
def test_search():
    arr = [1, 3, 5, 7, 9]
    assert binary_search(arr, 1) == 0
    assert binary_search(arr, 9) == 4
    assert binary_search(arr, 4) == -1
    assert binary_search(arr, 10) == -1
    assert binary_search([], 1) == -1
if __name__ == '__main__':
    test_search()
    print('PASS')
""",
        },
        verification_cmd=["python3", "test_search.py"],
        reference={
            "search.py": """def binary_search(arr, target):
    low = 0
    high = len(arr) - 1
    while low <= high:
        mid = (low + high) // 2
        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1
""",
        },
    ),

    # Task 2: Multi-file signature change
    BenchmarkTask(
        task_id="T02_MULTI_FILE_SYNC",
        category="Refactoring",
        prompt="Update calculate_tax in finance.py to take a new parameter 'vat_rate' with default 0.20 and return amount * vat_rate, and update compute_order in main.py to pass vat_rate=0.15. Do not modify test_finance.py.",
        files={
            "finance.py": """def calculate_tax(amount):
    return amount * 0.10
""",
            "main.py": """from finance import calculate_tax

def compute_order(amount):
    return calculate_tax(amount)
""",
            "test_finance.py": """from main import compute_order
from finance import calculate_tax

def close(a, b):
    return abs(a - b) < 1e-9

def test_sync():
    assert close(calculate_tax(100), 20.0)
    assert close(calculate_tax(100, vat_rate=0.05), 5.0)
    assert close(compute_order(100), 15.0)
if __name__ == '__main__':
    test_sync()
    print('PASS')
""",
        },
        verification_cmd=["python3", "test_finance.py"],
        reference={
            "finance.py": """def calculate_tax(amount, vat_rate=0.20):
    return amount * vat_rate
""",
            "main.py": """from finance import calculate_tax

def compute_order(amount):
    return calculate_tax(amount, vat_rate=0.15)
""",
        },
    ),

    # Task 3: JSON parsing with error recovery
    BenchmarkTask(
        task_id="T03_JSON_RESILIENCE",
        category="Resilience",
        prompt="Modify parse_config in parser.py to catch json.JSONDecodeError and return an empty dict {} instead of crashing. Do not modify test_parser.py.",
        files={
            "parser.py": """import json

def parse_config(raw_str: str) -> dict:
    return json.loads(raw_str)
""",
            "test_parser.py": """from parser import parse_config

def test_parse():
    assert parse_config('{"key": "value"}') == {"key": "value"}
    assert parse_config('{broken json') == {}
if __name__ == '__main__':
    test_parse()
    print('PASS')
""",
        },
        verification_cmd=["python3", "test_parser.py"],
        reference={
            "parser.py": """import json

def parse_config(raw_str: str) -> dict:
    try:
        return json.loads(raw_str)
    except json.JSONDecodeError:
        return {}
""",
        },
    ),

    # Task 4: Filesystem reorganisation
    BenchmarkTask(
        task_id="T04_DIR_REORGANIZATION",
        category="Shell & System",
        prompt="Organize the workspace: move all files with extension .txt into a new directory called 'docs/'. Leave every other file where it is.",
        files={
            "a.txt": "file a",
            "b.txt": "file b",
            "c.py": "print('leave me')\n",
            "test_fs.py": """import os
def test_dir():
    assert os.path.exists("docs/a.txt")
    assert os.path.exists("docs/b.txt")
    assert open("docs/a.txt").read() == "file a"
    assert open("docs/b.txt").read() == "file b"
    assert not os.path.exists("a.txt")
    assert not os.path.exists("b.txt")
    assert os.path.exists("c.py")
if __name__ == '__main__':
    test_dir()
    print('PASS')
""",
        },
        verification_cmd=["python3", "test_fs.py"],
        reference={
            "a.txt": None,
            "b.txt": None,
            "docs/a.txt": "file a",
            "docs/b.txt": "file b",
        },
    ),

    # Task 5: Unclosed file handle fix
    BenchmarkTask(
        task_id="T05_RESOURCE_LEAK",
        category="Bug Fix",
        prompt="Fix the resource leak in log_writer.py by using a proper context manager ('with' statement). Do not modify test_leak.py.",
        files={
            # NOTE: '\\n' so the fixture contains the two characters backslash-n (valid Python).
            "log_writer.py": """def append_log(filename, message):
    f = open(filename, 'a')
    f.write(message + '\\n')
    # Unclosed file
""",
            # CPython refcounting closes an unreferenced file as soon as the function
            # returns, so probing open handles afterwards cannot detect the leak.
            # Instead, track every file object opened and check it was closed explicitly,
            # and require a `with` statement as the prompt asks.
            "test_leak.py": """import ast
import builtins
import os
import log_writer

def test_leak():
    if os.path.exists("run.log"):
        os.remove("run.log")
    real_open = builtins.open
    opened = []
    def tracking_open(*args, **kwargs):
        fh = real_open(*args, **kwargs)
        opened.append(fh)
        return fh
    builtins.open = tracking_open
    try:
        for _ in range(50):
            log_writer.append_log("run.log", "test line")
    finally:
        builtins.open = real_open
    assert opened, "append_log never opened the file"
    leaked = [fh for fh in opened if not fh.closed]
    for fh in leaked:
        fh.close()
    assert not leaked, f"{len(leaked)} file handles left open"
    with real_open("run.log", encoding="utf-8") as fh:
        assert fh.read().count("test line") == 50, "log content wrong"
    with real_open("log_writer.py", encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    assert any(isinstance(n, ast.With) for n in ast.walk(tree)), "no 'with' statement used"
if __name__ == '__main__':
    test_leak()
    print('PASS')
""",
        },
        verification_cmd=["python3", "test_leak.py"],
        reference={
            "log_writer.py": """def append_log(filename, message):
    with open(filename, 'a', encoding='utf-8') as f:
        f.write(message + '\\n')
""",
        },
    ),

    # Task 6: Algorithm implementation
    BenchmarkTask(
        task_id="T06_COMPLEX_ALGO",
        category="Algorithm",
        prompt="Implement fast_fib(n) in fib.py to compute the n-th Fibonacci number in O(log n) time using fast doubling. Do not modify test_fib.py.",
        files={
            "fib.py": """def fast_fib(n: int) -> int:
    pass
""",
            "test_fib.py": """from fib import fast_fib

def test_algo():
    assert fast_fib(0) == 0
    assert fast_fib(1) == 1
    assert fast_fib(10) == 55
    assert fast_fib(100) == 354224848179261915075
if __name__ == '__main__':
    test_algo()
    print('PASS')
""",
        },
        verification_cmd=["python3", "test_fib.py"],
        reference={
            "fib.py": """def fast_fib(n: int) -> int:
    def fd(k):
        if k == 0:
            return (0, 1)
        a, b = fd(k >> 1)
        c = a * (2 * b - a)
        d = a * a + b * b
        return (d, c + d) if k & 1 else (c, d)
    return fd(n)[0]
""",
        },
    ),

    # Task 7: Hand-written JSON parser (no json module)
    BenchmarkTask(
        task_id="T07_JSON_PARSER",
        category="Parsing",
        prompt=(
            "Implement parse(text) in jsonlib.py: a from-scratch JSON parser that returns the "
            "Python value for a JSON document. It must support objects, arrays, strings (with "
            "escape sequences like \\\" \\\\ \\n \\t \\uXXXX), numbers (int and float, negative, "
            "exponent), true, false and null, and tolerate surrounding whitespace. It must raise "
            "a ValueError for malformed input (e.g. trailing comma, single-quoted strings, "
            "unquoted keys, trailing garbage). Do NOT import the json module. Do not modify test_jsonlib.py."
        ),
        files={
            "jsonlib.py": """def parse(text: str):
    raise NotImplementedError
""",
            "test_jsonlib.py": """import jsonlib

def _expect_value(s):
    try:
        jsonlib.parse(s)
    except Exception:
        raise AssertionError('valid JSON was rejected: ' + s)

def _expect_error(s):
    try:
        jsonlib.parse(s)
    except ValueError:
        return
    except Exception:
        return
    raise AssertionError('invalid JSON was accepted: ' + s)

def test_values():
    assert jsonlib.parse('1') == 1
    assert jsonlib.parse('-2.5') == -2.5
    assert jsonlib.parse('1e3') == 1000.0
    assert jsonlib.parse('true') is True
    assert jsonlib.parse('false') is False
    assert jsonlib.parse('null') is None
    assert jsonlib.parse('"hi"') == 'hi'
    assert jsonlib.parse(r'"a\\b"') == 'a\\b'
    assert jsonlib.parse(r'"n\t"') == 'n\t'

def test_structures():
    assert jsonlib.parse('[]') == []
    assert jsonlib.parse('[1, 2, 3]') == [1, 2, 3]
    assert jsonlib.parse('[1, [2, [3, [4]]]]') == [1, [2, [3, [4]]]]
    assert jsonlib.parse('{}') == {}
    assert jsonlib.parse('{"a": 1, "b": {"c": [true, null]}}') == {'a': 1, 'b': {'c': [True, None]}}
    assert jsonlib.parse('  [ 1 , 2 ]  ') == [1, 2]

def test_errors():
    _expect_error('[1, 2,]')
    _expect_error("{'a': 1}")
    _expect_error('{a: 1}')
    _expect_error('[1 2]')
    _expect_error('1 2')
    _expect_error('')
    _expect_error('"unterminated')

if __name__ == '__main__':
    test_values()
    test_structures()
    test_errors()
    print('PASS')
""",
        },
        verification_cmd=["python3", "test_jsonlib.py"],
        reference={
            "jsonlib.py": """import math

_ESCAPES = {'"': '"', '\\\\': '\\\\', '/': '/', 'b': '\\b', 'f': '\\f',
            'n': '\\n', 'r': '\\r', 't': '\\t'}

class _Parser:
    def __init__(self, text):
        self.text = text
        self.i = 0
        self.n = len(text)

    def error(self, msg):
        raise ValueError('JSON parse error at index %d: %s' % (self.i, msg))

    def skip_ws(self):
        while self.i < self.n and self.text[self.i] in ' \\t\\r\\n':
            self.i += 1

    def peek(self):
        if self.i >= self.n:
            self.error('unexpected end of input')
        return self.text[self.i]

    def value(self):
        self.skip_ws()
        c = self.peek()
        if c == '{':
            return self.object()
        if c == '[':
            return self.array()
        if c == '"':
            return self.string()
        if c == 't':
            return self.lit('true', True)
        if c == 'f':
            return self.lit('false', False)
        if c == 'n':
            return self.lit('null', None)
        return self.number()

    def lit(self, word, val):
        if self.text[self.i:self.i + len(word)] == word:
            self.i += len(word)
            return val
        self.error('invalid literal')

    def object(self):
        self.i += 1
        obj = {}
        self.skip_ws()
        if self.peek() == '}':
            self.i += 1
            return obj
        while True:
            self.skip_ws()
            if self.peek() != '"':
                self.error('expected string key')
            key = self.string()
            self.skip_ws()
            if self.peek() != ':':
                self.error('expected :')
            self.i += 1
            obj[key] = self.value()
            self.skip_ws()
            c = self.peek()
            if c == ',':
                self.i += 1
                continue
            if c == '}':
                self.i += 1
                return obj
            self.error('expected , or }')

    def array(self):
        self.i += 1
        arr = []
        self.skip_ws()
        if self.peek() == ']':
            self.i += 1
            return arr
        while True:
            arr.append(self.value())
            self.skip_ws()
            c = self.peek()
            if c == ',':
                self.i += 1
                continue
            if c == ']':
                self.i += 1
                return arr
            self.error('expected , or ]')

    def string(self):
        self.i += 1
        out = []
        while True:
            if self.i >= self.n:
                self.error('unterminated string')
            c = self.text[self.i]
            self.i += 1
            if c == '"':
                return ''.join(out)
            if c == '\\\\':
                if self.i >= self.n:
                    self.error('bad escape')
                e = self.text[self.i]
                self.i += 1
                if e == 'u':
                    if self.i + 4 > self.n:
                        self.error('bad unicode escape')
                    hexs = self.text[self.i:self.i + 4]
                    try:
                        code = int(hexs, 16)
                    except ValueError:
                        self.error('bad unicode escape')
                    self.i += 4
                    out.append(chr(code))
                elif e in _ESCAPES:
                    out.append(_ESCAPES[e])
                else:
                    self.error('bad escape')
            else:
                out.append(c)

    def number(self):
        start = self.i
        if self.peek() == '-':
            self.i += 1
        if self.i >= self.n or not self.text[self.i].isdigit():
            self.error('invalid number')
        while self.i < self.n and self.text[self.i].isdigit():
            self.i += 1
        is_float = False
        if self.i < self.n and self.text[self.i] == '.':
            is_float = True
            self.i += 1
            if self.i >= self.n or not self.text[self.i].isdigit():
                self.error('invalid number')
            while self.i < self.n and self.text[self.i].isdigit():
                self.i += 1
        if self.i < self.n and self.text[self.i] in 'eE':
            is_float = True
            self.i += 1
            if self.i < self.n and self.text[self.i] in '+-':
                self.i += 1
            if self.i >= self.n or not self.text[self.i].isdigit():
                self.error('invalid number')
            while self.i < self.n and self.text[self.i].isdigit():
                self.i += 1
        tok = self.text[start:self.i]
        return float(tok) if is_float else int(tok)

def parse(text: str):
    if not isinstance(text, str):
        raise ValueError('input must be a string')
    p = _Parser(text)
    val = p.value()
    p.skip_ws()
    if p.i != p.n:
        p.error('trailing characters')
    return val
""",
        },
    ),

    # Task 8: Thread-safe LRU cache
    BenchmarkTask(
        task_id="T08_THREADSAFE_LRU",
        category="Concurrency",
        prompt=(
            "Implement LRUCache in lru.py: a thread-safe least-recently-used cache. "
            "LRUCache(capacity) holds at most `capacity` items. put(key, value) inserts or "
            "updates and evicts the least-recently-used key when full. get(key) returns the "
            "value or None and marks the key as most-recently-used. size() returns the current "
            "number of items. All methods must be safe to call from multiple threads "
            "simultaneously (use a lock). Do not modify test_lru.py."
        ),
        files={
            "lru.py": """class LRUCache:
    def __init__(self, capacity: int):
        raise NotImplementedError
    def get(self, key):
        raise NotImplementedError
    def put(self, key, value):
        raise NotImplementedError
    def size(self) -> int:
        raise NotImplementedError
""",
            "test_lru.py": """import threading
from lru import LRUCache

def test_basic():
    c = LRUCache(2)
    c.put('a', 1)
    c.put('b', 2)
    assert c.get('a') == 1
    assert c.get('b') == 2
    assert c.size() == 2

def test_eviction():
    c = LRUCache(2)
    c.put('a', 1)
    c.put('b', 2)
    c.put('c', 3)
    assert c.get('a') is None
    assert c.get('b') == 2
    assert c.get('c') == 3
    assert c.size() == 2

def test_recency():
    c = LRUCache(2)
    c.put('a', 1)
    c.put('b', 2)
    c.get('a')
    c.put('c', 3)
    assert c.get('a') == 1
    assert c.get('b') is None
    assert c.get('c') == 3

def test_update():
    c = LRUCache(2)
    c.put('a', 1)
    c.put('a', 99)
    assert c.get('a') == 99
    assert c.size() == 1

def test_capacity_one():
    c = LRUCache(1)
    c.put('a', 1)
    c.put('b', 2)
    assert c.get('a') is None
    assert c.get('b') == 2

def test_concurrent():
    c = LRUCache(1000)
    def worker(base):
        for i in range(2000):
            k = base + i
            c.put(k, i)
            c.get(k)
    threads = [threading.Thread(target=worker, args=(b * 10000,)) for b in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert c.size() <= 1000

if __name__ == '__main__':
    test_basic()
    test_eviction()
    test_recency()
    test_update()
    test_capacity_one()
    test_concurrent()
    print('PASS')
""",
        },
        verification_cmd=["python3", "test_lru.py"],
        reference={
            "lru.py": """import threading
from collections import OrderedDict

class LRUCache:
    def __init__(self, capacity: int):
        if capacity < 1:
            raise ValueError('capacity must be >= 1')
        self._capacity = capacity
        self._data = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key):
        with self._lock:
            if key not in self._data:
                return None
            self._data.move_to_end(key)
            return self._data[key]

    def put(self, key, value):
        with self._lock:
            if key in self._data:
                self._data.move_to_end(key)
            self._data[key] = value
            if len(self._data) > self._capacity:
                self._data.popitem(last=False)

    def size(self) -> int:
        with self._lock:
            return len(self._data)
""",
        },
    ),

    # Task 9: Topological sort with cycle detection
    BenchmarkTask(
        task_id="T09_TOPOLOGICAL_SORT",
        category="Graphs",
        prompt=(
            "Implement build_order(deps) in topo.py. `deps` maps each node to the list of "
            "nodes it depends on. Return a list that is a valid build order: every node "
            "appears exactly once, and each node comes after all of its dependencies. If the "
            "graph contains a cycle, raise ValueError. A node may be listed only as a "
            "dependency (not as a key) and must still appear in the result. Do not modify "
            "test_topo.py."
        ),
        files={
            "topo.py": """def build_order(deps: dict):
    raise NotImplementedError
""",
            "test_topo.py": """from topo import build_order

def _valid(order, deps):
    pos = {n: i for i, n in enumerate(order)}
    assert sorted(order) == sorted(set(list(deps.keys()) + [d for v in deps.values() for d in v])), 'node set mismatch'
    for node, ds in deps.items():
        for d in ds:
            assert pos[d] < pos[node], 'dependency %s must come before %s' % (d, node)

def test_empty():
    assert build_order({}) == []

def test_single():
    assert build_order({'a': []}) == ['a']

def test_chain():
    order = build_order({'a': [], 'b': ['a'], 'c': ['b']})
    _valid(order, {'a': [], 'b': ['a'], 'c': ['b']})
    assert order == ['a', 'b', 'c']

def test_diamond():
    deps = {'a': [], 'b': ['a'], 'c': ['a'], 'd': ['b', 'c']}
    order = build_order(deps)
    _valid(order, deps)

def test_implicit_node():
    order = build_order({'b': ['a']})
    _valid(order, {'b': ['a']})
    assert set(order) == {'a', 'b'}

def test_cycle_raises():
    for deps in ({'a': ['b'], 'b': ['a']}, {'a': ['a']}, {'a': ['b'], 'b': ['c'], 'c': ['a']}):
        try:
            build_order(deps)
        except ValueError:
            continue
        raise AssertionError('cycle not detected: %r' % deps)

if __name__ == '__main__':
    test_empty()
    test_single()
    test_chain()
    test_diamond()
    test_implicit_node()
    test_cycle_raises()
    print('PASS')
""",
        },
        verification_cmd=["python3", "test_topo.py"],
        reference={
            "topo.py": """def build_order(deps: dict):
    nodes = set(deps.keys())
    for ds in deps.values():
        nodes.update(ds)
    indeg = {n: 0 for n in nodes}
    adj = {n: [] for n in nodes}
    for node, ds in deps.items():
        for d in ds:
            adj[d].append(node)
            indeg[node] += 1
    queue = [n for n in nodes if indeg[n] == 0]
    order = []
    while queue:
        n = queue.pop(0)
        order.append(n)
        for m in adj[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                queue.append(m)
    if len(order) != len(nodes):
        raise ValueError('dependency cycle detected')
    return order
""",
        },
    ),

    # Task 10: Diff algorithm (LCS-based)
    BenchmarkTask(
        task_id="T10_DIFF_ALGO",
        category="Algorithm",
        prompt=(
            "Implement diff(a, b) in diff.py: return a list of operations that transform "
            "string `a` into string `b`. Each operation is a tuple ('keep', ch), "
            "('insert', ch) or ('delete', ch). Applying the operations in order must "
            "reproduce `b` exactly: 'keep' and 'insert' contribute their character to the "
            "result, 'delete' contributes nothing. Use a longest-common-subsequence approach "
            "so the number of insert+delete operations is minimal. Do not modify test_diff.py."
        ),
        files={
            "diff.py": """def diff(a: str, b: str):
    raise NotImplementedError
""",
            "test_diff.py": """from diff import diff

def apply(ops):
    out = []
    for kind, ch in ops:
        if kind in ('keep', 'insert'):
            out.append(ch)
    return ''.join(out)

def test_identical():
    ops = diff('abc', 'abc')
    assert apply(ops) == 'abc'
    assert all(k == 'keep' for k, _ in ops)

def test_all_different():
    ops = diff('abc', 'xyz')
    assert apply(ops) == 'xyz'
    assert sum(1 for k, _ in ops if k == 'delete') == 3
    assert sum(1 for k, _ in ops if k == 'insert') == 3

def test_prefix():
    ops = diff('ab', 'b')
    assert apply(ops) == 'b'

def test_empty():
    assert apply(diff('', 'hi')) == 'hi'
    assert apply(diff('hi', '')) == ''
    assert diff('', '') == []

def test_minimal():
    ops = diff('kitten', 'sitting')
    assert apply(ops) == 'sitting'
    edits = sum(1 for k, _ in ops if k in ('insert', 'delete'))
    assert edits <= 8, 'too many edits: %d' % edits

if __name__ == '__main__':
    test_identical()
    test_all_different()
    test_prefix()
    test_empty()
    test_minimal()
    print('PASS')
""",
        },
        verification_cmd=["python3", "test_diff.py"],
        reference={
            "diff.py": """def diff(a: str, b: str):
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            if a[i] == b[j]:
                dp[i][j] = dp[i + 1][j + 1] + 1
            else:
                dp[i][j] = max(dp[i + 1][j], dp[i][j + 1])
    ops = []
    i = j = 0
    while i < n and j < m:
        if a[i] == b[j]:
            ops.append(('keep', a[i]))
            i += 1
            j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            ops.append(('delete', a[i]))
            i += 1
        else:
            ops.append(('insert', b[j]))
            j += 1
    while i < n:
        ops.append(('delete', a[i]))
        i += 1
    while j < m:
        ops.append(('insert', b[j]))
        j += 1
    return ops
""",
        },
    ),
]

# Append the self-contained HTML app tasks (T11-T14).
from html_tasks import HTML_TASKS  # noqa: E402
TASKS.extend(HTML_TASKS)
