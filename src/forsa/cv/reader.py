# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""Plain text from a CV file: PDF, DOCX, TXT or Markdown. Nothing is executed; files are size-limited."""

from __future__ import annotations

import io
import re
from pathlib import Path

MAX_BYTES = 10 * 1024 * 1024
SUPPORTED = (".pdf", ".docx", ".txt", ".md", ".markdown")


class CVReadError(ValueError):
    pass


def read_bytes(data: bytes, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if len(data) > MAX_BYTES:
        raise CVReadError("the CV file is larger than 10 MB")
    if ext == ".pdf" or data[:5] == b"%PDF-":
        return _pdf(data)
    if ext == ".docx" or data[:2] == b"PK":
        return _docx(data)
    if ext in (".txt", ".md", ".markdown", ""):
        return data.decode("utf-8", "replace")
    raise CVReadError(f"unsupported CV format '{ext}': use PDF, DOCX, TXT or MD (export .doc or .pages to PDF first)")


def read_file(path: str | Path) -> str:
    p = Path(path)
    if not p.is_file():
        raise CVReadError(f"CV file not found: {p}")
    return read_bytes(p.read_bytes(), p.name)


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader  # noqa: PLC0415

    try:
        r = PdfReader(io.BytesIO(data))
        if r.is_encrypted:
            raise CVReadError("the PDF is password-protected: export an unprotected copy")
        text = "\n".join((pg.extract_text() or "") for pg in r.pages[:10])
    except CVReadError:
        raise
    except Exception as ex:  # noqa: BLE001 - malformed PDFs raise many kinds of errors
        raise CVReadError(f"could not read the PDF ({str(ex)[:80]})") from None
    if len(re.sub(r"\s", "", text)) < 50:
        raise CVReadError("the PDF has no text layer (it is a scanned image). Export your CV as a text PDF or DOCX")
    return text


def _docx(data: bytes) -> str:
    from docx import Document  # noqa: PLC0415

    try:
        doc = Document(io.BytesIO(data))
    except Exception as ex:  # noqa: BLE001
        raise CVReadError(f"could not read the DOCX ({str(ex)[:80]})") from None
    lines = []
    for block in doc.element.body.iterchildren():
        tag = block.tag.rsplit("}", 1)[-1]
        if tag == "p":
            t = "".join(n.text or "" for n in block.iter() if n.tag.endswith("}t"))
            style = block.find(".//{*}pStyle")
            is_list = block.find(".//{*}numPr") is not None or (style is not None and "List" in str(style.get(
                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val", "")))
            lines.append(("• " if is_list and t.strip() else "") + t)
        elif tag == "tbl":
            for row in block.iter():
                if row.tag.endswith("}tr"):
                    cells = []
                    for cell in row:
                        if cell.tag.endswith("}tc"):
                            cells.append(" ".join("".join(n.text or "" for n in p.iter() if n.tag.endswith("}t"))
                                                  for p in cell if p.tag.endswith("}p")).strip())
                    lines.append(" | ".join(c for c in cells if c))
    return "\n".join(lines)
