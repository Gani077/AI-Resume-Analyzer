"""Parse uploads in a short-lived worker. No file path comes from the client."""

import io
import os
import subprocess
import sys
import zipfile
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024
MAX_CHARS = 100_000
LOCKED = "This file appears to be encrypted. Export an unlocked PDF or DOCX."
CORRUPT = "Cannot read this file. Check its format or export a fresh PDF or DOCX."
COMPLEX = "This document is too complex to read. Export a smaller, simpler copy."


class ResumeError(ValueError):
    pass


def read_pdf(data):
    import pdfplumber
    from pdfminer.pdfdocument import PDFPasswordIncorrect

    if not data.startswith(b"%PDF-"):
        raise ResumeError(CORRUPT)
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            if pdf.doc.encryption:
                raise ResumeError(LOCKED)
            if len(pdf.pages) > 12:
                raise ResumeError("Please upload a resume with 12 PDF pages or fewer.")
            lines = []
            for page in pdf.pages:
                lines.append(page.extract_text() or "")
                page.close()
            return "\n".join(lines)
    except pdfplumber.utils.exceptions.PdfminerException as exc:
        if exc.args and isinstance(exc.args[0], PDFPasswordIncorrect):
            raise ResumeError(LOCKED) from None
        raise ResumeError(CORRUPT) from None
    except PDFPasswordIncorrect:
        raise ResumeError(LOCKED) from None


def read_docx(data):
    from docx import Document
    from docx.table import Table

    if data.startswith(b"\xd0\xcf\x11\xe0"):
        raise ResumeError(LOCKED)
    stream = io.BytesIO(data)
    with zipfile.ZipFile(stream) as archive:
        entries = archive.infolist()
        if len(entries) > 500 or sum(e.file_size for e in entries) > 24 * 1024 * 1024:
            raise ResumeError(COMPLEX)
        if any(e.flag_bits & 1 for e in entries):
            raise ResumeError(LOCKED)
        if "word/document.xml" not in archive.namelist():
            raise ResumeError(CORRUPT)
    document = Document(stream)
    lines = []
    for section in document.sections:
        for part in (section.header, section.first_page_header, section.footer):
            if not part.is_linked_to_previous:
                lines.extend(p.text for p in part.paragraphs)
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                lines.extend(cell.text for cell in row.cells)
        else:
            lines.append(block.text)
    return "\n".join(lines)


def extract_resume_text(file):
    if not file or not file.filename:
        raise ResumeError("Choose a resume to analyze.")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in {".pdf", ".docx"}:
        raise ResumeError("Choose a PDF or DOCX file.")
    data = file.read(MAX_BYTES + 1)
    if not data:
        raise ResumeError("The uploaded file is empty.")
    if len(data) > MAX_BYTES:
        raise ResumeError("Choose a file no larger than 5 MB.")
    try:
        worker = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).resolve()), suffix],
            check=False,
            input=data,
            capture_output=True,
            timeout=12,
            env={
                k: os.environ[k]
                for k in ("PATH", "SYSTEMROOT", "LANG")
                if k in os.environ
            },
        )
    except subprocess.TimeoutExpired:
        raise ResumeError(COMPLEX) from None
    if worker.returncode == 2 and worker.stdout:
        raise ResumeError(worker.stdout.decode("utf8"))
    if worker.returncode:
        raise ResumeError(COMPLEX)
    return worker.stdout.decode("utf8")


def main():
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (320 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (9, 10))
    data = sys.stdin.buffer.read(MAX_BYTES + 1)
    try:
        text = read_pdf(data) if sys.argv[1] == ".pdf" else read_docx(data)
        text = text.replace("\x00", "").strip()
        if len(text) > MAX_CHARS:
            raise ResumeError(COMPLEX)
        if sum(c.isalpha() for c in text) < 10:
            raise ResumeError(
                "No readable text found. For scanned files, run OCR first, then upload a searchable copy."
            )
    except ResumeError as error:
        sys.stdout.buffer.write(str(error).encode())
        return 2
    except Exception:
        sys.stdout.buffer.write(CORRUPT.encode())
        return 2
    sys.stdout.buffer.write(text.encode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
