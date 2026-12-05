"""Translation of pi `--mode json` lines into the 8 contract harness events.

Field names follow pi 1.8.0 (`docs/json.md`, `docs/message-types.md`); the
recorded run in `tests/fixtures/pi_run.jsonl` is the tripwire for a changed
shape. Only what the contract needs is copied: never `session.cwd` (a host
path), never user, system or tool-result messages.
"""

import json
from dataclasses import dataclass

type _Json = dict[str, object]


def _dict(value: object) -> _Json:
    return value if isinstance(value, dict) else {}


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _texts(content: object) -> list[str]:
    """The `text` of every text block of a pi content list."""
    blocks = [_dict(block) for block in _list(content)]
    texts = [b.get("text") for b in blocks if b.get("type") == "text"]
    return [text for text in texts if isinstance(text, str)]


def _kind(stop_reason: object) -> str:
    """Final reason kind of a run from its last assistant `stopReason`."""
    if stop_reason == "length":
        return "error"  # the answer was cut off: not a completed run
    return str(stop_reason) if stop_reason in ("aborted", "error") else "completed"


def _encode(event: _Json) -> bytes:
    return json.dumps(event).encode("utf-8")


@dataclass
class PiEventTranslator:
    """Stateful: one translator per pi process."""

    session_id: str | None = None
    turn: int = 0
    last_text: str = ""
    last_stop: object = None
    final_sent: bool = False

    def translate(self, line: bytes | None) -> list[bytes | None]:
        """Contract lines for one pi line; `None` passes on for a malformed line."""
        if line is None:
            return [None]
        try:
            raw: object = json.loads(line.decode("utf-8"))
        except ValueError:  # UnicodeDecodeError and JSONDecodeError
            return [None]
        if not isinstance(raw, dict):
            return [None]
        return [_encode(event) for event in self._events(raw)]

    def _events(self, raw: _Json) -> list[_Json]:
        kind = raw.get("type")
        if kind == "session":
            session_id = raw.get("id")
            self.session_id = session_id if isinstance(session_id, str) else None
            return [{"type": "session", "sessionId": self.session_id}]
        if kind == "turn_start":
            self.turn += 1
            self.final_sent = (
                False  # a retry after an `agent_end` must end with its own final
            )
            return [{"type": "status", "phase": "turn_start", "turn": self.turn}]
        if kind == "message_end":
            return self._assistant(_dict(raw.get("message")))
        if kind == "tool_execution_end":
            return [self._tool_result(raw)]
        if kind == "agent_end":
            return self._agent_end(raw)
        if kind == "agent_settled":
            return self._settled(raw)
        return []

    def _assistant(self, message: _Json) -> list[_Json]:
        if message.get("role") != "assistant":
            return []
        events: list[_Json] = []
        for block in (_dict(b) for b in _list(message.get("content"))):
            btype = block.get("type")
            if btype == "thinking":
                events.append({"type": "thinking", "text": block.get("thinking", "")})
            elif btype == "text":
                events.append({"type": "text", "text": block.get("text", "")})
            elif btype == "toolCall":
                events.append(
                    {
                        "type": "tool_call",
                        "callId": block.get("id"),
                        "tool": block.get("name"),
                        "input": _dict(block.get("arguments")),
                    }
                )
        if texts := _texts(message.get("content")):
            self.last_text = "\n".join(texts)
        self.last_stop = message.get("stopReason")
        if self.last_stop == "error":
            error = message.get("errorMessage")
            text = error if isinstance(error, str) else "The model call failed."
            events.append({"type": "error", "message": text})
        return events

    @staticmethod
    def _tool_result(raw: _Json) -> _Json:
        return {
            "type": "tool_result",
            "callId": raw.get("toolCallId"),
            "status": "failed" if raw.get("isError") is True else "completed",
            "result": "\n".join(_texts(_dict(raw.get("result")).get("content"))),
        }

    def _final(self, kind: str) -> list[_Json]:
        self.final_sent = True
        return [
            {
                "type": "final",
                "sessionId": self.session_id,
                "reason": {"kind": kind},
                "text": self.last_text,
            }
        ]

    def _agent_end(self, raw: _Json) -> list[_Json]:
        if raw.get("willRetry") is True:
            return []  # pi retries the prompt: the run is not over
        assistants = [
            m
            for m in (_dict(m) for m in _list(raw.get("messages")))
            if m.get("role") == "assistant"
        ]
        if assistants:
            self.last_stop = assistants[-1].get("stopReason")
            for message in reversed(assistants):
                if texts := _texts(message.get("content")):
                    self.last_text = "\n".join(texts)
                    break
        return self._final(_kind(self.last_stop))

    def _settled(self, raw: _Json) -> list[_Json]:
        # `agent_end` carries the whole conversation and can go past the line
        # limit: then the final comes from what the translator has seen.
        if self.final_sent or self.turn == 0:
            return []
        return self._final(
            "aborted" if raw.get("aborted") is True else _kind(self.last_stop)
        )
