from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional


@dataclass
class KnowledgeDocumentMeta:
    id: str
    filename: str
    title: str
    category: str
    chunk_count: int
    character_count: int
    updated_at: str
    file_type: str = ".txt"
    file_size: int = 0
    agency_id: int = 1


@dataclass
class DocumentChunk:
    chunk_id: str
    document_id: str
    document_name: str
    title: str
    category: str
    content: str
    agency_id: int = 1


SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".pdf", ".docx", ".doc"}


def _infer_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback.replace("_", " ").replace("-", " ").title()


def _infer_category(filename: str, text: str = "") -> str:
    combined = (filename + " " + text[:500]).lower()
    if "brochure" in combined or "catalog" in combined:
        return "Brochure"
    if "floor" in combined or "plan" in combined or "layout" in combined:
        return "Floor Plan"
    if (
        "price" in combined
        or "pricing" in combined
        or "payment" in combined
        or "cost" in combined
    ):
        return "Price Sheet & Payment Plans"
    if "spec" in combined or "amenit" in combined or "feature" in combined:
        return "Specifications & Amenities"
    if (
        "rera" in combined
        or "legal" in combined
        or "title" in combined
        or "compliance" in combined
        or "security" in combined
    ):
        return "RERA & Legal"
    if (
        "locality" in combined
        or "guide" in combined
        or "neighbourhood" in combined
        or "nearby" in combined
    ):
        return "Locality Guide"
    if "developer" in combined or "builder" in combined:
        return "Developer Information"
    if "faq" in combined or "question" in combined or "integration" in combined:
        return "FAQ & Guidelines"
    if "product" in combined or "overview" in combined:
        return "Product Overview"
    return "General"


def extract_text_from_file(path: Path) -> str:
    """Extract plain text from TXT, Markdown, PDF, or DOCX documents."""
    ext = path.suffix.lower()
    if ext in {".txt", ".md", ".markdown"}:
        return path.read_text(encoding="utf-8", errors="ignore").strip()

    if ext == ".pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            pages: List[str] = []
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    pages.append(text.strip())
            return "\n\n".join(pages).strip()
        except Exception as exc:
            return f"[Error extracting PDF {path.name}: {exc}]"

    if ext in {".docx", ".doc"}:
        try:
            import docx

            doc = docx.Document(str(path))
            paras: List[str] = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        paras.append(" | ".join(cells))
            return "\n\n".join(paras).strip()
        except Exception as exc:
            return f"[Error extracting DOCX {path.name}: {exc}]"

    return ""


def chunk_text(text: str, chunk_size: int = 500, chunk_overlap: int = 80) -> List[str]:
    """Split text into overlapping chunks without breaking mid-word where avoidable."""
    cleaned = "\n".join(line.rstrip() for line in text.strip().splitlines()).strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: List[str] = []
    start = 0
    length = len(cleaned)
    step_floor = max(50, chunk_size - chunk_overlap)

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            split_at = cleaned.rfind("\n\n", start + step_floor // 2, end)
            if split_at == -1:
                split_at = cleaned.rfind("\n", start + step_floor // 2, end)
            if split_at == -1:
                split_at = cleaned.rfind(". ", start + step_floor // 2, end)
            if split_at == -1:
                split_at = cleaned.rfind(" ", start + step_floor // 2, end)
            if split_at != -1 and split_at > start:
                end = split_at + 1

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= length:
            break
        next_start = end - chunk_overlap
        start = next_start if next_start > start else end

    return chunks


def load_knowledge_documents(
    kb_dir: Path,
    chunk_size: int = 500,
    chunk_overlap: int = 80,
    agency_id: int = 1,
) -> tuple[List[KnowledgeDocumentMeta], List[DocumentChunk]]:
    """Load Markdown, plain-text, PDF, and DOCX documents from directory and chunk them."""
    if not kb_dir.exists() or not kb_dir.is_dir():
        return [], []

    docs_meta: List[KnowledgeDocumentMeta] = []
    all_chunks: List[DocumentChunk] = []

    files = sorted(
        [
            p
            for p in kb_dir.iterdir()
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
        ],
        key=lambda p: p.name.lower(),
    )

    for path in files:
        raw_text = extract_text_from_file(path)
        if not raw_text:
            continue

        doc_id = path.stem
        title = _infer_title(raw_text, path.stem)
        category = _infer_category(path.name, raw_text)
        pieces = chunk_text(raw_text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
        fsize = path.stat().st_size

        docs_meta.append(
            KnowledgeDocumentMeta(
                id=doc_id,
                filename=path.name,
                title=title,
                category=category,
                chunk_count=len(pieces),
                character_count=len(raw_text),
                updated_at=mtime,
                file_type=path.suffix.lower(),
                file_size=fsize,
                agency_id=agency_id,
            )
        )

        for idx, piece in enumerate(pieces):
            all_chunks.append(
                DocumentChunk(
                    chunk_id=f"{doc_id}__chunk_{idx}",
                    document_id=doc_id,
                    document_name=path.name,
                    title=title,
                    category=category,
                    content=piece,
                    agency_id=agency_id,
                )
            )

    return docs_meta, all_chunks
