"""Embedding model and ChromaDB storage."""

from functools import lru_cache

from chromadb.config import Settings as ChromaSettings
from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings
from langchain_huggingface import HuggingFaceEmbeddings

from app.config import get_settings
from app.ingestion.chunker import Chunk

BATCH_SIZE = 500  # below ChromaDB's per-call limit


@lru_cache
def get_embeddings() -> Embeddings:
    """Runs locally, so document text is not sent anywhere to be embedded."""
    return HuggingFaceEmbeddings(
        model_name=get_settings().embedding_model,
        encode_kwargs={"normalize_embeddings": True},
    )


@lru_cache
def get_vector_store() -> Chroma:
    return Chroma(
        collection_name="document_chunks",
        embedding_function=get_embeddings(),
        persist_directory=str(get_settings().data_dir / "chroma"),
        client_settings=ChromaSettings(anonymized_telemetry=False),
        # Cosine distance, so that relevance is simply 1 - distance.
        collection_configuration={"hnsw": {"space": "cosine"}},
    )


def store_chunks(chunks: list[Chunk]) -> None:
    store = get_vector_store()
    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start : start + BATCH_SIZE]
        store.add_texts(
            texts=[chunk.text for chunk in batch],
            metadatas=[
                {"document_id": chunk.document_id, "page": chunk.page} for chunk in batch
            ],
            ids=[f"{chunk.document_id}:{start + i}" for i, chunk in enumerate(batch)],
        )


def delete_chunks(document_id: str) -> None:
    get_vector_store().delete(where={"document_id": document_id})
