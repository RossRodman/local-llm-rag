"""Text out of a PDF, page by page."""

import logging
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError, PdfStreamError

# pypdf warns about every small defect it repairs; those aren't ours to fix.
logging.getLogger("pypdf").setLevel(logging.ERROR)


class PdfError(Exception):
    """The file can't be indexed; the message says why, for the Documents page."""


@dataclass(frozen=True)
class ExtractedPdf:
    title: str | None
    # One string per page, in order; empty for a page without text.
    pages: list[str]


def read_pdf(path: Path) -> ExtractedPdf:
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            # Many PDFs are "encrypted" with an empty password just to set permissions.
            reader.decrypt("")
        pages = [clean_text(page.extract_text() or "") for page in reader.pages]
        title = _title(reader)
    except FileNotDecryptedError as error:
        raise PdfError("The PDF is password-protected") from error
    except (PdfReadError, PdfStreamError, ValueError, KeyError, TypeError) as error:
        raise PdfError(f"Not a readable PDF ({error})") from error

    if not pages:
        raise PdfError("The PDF has no pages")
    if not any(pages):
        raise PdfError("No text found: this looks like a scanned PDF, and OCR is not supported")
    return ExtractedPdf(title=title, pages=pages)


def _title(reader: PdfReader) -> str | None:
    metadata = reader.metadata
    title = metadata.title if metadata else None
    if isinstance(title, str) and title.strip():
        return " ".join(title.split())
    return None


_HYPHENATED = re.compile(r"(\w)-\n(\w)")
_LINE_BREAK = re.compile(r"[ \t]*\n[ \t]*")
_SPACES = re.compile(r"[ \t\u00a0]+")


def clean_text(text: str) -> str:
    """Undo the layout: rejoin hyphenated words, keep paragraphs, collapse the rest.

    NFKC turns typographic ligatures into letters ("ﬁnd" -> "find"), so a
    keyword search matches them.
    """
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = _HYPHENATED.sub(r"\1\2", text)
    text = _LINE_BREAK.sub("\n", text)
    paragraphs = re.split(r"\n{2,}", text)
    joined = "\n\n".join(_SPACES.sub(" ", p.replace("\n", " ")).strip() for p in paragraphs)
    return joined.strip()
