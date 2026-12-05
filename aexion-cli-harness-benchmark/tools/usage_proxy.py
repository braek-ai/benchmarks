"""
usage_proxy.py - a logging pass-through between the harnesses and the model server.

Every harness talks to the proxy instead of Ollama, so tokens in and out are measured the same
way for all of them, from the server's own counts:

  OpenAI-style routes (/v1/...):  `usage.prompt_tokens` / `usage.completion_tokens`.
      For streamed chat requests that don't ask for usage, the proxy adds
      `stream_options: {"include_usage": true}` so the server sends it in the last chunk.
  Ollama-native routes (/api/chat, /api/generate):  `prompt_eval_count` / `eval_count`.

One JSON line per request goes to the log, tagged with the label in --label-file (the driver
writes "<harness>/<task>" there before each run). Nothing in the request or reply is changed
apart from the include_usage flag.

    python3 usage_proxy.py --listen 127.0.0.1:11435 --upstream http://127.0.0.1:11500 \
        --log usage.jsonl --label-file label.txt
"""
from __future__ import annotations

import argparse
import http.client
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade",
       "proxy-authorization", "proxy-authenticate", "content-length", "host"}
PARAMS = ("temperature", "top_p", "top_k", "max_tokens", "max_completion_tokens",
          "reasoning_effort", "think", "stream")
OPTION_PARAMS = ("num_ctx", "num_predict", "temperature", "top_p", "top_k")


class State:
    upstream: tuple[str, int] = ("127.0.0.1", 11434)
    https = False
    prefix = ""          # upstream path prefix, e.g. "/api" for https://openrouter.ai/api
    auth: str | None = None  # Authorization header for the upstream, from $BENCH_UPSTREAM_AUTH
    force_model: str | None = None  # --force-model: send every request to this model
    dump_dir: Path | None = None  # --dump-dir: save every request body (for debugging cache reuse)
    log_path: Path = Path("usage.jsonl")
    label_file: Path | None = None
    lock = threading.Lock()
    seq = 0


def _label() -> str:
    try:
        return State.label_file.read_text(encoding="utf-8").strip() if State.label_file else ""
    except OSError:
        return ""


def _summarize_request(path: str, body: bytes) -> tuple[dict, bytes]:
    """Return (fields to log, possibly-modified body)."""
    info: dict = {}
    try:
        req = json.loads(body) if body else None
    except (json.JSONDecodeError, UnicodeDecodeError):
        req = None
    if not isinstance(req, dict):
        return info, body
    info["model"] = req.get("model")
    if State.force_model and req.get("model") != State.force_model:
        info["model_requested"] = req.get("model")
        req["model"] = info["model"] = State.force_model
        body = json.dumps(req).encode("utf-8")
    msgs = req.get("messages")
    if isinstance(msgs, list):
        info["n_messages"] = len(msgs)
        info["request_chars"] = len(json.dumps(msgs, ensure_ascii=False))
        info["roles"] = "".join((m.get("role") or "?")[0] for m in msgs if isinstance(m, dict))[-400:]
    elif isinstance(req.get("prompt"), str):
        info["request_chars"] = len(req["prompt"])
    if isinstance(req.get("tools"), list):
        info["n_tools"] = len(req["tools"])
        info["tool_names"] = sorted(
            str((t.get("function") or t).get("name")) for t in req["tools"] if isinstance(t, dict))
    info["params"] = {k: req[k] for k in PARAMS if k in req}
    opts = req.get("options")
    if isinstance(opts, dict):
        info["params"].update({f"options.{k}": opts[k] for k in OPTION_PARAMS if k in opts})
    if path.startswith("/v1/") and req.get("stream") and not (
            isinstance(req.get("stream_options"), dict) and req["stream_options"].get("include_usage")):
        req["stream_options"] = {**(req.get("stream_options") or {}), "include_usage": True}
        info["usage_injected"] = True
        body = json.dumps(req).encode("utf-8")
    return info, body


class UsageScanner:
    """Pulls token counts and the finish reason out of a (possibly streamed) reply."""

    def __init__(self, native: bool):
        self.native = native
        self.buf = b""
        self.prompt_tokens = None
        self.completion_tokens = None
        self.finish_reason = None
        self.tool_calls = 0
        self.cached_tokens = None

    def feed(self, data: bytes) -> None:
        self.buf += data
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            self._line(line)

    def close(self) -> None:
        if self.buf.strip():
            self._line(self.buf)
        self.buf = b""

    def _line(self, line: bytes) -> None:
        line = line.strip()
        if line.startswith(b"data:"):
            line = line[5:].strip()
        if not line or line == b"[DONE]" or not line.startswith(b"{"):
            return
        try:
            obj = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return
        if not isinstance(obj, dict):
            return
        if self.native:
            if obj.get("prompt_eval_count") is not None:
                self.prompt_tokens = obj["prompt_eval_count"]
            if obj.get("eval_count") is not None:
                self.completion_tokens = obj["eval_count"]
            if obj.get("done_reason"):
                self.finish_reason = obj["done_reason"]
            msg = obj.get("message") or {}
            self.tool_calls += len(msg.get("tool_calls") or [])
            return
        usage = obj.get("usage")
        if isinstance(usage, dict):
            self.prompt_tokens = usage.get("prompt_tokens", self.prompt_tokens)
            self.completion_tokens = usage.get("completion_tokens", self.completion_tokens)
            details = usage.get("prompt_tokens_details") or {}
            if details.get("cached_tokens") is not None:
                self.cached_tokens = details["cached_tokens"]
        for ch in obj.get("choices") or []:
            if ch.get("finish_reason"):
                self.finish_reason = ch["finish_reason"]
            delta = ch.get("delta") or ch.get("message") or {}
            for tc in delta.get("tool_calls") or []:
                # streamed tool calls arrive in pieces; count each new index once
                if tc.get("id") or (tc.get("function") or {}).get("name"):
                    self.tool_calls += 1


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):  # quiet
        pass

    def _proxy(self):
        t0 = time.time()
        label = _label()
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        path = self.path
        info, body = _summarize_request(urlsplit(path).path, body) if self.command == "POST" else ({}, body)
        if State.dump_dir and self.command == "POST" and body:
            with State.lock:
                n = len(list(State.dump_dir.glob("*.json"))) + 1
            (State.dump_dir / f"{n:04d}.json").write_bytes(body)
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
        headers["Content-Length"] = str(len(body))
        if State.auth:
            headers = {k: v for k, v in headers.items() if k.lower() != "authorization"}
            headers["Authorization"] = State.auth
        conn = (http.client.HTTPSConnection if State.https else http.client.HTTPConnection)(*State.upstream, timeout=3600)
        status, nbytes = 0, 0
        native = path.startswith("/api/")
        scan = UsageScanner(native)
        err = None
        try:
            conn.request(self.command, State.prefix + path, body=body, headers=headers)
            resp = conn.getresponse()
            status = resp.status
            self.send_response(resp.status, resp.reason)
            for k, v in resp.getheaders():
                if k.lower() not in HOP:
                    self.send_header(k, v)
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header("Connection", "close")
            self.end_headers()
            while True:
                chunk = resp.read1(65536) if hasattr(resp, "read1") else resp.read(65536)
                if not chunk:
                    break
                nbytes += len(chunk)
                scan.feed(chunk)
                self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError) as e:
            err = f"client gone: {e}"
        except Exception as e:  # noqa: BLE001
            err = f"{type(e).__name__}: {e}"
            if not status:
                try:
                    self.send_error(502, err)
                except OSError:
                    pass
        finally:
            conn.close()
            self.close_connection = True
        scan.close()
        if self.command == "POST" and any(p in path for p in ("/chat", "/completions", "/generate", "/responses")):
            with State.lock:
                State.seq += 1
                rec = {"seq": State.seq, "label": label, "t_start": round(t0, 3),
                       "duration_s": round(time.time() - t0, 3), "method": self.command,
                       "path": path, "status": status, "response_bytes": nbytes,
                       "prompt_tokens": scan.prompt_tokens, "completion_tokens": scan.completion_tokens,
                       "cached_tokens": scan.cached_tokens,
                       "finish_reason": scan.finish_reason, "tool_calls": scan.tool_calls, **info}
                if err:
                    rec["error"] = err
                with State.log_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    do_POST = _proxy
    do_GET = _proxy
    do_DELETE = _proxy
    do_HEAD = _proxy


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--listen", default="127.0.0.1:11435")
    ap.add_argument("--upstream", default="http://127.0.0.1:11434")
    ap.add_argument("--log", default="usage.jsonl")
    ap.add_argument("--label-file", default=None)
    ap.add_argument("--force-model", default=None)
    ap.add_argument("--dump-dir", default=None)
    a = ap.parse_args()
    up = urlsplit(a.upstream)
    State.https = up.scheme == "https"
    State.upstream = (up.hostname or "127.0.0.1", up.port or (443 if State.https else 80))
    State.prefix = up.path.rstrip("/")
    import os
    State.auth = os.environ.get("BENCH_UPSTREAM_AUTH") or None
    State.log_path = Path(a.log)
    State.log_path.parent.mkdir(parents=True, exist_ok=True)
    State.label_file = Path(a.label_file) if a.label_file else None
    State.force_model = a.force_model
    if a.dump_dir:
        State.dump_dir = Path(a.dump_dir)
        State.dump_dir.mkdir(parents=True, exist_ok=True)
    host, port = a.listen.rsplit(":", 1)
    srv = ThreadingHTTPServer((host, int(port)), Handler)
    print(f"usage proxy {a.listen} -> {a.upstream}, log {a.log}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
