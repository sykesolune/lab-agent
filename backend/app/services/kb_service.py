from chromadb.utils import embedding_functions
from chromadb.api.models.Collection import Collection
import chromadb

from app.config import BASE_DIR

KB_DIR = BASE_DIR / "data" / "kb"
CHROMA_DIR = BASE_DIR / "data" / "chroma"

_embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="BAAI/bge-small-zh-v1.5"
)


def get_embedding_fn():
    """ "懒加载 embedding 模型：只加载一次 之后就复用一个实例"""
    global _embedding_fn
    if _embedding_fn is not None:
        return _embedding_fn
    _embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name="BAAI/bge-small-zh-v1.5"
    )

    return _embedding_fn


_collection = None


def get_collection() -> Collection:
    global _collection
    if _collection is not None:
        return _collection
    KB_DIR.mkdir(parents=True, exist_ok=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    col = client.get_or_create_collection(
        name="lab_kb", embedding_function=_embedding_fn
    )
    if col.count() == 0:
        ids = []
        metas = []
        docs = []
        for path in sorted(KB_DIR.glob("*.md")):
            text = path.read_text(encoding="utf-8").strip()
            if not text:
                continue
            docs.append(text)
            ids.append(path.stem)
            metas.append({"source": path.name})
        if docs:
            col.add(documents=docs, metadatas=metas, ids=ids)
    _collection = col
    return _collection


def warmup():
    """ "启动时预热：把模型加载 + 首次检索的开销附在启动阶段，别落在用户请求上"""
    col = get_collection()
    if col.count() > 0:
        col.query(query_texts=["预热"], n_results=1)


def search(query: str):
    col = get_collection()
    if col.count() == 0:
        return ""
    res = col.query(query_texts=[query], n_results=col.count())
    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    distances = (res.get("distances") or [[]])[0]

    score_parts = []
    for doc, meta, distance in zip(docs, metas, distances):
        score = 1 / (1 + distance)
        if score < 0.5:
            continue
        name = meta.get("source") or ""
        score_parts.append({"content": f"[{name}]\n{doc}", "score": score})
    print(f"检索到的知识库内容:{score_parts}")
    score_parts.sort(key=lambda x: x["score"], reverse=True)
    final_parts = [item["content"] for item in score_parts[:2]]
    print(f"最终检索到的知识库内容:{final_parts}")
    return "\n\n".join(final_parts)
