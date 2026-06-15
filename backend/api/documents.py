import os
import shutil
import uuid
from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel
from typing import List

from rag.chunker import chunk_text, extract_text_from_file
from rag.vector_store import add_chunks, list_sources, delete_source

router = APIRouter(prefix="/documents", tags=["documents"])

DOCUMENTS_DIR = os.getenv("DOCUMENTS_DIR", "./documents")
ALLOWED_EXTENSIONS = {".txt", ".pdf", ".docx"}


class DocumentInfo(BaseModel):
    sources: List[str]
    total: int


class IngestResponse(BaseModel):
    source: str
    chunks_added: int
    message: str


class DeleteResponse(BaseModel):
    source: str
    chunks_deleted: int


@router.post("/upload", response_model=IngestResponse)
async def upload_document(file: UploadFile = File(...)):
    """Upload a document and ingest it into the vector store."""
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{ext}' not supported. Allowed: {ALLOWED_EXTENSIONS}",
        )

    os.makedirs(DOCUMENTS_DIR, exist_ok=True)
    safe_name = f"{file.filename}"
    file_path = os.path.join(DOCUMENTS_DIR, safe_name)

    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        text = extract_text_from_file(file_path)
    except Exception as e:
        os.remove(file_path)
        raise HTTPException(status_code=422, detail=f"Could not parse file: {e}")

    if not text.strip():
        os.remove(file_path)
        raise HTTPException(status_code=422, detail="File appears to be empty or unreadable.")

    source_id = str(uuid.uuid4())
    chunks = chunk_text(text, source=safe_name, chunk_size=400, chunk_overlap=40)
    count = add_chunks(chunks, source_id=source_id)

    return IngestResponse(
        source=safe_name,
        chunks_added=count,
        message=f"Successfully ingested '{safe_name}' into {count} chunks.",
    )


@router.get("/", response_model=DocumentInfo)
async def get_documents():
    """List all ingested document sources."""
    sources = list_sources()
    return DocumentInfo(sources=sources, total=len(sources))


@router.delete("/{source_name}", response_model=DeleteResponse)
async def remove_document(source_name: str):
    """Remove a document and all its chunks from the vector store."""
    deleted = delete_source(source_name)
    if deleted == 0:
        raise HTTPException(status_code=404, detail=f"Source '{source_name}' not found.")

    # Also remove the file if it exists
    file_path = os.path.join(DOCUMENTS_DIR, source_name)
    if os.path.exists(file_path):
        os.remove(file_path)

    return DeleteResponse(source=source_name, chunks_deleted=deleted)
