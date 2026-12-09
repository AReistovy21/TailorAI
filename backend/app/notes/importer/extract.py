"""Extract plain/Markdown text from uploaded note files."""

import io
from collections.abc import Awaitable, Callable
from pathlib import PurePosixPath

from pypdf import PdfReader

from app.core.errors import UnprocessableError

type OcrFn = Callable[[bytes, str], Awaitable[str]]

MAX_PDF_PAGES = 300
_TEXT_EXTENSIONS = frozenset({".txt", ".md"})
_IMAGE_MIMES: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def _extension(filename: str) -> str:
    return PurePosixPath(filename.replace("\\", "/")).suffix.lower()


def extract_pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [
            (page.extract_text() or "").strip() for page in reader.pages[:MAX_PDF_PAGES]
        ]
    except Exception as error:  # pypdf raises many types on hostile input
        raise UnprocessableError("file_not_pdf", "File is not a valid PDF") from error
    return "\n\n".join(page for page in pages if page)


async def extract_text(filename: str, data: bytes, ocr: OcrFn | None) -> str:
    """Extract text from a file's bytes, delegating images and empty PDFs to OCR."""
    ext = _extension(filename)
    if ext in _TEXT_EXTENSIONS:
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise UnprocessableError(
                "file_not_text", "File is not valid UTF-8 text"
            ) from error

    if ext == ".pdf":
        text = extract_pdf_text(data)
        if text:
            return text
        if ocr is None:
            raise UnprocessableError("ocr_unavailable", "OCR is not configured")
        return await ocr(data, "application/pdf")

    if ext in _IMAGE_MIMES:
        if ocr is None:
            raise UnprocessableError("ocr_unavailable", "OCR is not configured")
        return await ocr(data, _IMAGE_MIMES[ext])

    raise UnprocessableError("unsupported_file_type", "Unsupported file type")
