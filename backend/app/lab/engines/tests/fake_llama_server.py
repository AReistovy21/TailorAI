"""Stand-in for the llama.cpp `llama-server` binary: same arguments, same wire format.

Run as a subprocess by the P1.13 tests. Env: FAKE_LLAMA_ARGV_FILE (write argv there),
FAKE_LLAMA_EXIT_EARLY=1 (exit with code 3 before serving), FAKE_LLAMA_HANG=1 (never
serves), FAKE_LLAMA_PIDS_FILE (write own pid and a sleeping child's),
FAKE_LLAMA_PROMPTS_FILE (append each /completion prompt as a JSON line),
FAKE_LLAMA_BODIES_FILE (append each /completion body as a JSON line),
FAKE_LLAMA_NO_TEMPLATE=1 (no /apply-template endpoint, like an old build),
FAKE_LLAMA_SLOTS=<n> (GET /props answers `total_slots: n`; unset: no /props).
"""

import json
import os
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def _arg(name: str) -> str:
    return sys.argv[sys.argv.index(name) + 1]


def _chunk(text: str, top: list[tuple[str, float]], stop: bool) -> bytes:
    probs = [
        {
            "token": text,
            "logprob": top[0][1],
            "top_logprobs": [{"token": t, "logprob": p} for t, p in top],
        }
    ]
    payload = {"content": text, "stop": stop, "completion_probabilities": probs}
    return b"data: " + json.dumps(payload).encode() + b"\n\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802  # stdlib name
        slots = os.environ.get("FAKE_LLAMA_SLOTS")
        if self.path == "/props" and slots:
            body = json.dumps({"total_slots": int(slots)}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        body = json.dumps({"status": "ok"}).encode()
        self.send_response(200 if self.path == "/health" else 404)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802  # stdlib name
        length = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(length))
        if self.path == "/apply-template" and not os.environ.get(
            "FAKE_LLAMA_NO_TEMPLATE"
        ):
            self._apply_template(request)
            return
        if self.path != "/completion":
            self.send_response(404)
            self.end_headers()
            return
        prompts_file = os.environ.get("FAKE_LLAMA_PROMPTS_FILE")
        if prompts_file:
            with open(prompts_file, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(request["prompt"]) + "\n")
        bodies_file = os.environ.get("FAKE_LLAMA_BODIES_FILE")
        if bodies_file:
            with open(bodies_file, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(request) + "\n")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        n_probs = request.get("n_probs", 0)
        tokens = [("Hel", [("Hel", -0.1), ("He", -2.5)]), ("lo", [("lo", -0.2)])]
        for index, (text, top) in enumerate(tokens[: request["n_predict"]]):
            last = index == min(len(tokens), request["n_predict"]) - 1
            body = _chunk(text, top[:n_probs] if n_probs else top, last)
            if not n_probs:
                body = body.replace(b"completion_probabilities", b"unused")
            self.wfile.write(body)
            self.wfile.flush()

    def _apply_template(self, request: dict[str, list[dict[str, str]]]) -> None:
        turns = "".join(f"<|{m['role']}|>{m['content']}" for m in request["messages"])
        body = json.dumps({"prompt": turns + "<|assistant|>"}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        return


def main() -> None:
    argv_file = os.environ.get("FAKE_LLAMA_ARGV_FILE")
    if argv_file:
        with open(argv_file, "w", encoding="utf-8") as handle:
            json.dump(sys.argv[1:], handle)
    pids_file = os.environ.get("FAKE_LLAMA_PIDS_FILE")
    if pids_file:
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        with open(pids_file, "w", encoding="utf-8") as handle:
            json.dump([os.getpid(), child.pid], handle)
    if os.environ.get("FAKE_LLAMA_EXIT_EARLY"):
        print("fake-llama: cannot load model", file=sys.stderr, flush=True)
        sys.exit(3)
    if os.environ.get("FAKE_LLAMA_HANG"):
        time.sleep(60)
    server = ThreadingHTTPServer((_arg("--host"), int(_arg("--port"))), Handler)
    print("fake-llama ready", file=sys.stderr, flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
