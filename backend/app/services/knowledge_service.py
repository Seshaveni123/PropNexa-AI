from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.knowledge import KnowledgeDocument
from app.rag.document_loader import (
    SUPPORTED_EXTENSIONS,
    _infer_category,
    _infer_title,
    chunk_text,
    extract_text_from_file,
)
from app.rag.vector_store import FAISSVectorStore, SentenceTransformerEmbedder

_embedder_instance: Optional[SentenceTransformerEmbedder] = None
_vector_stores: Dict[int, FAISSVectorStore] = {}


def get_shared_embedder() -> SentenceTransformerEmbedder:
    global _embedder_instance
    if _embedder_instance is None:
        settings = get_settings()
        _embedder_instance = SentenceTransformerEmbedder(model_name=settings.embedding_model)
    return _embedder_instance


def get_agency_vector_store(agency_id: int) -> FAISSVectorStore:
    """Return or create an isolated FAISSVectorStore instance for the given agency."""
    if agency_id in _vector_stores:
        return _vector_stores[agency_id]

    settings = get_settings()
    store = FAISSVectorStore(
        index_dir=Path(settings.faiss_index_path),
        kb_dir=Path(settings.knowledge_base_dir),
        embedder=get_shared_embedder(),
        chunk_size=settings.rag_chunk_size,
        chunk_overlap=settings.rag_chunk_overlap,
        agency_id=agency_id,
    )
    store.ensure_loaded()
    _vector_stores[agency_id] = store
    return store


def list_agency_documents(db: Session, agency_id: int) -> List[KnowledgeDocument]:
    """Retrieve all knowledge documents belonging strictly to the agency."""
    return (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.agency_id == agency_id)
        .order_by(KnowledgeDocument.created_at.desc())
        .all()
    )


def get_agency_document(db: Session, agency_id: int, doc_id: int) -> KnowledgeDocument:
    """Get single document ensuring agency isolation."""
    doc = (
        db.query(KnowledgeDocument)
        .filter(
            KnowledgeDocument.id == doc_id,
            KnowledgeDocument.agency_id == agency_id,
        )
        .first()
    )
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge document not found or does not belong to your agency.",
        )
    return doc


def upload_agency_document(
    db: Session,
    agency_id: int,
    user_id: Optional[int],
    filename: str,
    content_bytes: bytes,
    category_override: Optional[str] = None,
    property_id: Optional[int] = None,
) -> KnowledgeDocument:
    """Save document to agency directory, extract text, chunk, index, and persist DB record."""
    settings = get_settings()
    safe_name = Path(filename).name.strip()
    ext = Path(safe_name).suffix.lower()

    if not safe_name or ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    # 15 MB limit
    if len(content_bytes) > 15 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document size must not exceed 15 MB.",
        )

    agency_kb_dir = Path(settings.knowledge_base_dir) / f"agency_{agency_id}"
    agency_kb_dir.mkdir(parents=True, exist_ok=True)
    target_path = agency_kb_dir / safe_name
    target_path.write_bytes(content_bytes)

    # Extract text and metadata
    raw_text = extract_text_from_file(target_path)
    title = _infer_title(raw_text, target_path.stem)
    category = category_override or _infer_category(safe_name, raw_text)
    chunks = chunk_text(
        raw_text,
        chunk_size=settings.rag_chunk_size,
        chunk_overlap=settings.rag_chunk_overlap,
    )

    # Check if existing record in DB
    existing = (
        db.query(KnowledgeDocument)
        .filter(
            KnowledgeDocument.agency_id == agency_id,
            KnowledgeDocument.filename == safe_name,
        )
        .first()
    )

    now = datetime.now(timezone.utc)
    if existing:
        existing.title = title
        existing.category = category
        existing.property_id = property_id if property_id is not None else existing.property_id
        existing.file_type = ext
        existing.file_size = len(content_bytes)
        existing.character_count = len(raw_text)
        existing.chunk_count = len(chunks)
        existing.status = "indexed"
        existing.error_message = None
        existing.updated_at = now
        doc_record = existing
    else:
        doc_record = KnowledgeDocument(
            agency_id=agency_id,
            property_id=property_id,
            filename=safe_name,
            title=title,
            category=category,
            file_type=ext,
            file_size=len(content_bytes),
            character_count=len(raw_text),
            chunk_count=len(chunks),
            status="indexed",
            created_by_user_id=user_id,
            created_at=now,
            updated_at=now,
        )
        db.add(doc_record)

    db.commit()
    db.refresh(doc_record)

    # Rebuild the agency's FAISS index
    store = get_agency_vector_store(agency_id)
    store.build_index()

    return doc_record


def delete_agency_document(db: Session, agency_id: int, doc_id: int) -> bool:
    """Delete document from agency storage, database, and update vector index."""
    doc = get_agency_document(db, agency_id, doc_id)
    filename = doc.filename

    db.delete(doc)
    db.commit()

    store = get_agency_vector_store(agency_id)
    store.delete_document(filename)
    return True


def reindex_agency_knowledge(db: Session, agency_id: int) -> int:
    """Rebuild agency FAISS index from stored documents."""
    store = get_agency_vector_store(agency_id)
    chunk_count = store.build_index()

    # Update chunk counts in DB
    docs = list_agency_documents(db, agency_id)
    for d in docs:
        d.status = "indexed"
        d.updated_at = datetime.now(timezone.utc)
    db.commit()
    return chunk_count


def search_agency_knowledge(
    agency_id: int, query: str, top_k: int = 4
) -> Dict[str, Any]:
    """Search knowledge base with strict agency-level filtering."""
    store = get_agency_vector_store(agency_id)
    return store.search(query=query, top_k=top_k)
