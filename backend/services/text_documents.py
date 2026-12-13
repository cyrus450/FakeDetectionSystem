"""Local, bounded text extraction. Never silently accept a partial scan or decode."""

import re
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from defusedxml import ElementTree
from fastapi import HTTPException
from pypdf import PdfReader

from backend.ai.text.inference import MAX_CHARS

MAX_SIZE = 5 * 1024 * 1024


def read_docx(content):
    with ZipFile(BytesIO(content)) as archive:
        entries = archive.infolist()
        if len(entries) > 2000 or sum(e.file_size for e in entries) > 32 * 1024**2:
            raise HTTPException(413, "The expanded Word document is too large.")
        names = archive.namelist()
        if "[Content_Types].xml" not in names or names.count("word/document.xml") != 1:
            raise ValueError("Invalid Word archive")
        xml = ElementTree.fromstring(archive.read("word/document.xml"))
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    body = xml.find(ns + "body")
    if body is None:
        raise ValueError("Missing document body")
    paragraphs = []
    for para in body.iter(ns + "p"):
        parts = []
        for node in para.iter():
            if node.tag == ns + "t":
                parts.append(node.text or "")
            elif node.tag in (ns + "tab", ns + "br", ns + "cr"):
                parts.append(" ")
        paragraphs.append("".join(parts))
    return "\n\n".join(
        paragraphs
    ), "Word body and tables. Headers, footnotes, images and comments are excluded."


def read_pdf(content):
    if not content.startswith(b"%PDF-"):
        raise ValueError("Missing PDF header")
    reader = PdfReader(BytesIO(content))
    if reader.is_encrypted:
        raise HTTPException(422, "Remove password protection before uploading a PDF.")
    if len(reader.pages) > 80:
        raise HTTPException(413, "Choose a PDF with at most 80 pages.")
    pages = []
    for i, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        if not text.strip():
            raise HTTPException(
                422,
                f"Page {i} has no extractable text. Use a text-based PDF or paste the content.",
            )
        # A PDF line break usually reflects the printed column width. Retain
        # blank lines and page boundaries without inventing a sentence per line.
        text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        pages.append(re.sub(r"(?<!\n)\n(?!\n)", " ", text))
        if sum(map(len, pages)) > MAX_CHARS:
            raise HTTPException(413, "This PDF exceeds 100,000 extracted characters.")
    return (
        "\n\n".join(pages),
        f"Text layer of {len(pages)} PDF pages. Single line breaks are joined. Image text is excluded. Columns and reading order may vary.",
    )


def extract(filename, content):
    suffix = Path(filename).suffix.lower()
    if (
        suffix not in (".pdf", ".txt", ".docx")
        or len(filename) > 255
        or "\0" in filename
    ):
        raise HTTPException(
            400, "Choose a TXT, PDF or DOCX file with a valid filename."
        )
    if len(content) > MAX_SIZE:
        raise HTTPException(413, "Text files must be at most 5 MiB.")
    if not content:
        raise HTTPException(400, "Choose a non-empty document.")
    try:
        if suffix == ".pdf":
            return read_pdf(content)
        if suffix == ".docx":
            return read_docx(content)
        if content.startswith((b"%PDF-", b"PK\x03\x04")) or b"\0" in content:
            raise ValueError("Unexpected binary content")
        return content.decode(
            "utf-8-sig"
        ), "UTF-8 text. Paragraphs are preserved and line endings normalized."
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            400, "Unreadable document. Check the file type and use UTF-8 for TXT files."
        ) from exc
