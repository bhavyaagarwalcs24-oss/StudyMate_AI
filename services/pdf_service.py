"""PDF validation, text extraction, and graceful edge-case handling."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from config import CONFIG
from utils.validators import safe_filename


@dataclass
class PDFExtractionResult:
    """Structured result from extracting text out of an uploaded PDF."""

    success: bool
    filename: str
    file_hash: str
    file_size_bytes: int
    page_count: int
    char_count: int
    extracted_text: str
    status: str  # 'ok' | 'empty' | 'scanned' | 'encrypted' | 'invalid' | 'too_large'
    message: str


def extract_text_from_pdf(file_bytes: bytes, filename: str) -> PDFExtractionResult:
    """Safely extract text from PDF bytes with full validation.

    Handles:
    - Empty uploads (0 bytes)
    - Oversized files (> MAX_PDF_SIZE_MB)
    - Invalid/corrupted non-PDF files
    - Encrypted/password-protected PDFs
    - PDFs with 0 pages or whitespace-only content
    - Scanned image-based PDFs (pages exist, virtually no selectable text)
    """
    clean_name = safe_filename(filename)
    size_bytes = len(file_bytes or b"")
    file_hash = hashlib.sha256(file_bytes or b"").hexdigest()

    if size_bytes == 0:
        return PDFExtractionResult(
            success=False,
            filename=clean_name,
            file_hash=file_hash,
            file_size_bytes=0,
            page_count=0,
            char_count=0,
            extracted_text="",
            status="empty",
            message="The uploaded file is empty (0 bytes). Please upload a valid PDF study document.",
        )

    max_bytes = CONFIG.max_pdf_size_mb * 1024 * 1024
    if size_bytes > max_bytes:
        return PDFExtractionResult(
            success=False,
            filename=clean_name,
            file_hash=file_hash,
            file_size_bytes=size_bytes,
            page_count=0,
            char_count=0,
            extracted_text="",
            status="too_large",
            message=f"File exceeds the {CONFIG.max_pdf_size_mb} MB limit. Please upload a smaller PDF or split it into chapters.",
        )

    if not file_bytes.lstrip().startswith(b"%PDF-"):
        return PDFExtractionResult(
            success=False,
            filename=clean_name,
            file_hash=file_hash,
            file_size_bytes=size_bytes,
            page_count=0,
            char_count=0,
            extracted_text="",
            status="invalid",
            message="This file does not appear to be a valid PDF (missing PDF header). Please upload a genuine `.pdf` file.",
        )

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
    except PdfReadError as exc:
        return PDFExtractionResult(
            success=False,
            filename=clean_name,
            file_hash=file_hash,
            file_size_bytes=size_bytes,
            page_count=0,
            char_count=0,
            extracted_text="",
            status="invalid",
            message=f"Could not read PDF (file may be corrupted): {exc}",
        )
    except Exception as exc:
        return PDFExtractionResult(
            success=False,
            filename=clean_name,
            file_hash=file_hash,
            file_size_bytes=size_bytes,
            page_count=0,
            char_count=0,
            extracted_text="",
            status="invalid",
            message=f"Unexpected error reading PDF: {exc}",
        )

    if reader.is_encrypted:
        try:
            decrypt_status = reader.decrypt("")
            if decrypt_status == 0:
                return PDFExtractionResult(
                    success=False,
                    filename=clean_name,
                    file_hash=file_hash,
                    file_size_bytes=size_bytes,
                    page_count=0,
                    char_count=0,
                    extracted_text="",
                    status="encrypted",
                    message="This PDF is password-protected. Please remove the password and upload it again.",
                )
        except Exception:
            return PDFExtractionResult(
                success=False,
                filename=clean_name,
                file_hash=file_hash,
                file_size_bytes=size_bytes,
                page_count=0,
                char_count=0,
                extracted_text="",
                status="encrypted",
                message="This PDF is encrypted and could not be decrypted automatically. Please upload an unlocked copy.",
            )

    page_count = len(reader.pages)
    if page_count == 0:
        return PDFExtractionResult(
            success=False,
            filename=clean_name,
            file_hash=file_hash,
            file_size_bytes=size_bytes,
            page_count=0,
            char_count=0,
            extracted_text="",
            status="empty",
            message="This PDF contains zero pages.",
        )

    pages_text: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        try:
            page_txt = (page.extract_text() or "").strip()
        except Exception:
            page_txt = ""
        if page_txt:
            pages_text.append(f"[Page {idx}]\n{page_txt}")

    full_text = "\n\n".join(pages_text).strip()
    alpha_chars = sum(1 for ch in full_text if ch.isalnum())

    if alpha_chars == 0:
        return PDFExtractionResult(
            success=False,
            filename=clean_name,
            file_hash=file_hash,
            file_size_bytes=size_bytes,
            page_count=page_count,
            char_count=0,
            extracted_text="",
            status="scanned",
            message=(
                f"Detected {page_count} page(s), but no selectable text was found. "
                "This looks like a scanned or image-only PDF. Please run OCR (e.g., via Adobe Acrobat or Google Drive) "
                "before uploading, or upload a text-based PDF."
            ),
        )

    if alpha_chars < 40 and page_count >= 1:
        return PDFExtractionResult(
            success=False,
            filename=clean_name,
            file_hash=file_hash,
            file_size_bytes=size_bytes,
            page_count=page_count,
            char_count=len(full_text),
            extracted_text=full_text,
            status="scanned",
            message=(
                f"Very little selectable text ({alpha_chars} alphanumeric chars across {page_count} page(s)) was found. "
                "The PDF may be mostly scanned images or nearly blank. Please upload a text-rich or OCR-processed PDF."
            ),
        )

    return PDFExtractionResult(
        success=True,
        filename=clean_name,
        file_hash=file_hash,
        file_size_bytes=size_bytes,
        page_count=page_count,
        char_count=len(full_text),
        extracted_text=full_text,
        status="ok",
        message=f"Successfully extracted {len(full_text):,} characters from {page_count} page(s).",
    )
