from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from charset_normalizer import from_bytes


SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".md",
    ".csv",
    ".xlsx",
    ".html",
    ".htm",
    ".json",
    ".rtf",
}

CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".html": "text/html",
    ".htm": "text/html",
    ".json": "application/json",
    ".rtf": "application/rtf",
}


@dataclass
class ParsedDocument:
    text: str
    tables: list[dict[str, Any]] = field(default_factory=list)
    pages: list[str] = field(default_factory=list)
    page_count: int = 1
    extra: dict[str, Any] = field(default_factory=dict)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_language(text: str) -> str:
    sample = text[:4000]
    letters = re.findall(r"[A-Za-zÀ-ÿ]", sample)
    if not letters:
        return "unknown"
    ascii_letters = sum(1 for ch in letters if ord(ch) < 128)
    return "en" if ascii_letters / max(len(letters), 1) > 0.7 else "mixed"


def decode_text(data: bytes) -> str:
    result = from_bytes(data).best()
    if result is None:
        return data.decode("utf-8", errors="replace")
    return str(result)


def _clean(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _table_payload(headers: list[str], rows: list[list[str]], source: str, index: int) -> dict[str, Any]:
    normalized_headers = [h or f"col_{i+1}" for i, h in enumerate(headers)]
    records = []
    for row in rows:
        record = {}
        for i, header in enumerate(normalized_headers):
            record[header] = row[i] if i < len(row) else ""
        if any(str(value).strip() for value in record.values()):
            records.append(record)
    return {
        "index": index,
        "source": source,
        "headers": normalized_headers,
        "rows": records,
        "row_count": len(records),
    }


def parse_pdf(data: bytes) -> ParsedDocument:
    import pdfplumber

    pages: list[str] = []
    tables: list[dict[str, Any]] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            pages.append(page_text)
            raw_tables = page.extract_tables() or []
            for table in raw_tables:
                if not table:
                    continue
                headers = [str(cell or "").strip() for cell in table[0]]
                body = [[str(cell or "").strip() for cell in row] for row in table[1:]]
                tables.append(_table_payload(headers, body, f"pdf:page:{page_number}", len(tables)))
    text = _clean("\n\n".join(pages))
    return ParsedDocument(text=text, tables=tables, pages=pages, page_count=len(pages) or 1)


def parse_docx(data: bytes) -> ParsedDocument:
    from docx import Document

    document = Document(io.BytesIO(data))
    paragraphs = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    tables: list[dict[str, Any]] = []
    for table in document.tables:
        grid = [[(cell.text or "").strip() for cell in row.cells] for row in table.rows]
        if not grid:
            continue
        tables.append(_table_payload(grid[0], grid[1:], "docx", len(tables)))
    text = _clean("\n".join(paragraphs))
    if tables and not text:
        text = _clean("\n".join(" | ".join(t["headers"]) for t in tables))
    return ParsedDocument(text=text, tables=tables, pages=[text], page_count=1)


def parse_spreadsheet(data: bytes, extension: str) -> ParsedDocument:
    import pandas as pd

    buffer = io.BytesIO(data)
    if extension == ".csv":
        frame = pd.read_csv(buffer, dtype=str).fillna("")
        sheets = {"Sheet1": frame}
    else:
        sheets = pd.read_excel(buffer, sheet_name=None, dtype=str)
        sheets = {name: frame.fillna("") for name, frame in sheets.items()}

    tables: list[dict[str, Any]] = []
    chunks: list[str] = []
    for name, frame in sheets.items():
        headers = [str(col) for col in frame.columns.tolist()]
        rows = frame.astype(str).values.tolist()
        tables.append(_table_payload(headers, rows, f"sheet:{name}", len(tables)))
        preview = frame.head(40).to_csv(index=False)
        chunks.append(f"# {name}\n{preview}")
    text = _clean("\n\n".join(chunks))
    return ParsedDocument(text=text, tables=tables, pages=chunks, page_count=len(sheets))


def parse_html(data: bytes) -> ParsedDocument:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(decode_text(data), "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = _clean(soup.get_text("\n"))
    tables: list[dict[str, Any]] = []
    for html_table in soup.find_all("table"):
        rows = []
        for tr in html_table.find_all("tr"):
            cells = [td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"])]
            if cells:
                rows.append(cells)
        if rows:
            tables.append(_table_payload(rows[0], rows[1:], "html", len(tables)))
    return ParsedDocument(text=text, tables=tables, pages=[text], page_count=1)


def parse_json(data: bytes) -> ParsedDocument:
    import json

    payload = json.loads(decode_text(data))
    pretty = json.dumps(payload, ensure_ascii=False, indent=2)
    return ParsedDocument(text=pretty, pages=[pretty], extra={"json": payload})


def parse_plain(data: bytes) -> ParsedDocument:
    text = _clean(decode_text(data))
    return ParsedDocument(text=text, pages=[text], page_count=1)


def parse_bytes(filename: str, data: bytes) -> ParsedDocument:
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{extension or filename}'. "
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )
    if extension == ".pdf":
        return parse_pdf(data)
    if extension == ".docx":
        return parse_docx(data)
    if extension in {".csv", ".xlsx"}:
        return parse_spreadsheet(data, extension)
    if extension in {".html", ".htm"}:
        return parse_html(data)
    if extension == ".json":
        return parse_json(data)
    return parse_plain(data)
