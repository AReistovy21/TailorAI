"""OCR through the user's own AI model (Anthropic or Gemini)."""

import base64
from typing import Any

from app.core.errors import UnprocessableError
from app.notes.importer.extract import OcrFn

PROMPT = (
    "Transcribe all the text of this document faithfully as Markdown. "
    "Reply with the transcription only, no commentary."
)
MAX_TOKENS = 8192


class AnthropicOcr:
    def __init__(self, model: str, api_key: str) -> None:
        self._model, self._key = model, api_key

    async def __call__(self, data: bytes, mime: str) -> str:
        from anthropic import AsyncAnthropic

        kind = "document" if mime == "application/pdf" else "image"
        source = {
            "type": "base64",
            "media_type": mime,
            "data": base64.b64encode(data).decode(),
        }
        content: Any = [
            {"type": kind, "source": source},
            {"type": "text", "text": PROMPT},
        ]
        reply = await AsyncAnthropic(api_key=self._key).messages.create(
            model=self._model,
            max_tokens=MAX_TOKENS,
            messages=[{"role": "user", "content": content}],
        )
        return "".join(b.text for b in reply.content if b.type == "text")


class GeminiOcr:
    def __init__(self, model: str, api_key: str) -> None:
        self._model, self._key = model, api_key

    async def __call__(self, data: bytes, mime: str) -> str:
        from google import genai
        from google.genai import types

        reply = await genai.Client(api_key=self._key).aio.models.generate_content(
            model=self._model,
            contents=[types.Part.from_bytes(data=data, mime_type=mime), PROMPT],
        )
        return reply.text or ""


def build_ocr(provider: str, model: str, api_key: str) -> OcrFn:
    if provider == "anthropic":
        return AnthropicOcr(model, api_key)
    if provider == "gemini":
        return GeminiOcr(model, api_key)
    raise ValueError("unknown provider")


def guarded(inner: OcrFn) -> OcrFn:
    """Any model failure becomes `ocr_failed`; the SDK text may contain the key."""

    async def ocr(data: bytes, mime: str) -> str:
        try:
            return await inner(data, mime)
        except Exception:
            raise UnprocessableError(
                "ocr_failed", "The AI model could not read the file"
            ) from None

    return ocr
