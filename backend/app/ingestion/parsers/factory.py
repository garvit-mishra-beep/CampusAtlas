"""Parser factory."""

from .pdf import PDFParser
from .docx import DOCXParser
from .txt import TXTParser


def get_parser(file_extension: str):
    """Return parser instance based on file extension."""
    ext = file_extension.lower().lstrip(".")
    if ext == "pdf":
        return PDFParser()
    elif ext == "docx":
        return DOCXParser()
    elif ext == "txt":
        return TXTParser()
    else:
        raise ValueError(f"Unsupported file extension: {file_extension}")