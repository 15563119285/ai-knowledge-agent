from pathlib import Path

from langchain_chroma import Chroma

from app.config import settings
from app.rag.embeddings import get_embeddings


def get_vector_store() -> Chroma:
    Path(settings.vector_dir).mkdir(parents=True, exist_ok=True)
    return Chroma(
        collection_name="campus_knowledge",
        embedding_function=get_embeddings(),
        persist_directory=settings.vector_dir,
    )
