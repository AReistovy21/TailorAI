"""Stand-in for `vllm serve`: same arguments, `/health`, `/v1/completions` SSE.

Env: FAKE_VLLM_ARGV_FILE (write argv there), FAKE_VLLM_EXIT_EARLY=1 (exit code 3),
FAKE_VLLM_HANG=1 (never serves),
FAKE_VLLM_PIDS_FILE (write own pid and a sleeping child's).
"""

import json
import os
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKENS = [("Hel", {"Hel": -0.1, "He": -2.5}), ("lo", {"lo": -0.2})]


def _arg(name: str) -> str:
    return sys.argv[sys.argv.index(name) + 1]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802  # stdlib name
        self.send_response(200 if self.path == "/health" else 404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self) -> None:  # noqa: N802  # stdlib name
        length = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(length))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        top_n = request.get("logprobs", 0)
        for text, top in TOKENS[: request["max_tokens"]]:
            choice: dict[str, object] = {"text": text, "index": 0}
            if top_n:
                choice["logprobs"] = {"top_logprobs": [dict(list(top.items())[:top_n])]}
            body = json.dumps({"choices": [choice]}).encode()
            self.wfile.write(b"data: " + body + b"\n\n")
            self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *args: object) -> None:
        return


def main() -> None:
    argv_file = os.environ.get("FAKE_VLLM_ARGV_FILE")
    if argv_file:
        with open(argv_file, "w", encoding="utf-8") as handle:
            json.dump(sys.argv[1:], handle)
    pids_file = os.environ.get("FAKE_VLLM_PIDS_FILE")
    if pids_file:
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        with open(pids_file, "w", encoding="utf-8") as handle:
            json.dump([os.getpid(), child.pid], handle)
    if os.environ.get("FAKE_VLLM_EXIT_EARLY"):
        print("fake-vllm: cannot load model", file=sys.stderr, flush=True)
        sys.exit(3)
    if os.environ.get("FAKE_VLLM_HANG"):
        time.sleep(60)
    server = ThreadingHTTPServer((_arg("--host"), int(_arg("--port"))), Handler)
    print("fake-vllm ready", file=sys.stderr, flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
