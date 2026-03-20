import os
import pickle
import numpy as np
import faiss
from typing import List
from sentence_transformers import SentenceTransformer

print("📦 Loading embedding model...")
embed_model = SentenceTransformer("all-MiniLM-L6-v2")
EMBED_DIM   = 384
print("✅ Embedding model ready.")

FAISS_INDEX_PATH = "faiss_index.bin"
FAISS_META_PATH  = "faiss_meta.pkl"


def load_faiss():
    if os.path.exists(FAISS_INDEX_PATH) and os.path.exists(FAISS_META_PATH):
        index = faiss.read_index(FAISS_INDEX_PATH)
        with open(FAISS_META_PATH, "rb") as f:
            metadata = pickle.load(f)
        print(f"📂 FAISS loaded — {index.ntotal} vectors, {len(metadata)} metadata entries")
    else:
        index    = faiss.IndexFlatIP(EMBED_DIM)
        metadata = []
        print("🆕 Fresh FAISS index created")
    return index, metadata


def save_faiss(faiss_index, faiss_meta):
    faiss.write_index(faiss_index, FAISS_INDEX_PATH)
    with open(FAISS_META_PATH, "wb") as f:
        pickle.dump(faiss_meta, f)


def embed_texts(texts: List[str]) -> np.ndarray:
    vecs = embed_model.encode(
        texts,
        convert_to_numpy  = True,
        show_progress_bar = False,
        batch_size        = 32,
    ).astype(np.float32)
    faiss.normalize_L2(vecs)
    return vecs


faiss_index, faiss_meta = load_faiss()


def faiss_upsert(user_id: int, chunks: List[str]):
    global faiss_index, faiss_meta

    if not chunks:
        print(f"⚠️  No chunks to upsert for user_id={user_id}")
        return

    keep = [i for i, m in enumerate(faiss_meta) if m["user_id"] != user_id]
    if len(keep) < len(faiss_meta):
        if keep:
            kept_vecs   = np.vstack([faiss_index.reconstruct(i) for i in keep]).astype(np.float32)
            new_idx     = faiss.IndexFlatIP(EMBED_DIM)
            new_idx.add(kept_vecs)
            faiss_index = new_idx
            faiss_meta  = [faiss_meta[i] for i in keep]
        else:
            faiss_index = faiss.IndexFlatIP(EMBED_DIM)
            faiss_meta  = []
        print(f"🗑️  Cleared old vectors for user_id={user_id}")

    vecs = embed_texts(chunks)
    faiss_index.add(vecs)
    for chunk in chunks:
        faiss_meta.append({"user_id": user_id, "chunk_text": chunk})

    save_faiss(faiss_index, faiss_meta)
    print(f"✅ FAISS upserted {len(chunks)} chunks for user_id={user_id} | total={faiss_index.ntotal}")


def faiss_search(jd_text: str, top_k: int = 3) -> List[tuple]:
    if faiss_index.ntotal == 0:
        print("⚠️  FAISS index is empty — no resumes uploaded yet")
        return []

    query_vec       = embed_texts([jd_text])
    k               = min(top_k * 20, faiss_index.ntotal)
    scores, indices = faiss_index.search(query_vec, k)

    print(f"🔍 FAISS raw: {list(zip(indices[0][:10], [round(float(s),4) for s in scores[0][:10]]))}")

    seen: dict = {}
    for idx, score in zip(indices[0], scores[0]):
        if idx < 0 or idx >= len(faiss_meta):
            continue
        meta  = faiss_meta[idx]
        uid   = meta["user_id"]
        chunk = meta["chunk_text"]
        score = float(score)
        if uid not in seen or score > seen[uid][0]:
            seen[uid] = (score, chunk)

    ranked = sorted(seen.items(), key=lambda x: x[1][0], reverse=True)[:top_k]
    print(f"✅ Matched: {[(uid, round(sc,4)) for uid,(sc,_) in ranked]}")
    return [(uid, sc, ck) for uid, (sc, ck) in ranked]