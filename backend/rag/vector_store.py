import os
from typing import List, Dict, Any
import chromadb
from chromadb.config import Settings
from .embedder import embed_texts, embed_query, EMBEDDING_DIMENSIONS


COLLECTION_NAME = "cv_documents"


def _get_chroma_client() -> chromadb.ClientAPI:
    persist_dir = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    os.makedirs(persist_dir, exist_ok=True)
    return chromadb.PersistentClient(path=persist_dir)


def get_or_create_collection() -> chromadb.Collection:
    client = _get_chroma_client()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def add_chunks(
    chunks: List[Any],  # List[Chunk] from chunker
    source_id: str,
) -> int:
    """Add chunks to the vector store. Returns number of chunks added."""
    collection = get_or_create_collection()

    texts = [c.text for c in chunks]
    metadatas = [c.metadata for c in chunks]
    ids = [f"{source_id}_chunk_{i}" for i in range(len(chunks))]

    # Delete existing chunks for this source
    try:
        existing = collection.get(where={"source": chunks[0].metadata["source"]})
        if existing["ids"]:
            collection.delete(ids=existing["ids"])
    except Exception:
        pass

    if not texts:
        return 0

    embeddings = embed_texts(texts)

    collection.add(
        ids=ids,
        embeddings=embeddings,
        documents=texts,
        metadatas=metadatas,
    )

    return len(chunks)


def query_similar(
    query: str,
    n_results: int = 5,
) -> List[Dict[str, Any]]:
    """
    Query the vector store for chunks similar to the query.
    Returns list of dicts with 'text', 'source', 'score'.
    """
    collection = get_or_create_collection()
    count = collection.count()
    if count == 0:
        return []

    n_results = min(n_results, count)
    query_embedding = embed_query(query)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        include=["documents", "metadatas", "distances"],
    )

    output = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        # Cosine distance → similarity score (0–1)
        similarity = 1 - dist
        output.append({
            "text": doc,
            "source": meta.get("source", "unknown"),
            "chunk_index": meta.get("chunk_index", 0),
            "score": round(similarity, 4),
        })

    return output


def list_sources() -> List[str]:
    """Return list of unique source document names in the store."""
    collection = get_or_create_collection()
    if collection.count() == 0:
        return []
    all_items = collection.get(include=["metadatas"])
    sources = {m.get("source", "unknown") for m in all_items["metadatas"]}
    return sorted(sources)


def delete_source(source_name: str) -> int:
    """Delete all chunks belonging to a source. Returns count deleted."""
    collection = get_or_create_collection()
    existing = collection.get(where={"source": source_name})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
        return len(existing["ids"])
    return 0
