from pathlib import Path
import hashlib
import json
import shutil

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from solaris_support.config import CHROMA_PERSIST_DIR, DATA_PATH, EMBEDDING_MODEL

_COLLECTION = "solaris_support_kb"
_CHUNK_SIZE = 500
_CHUNK_OVERLAP = 100
_INDEX_META_FILE = "index_meta.json"


def _chroma_has_index(persist: Path) -> bool:
    """Chroma persistent client writes `chroma.sqlite3` under the persist path."""
    return persist.is_dir() and (persist / "chroma.sqlite3").is_file()


def _kb_fingerprint() -> str:
    data = DATA_PATH.read_bytes()
    return hashlib.sha256(data).hexdigest()


def _read_index_meta(persist: Path) -> dict:
    meta_path = persist / _INDEX_META_FILE
    if not meta_path.exists():
        return {}
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _write_index_meta(persist: Path) -> None:
    meta_path = persist / _INDEX_META_FILE
    payload = {
        "embedding_model": EMBEDDING_MODEL,
        "chunk_size": _CHUNK_SIZE,
        "chunk_overlap": _CHUNK_OVERLAP,
        "kb_sha256": _kb_fingerprint(),
    }
    meta_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _should_rebuild_index(persist: Path) -> bool:
    if not _chroma_has_index(persist):
        return True
    meta = _read_index_meta(persist)
    return (
        meta.get("embedding_model") != EMBEDDING_MODEL
        or meta.get("chunk_size") != _CHUNK_SIZE
        or meta.get("chunk_overlap") != _CHUNK_OVERLAP
        or meta.get("kb_sha256") != _kb_fingerprint()
    )


def _load_docs() -> list[Document]:
    raw_text = DATA_PATH.read_text(encoding="utf-8")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=_CHUNK_SIZE,
        chunk_overlap=_CHUNK_OVERLAP,
        separators=["\n## ", "\n### ", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_text(raw_text)
    cleaned_chunks: list[str] = []
    for chunk in chunks:
        normalized = chunk.strip()
        if normalized:
            cleaned_chunks.append(normalized)
    return [
        Document(page_content=chunk, metadata={"source": DATA_PATH.name, "chunk_id": i})
        for i, chunk in enumerate(cleaned_chunks)
    ]


def build_or_load_vectorstore() -> Chroma:
    embeddings = GoogleGenerativeAIEmbeddings(model=EMBEDDING_MODEL)
    CHROMA_PERSIST_DIR.mkdir(parents=True, exist_ok=True)

    if _should_rebuild_index(CHROMA_PERSIST_DIR):
        if CHROMA_PERSIST_DIR.exists():
            shutil.rmtree(CHROMA_PERSIST_DIR, ignore_errors=True)
        CHROMA_PERSIST_DIR.mkdir(parents=True, exist_ok=True)
        docs = _load_docs()
        vs = Chroma(
            persist_directory=str(CHROMA_PERSIST_DIR),
            embedding_function=embeddings,
            collection_name=_COLLECTION,
        )
        for i, doc in enumerate(docs):
            # Safer than bulk insert with this backend; avoids add_texts index mismatch bug.
            vs.add_texts(
                texts=[doc.page_content],
                metadatas=[doc.metadata],
                ids=[f"chunk-{i}"],
            )
        _write_index_meta(CHROMA_PERSIST_DIR)
        return vs

    if _chroma_has_index(CHROMA_PERSIST_DIR):
        return Chroma(
            persist_directory=str(CHROMA_PERSIST_DIR),
            embedding_function=embeddings,
            collection_name=_COLLECTION,
        )
    # Fallback safety: build fresh if metadata/index checks miss for any reason.
    docs = _load_docs()
    vs = Chroma(
        persist_directory=str(CHROMA_PERSIST_DIR),
        embedding_function=embeddings,
        collection_name=_COLLECTION,
    )
    for i, doc in enumerate(docs):
        vs.add_texts(
            texts=[doc.page_content],
            metadatas=[doc.metadata],
            ids=[f"chunk-{i}"],
        )
    _write_index_meta(CHROMA_PERSIST_DIR)
    return vs
