from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import settings
from app.rag.vector_store import get_vector_store

SUPPORTED_SUFFIXES = {".md", ".txt"}


def load_documents() -> list[Document]:
    knowledge_path = Path(settings.knowledge_dir)
    knowledge_path.mkdir(parents=True, exist_ok=True)

    documents: list[Document] = []
    for path in sorted(knowledge_path.rglob("*")):
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
            text = path.read_text(encoding="utf-8")
            if text.strip():
                documents.append(Document(page_content=text, metadata={"source": path.name}))
    return documents


def split_documents(documents: list[Document]) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=80,
        separators=["\n## ", "\n### ", "\n", "。", "！", "？", " ", ""],
    )
    return splitter.split_documents(documents)


def ingest(rebuild: bool = False) -> dict[str, int]:
    documents = load_documents()
    chunks = split_documents(documents)

    vector_store = get_vector_store()
    if rebuild:
        try:
            vector_store.delete_collection()
        except Exception:
            pass
        vector_store = get_vector_store()

    if chunks:
        vector_store.add_documents(chunks)

    return {"documents": len(documents), "chunks": len(chunks)}


def ingest_file(filename: str, content: bytes) -> dict[str, int]:
    knowledge_path = Path(settings.knowledge_dir)
    knowledge_path.mkdir(parents=True, exist_ok=True)

    safe_name = Path(filename).name
    if Path(safe_name).suffix.lower() not in SUPPORTED_SUFFIXES:
        raise ValueError("仅支持 .txt 和 .md 文档")

    path = knowledge_path / safe_name
    path.write_bytes(content)

    text = content.decode("utf-8", errors="ignore")
    chunks = split_documents([Document(page_content=text, metadata={"source": safe_name})])
    vector_store = get_vector_store()
    if chunks:
        vector_store.add_documents(chunks)
    return {"documents": 1, "chunks": len(chunks), "filename": safe_name}
