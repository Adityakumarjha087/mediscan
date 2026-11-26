"""Turn an uploaded file into text (+ page images): PyMuPDF text layer, else Tesseract OCR."""

from __future__ import annotations

import io
import shutil
from dataclasses import dataclass, field

import pymupdf
from django.conf import settings
from PIL import Image, ImageOps

from apps.ai.types import ExtractionError, ImageInput
from apps.core.logging import get_logger

logger = get_logger("mediscan.ingest")

PDF = "application/pdf"
PNG = "image/png"
JPEG = "image/jpeg"
ALLOWED_TYPES = (PDF, PNG, JPEG)
MIN_TEXT_CHARS = 40
MAX_PAGES = 10
OCR_TIMEOUT_SECONDS = 60


@dataclass
class IngestedDocument:
    text: str
    images: list[ImageInput] = field(default_factory=list)
    method: str = "pdf-text"
    pages: int = 1


def sniff_content_type(data: bytes) -> str | None:
    if data.startswith(b"%PDF-"):
        return PDF
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if data[:3] == b"\xff\xd8\xff":
        return JPEG
    return None


def ocr_available() -> bool:
    return bool(settings.OCR_ENABLED and shutil.which("tesseract"))


def _rows_from_page(page: pymupdf.Page) -> list[str]:
    """Rebuild table rows from word boxes (PDF text order is not reliably row-major)."""
    words = page.get_text("words")
    rows: list[tuple[float, list[tuple[float, str]]]] = []
    for x0, y0, _x1, y1, word, *_ in sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        center = (y0 + y1) / 2
        if rows and abs(rows[-1][0] - center) <= 3.0:
            rows[-1][1].append((x0, word))
        else:
            rows.append((center, [(x0, word)]))
    return [" ".join(w for _, w in sorted(items)) for _, items in rows]


def _ocr_image(image: Image.Image) -> str:
    import pytesseract

    gray = ImageOps.grayscale(image)
    if gray.width < 1600:
        scale = 1600 / gray.width
        gray = gray.resize((int(gray.width * scale), int(gray.height * scale)))
    try:
        return str(pytesseract.image_to_string(gray, config="--psm 6", timeout=OCR_TIMEOUT_SECONDS))
    except RuntimeError as exc:  # pytesseract raises RuntimeError on timeout
        raise ExtractionError("OCR timed out; try a smaller or clearer image.") from exc
    except pytesseract.TesseractError as exc:
        raise ExtractionError("OCR failed to read the image.") from exc


def _png_bytes(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def ingest(data: bytes, content_type: str) -> IngestedDocument:
    if content_type == PDF:
        return _ingest_pdf(data)
    if content_type in (PNG, JPEG):
        return _ingest_image(data, content_type)
    raise ExtractionError(f"Unsupported file type: {content_type}")


def _ingest_pdf(data: bytes) -> IngestedDocument:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # PyMuPDF raises several internal types
        raise ExtractionError("The PDF could not be opened.") from exc
    with doc:
        if doc.needs_pass:
            raise ExtractionError("Password-protected PDFs are not supported.")
        pages = [doc[i] for i in range(min(doc.page_count, MAX_PAGES))]
        lines: list[str] = []
        for page in pages:
            lines.extend(_rows_from_page(page))
        text = "\n".join(lines)
        if len(text.strip()) >= MIN_TEXT_CHARS:
            return IngestedDocument(text=text, method="pdf-text", pages=len(pages))
        # Scanned PDF: rasterise pages for OCR and/or a vision model.
        images: list[Image.Image] = []
        for page in pages:
            pix = page.get_pixmap(dpi=200)
            images.append(Image.open(io.BytesIO(pix.tobytes("png"))))
    return _from_images(images, method_prefix="pdf-scan")


def _ingest_image(data: bytes, content_type: str) -> IngestedDocument:
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception as exc:
        raise ExtractionError("The image could not be read.") from exc
    return _from_images([image], method_prefix="image")


def _from_images(images: list[Image.Image], method_prefix: str) -> IngestedDocument:
    inputs = [ImageInput(data=_png_bytes(img), media_type=PNG) for img in images]
    text = ""
    method = f"{method_prefix}-vision"
    if ocr_available():
        text = "\n".join(_ocr_image(img) for img in images)
        method = f"{method_prefix}-ocr"
    else:
        logger.info("ocr_unavailable", reason="tesseract binary not found or OCR disabled")
    return IngestedDocument(text=text, images=inputs, method=method, pages=len(images))
