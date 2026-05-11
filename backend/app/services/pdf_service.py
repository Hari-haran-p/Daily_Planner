import os
import uuid
from pathlib import Path
from app.config import get_settings

settings = get_settings()


async def save_upload(file_bytes: bytes, original_filename: str) -> str:
    Path(settings.uploads_dir).mkdir(parents=True, exist_ok=True)
    ext = Path(original_filename).suffix
    unique_name = f"{uuid.uuid4()}{ext}"
    dest = Path(settings.uploads_dir) / unique_name
    dest.write_bytes(file_bytes)
    return str(dest)


def extract_text_from_pdf(file_path: str) -> str:
    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
        return "\n".join(text_parts)
    except Exception as e:
        return f"PDF extraction failed: {e}"
