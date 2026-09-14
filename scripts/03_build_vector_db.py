"""
Phase 2 - Step 3: Embed every chunk and store it in a persistent ChromaDB
collection, with full citation metadata attached to each vector.

Requirements (see requirements.txt):
    pip install chromadb sentence-transformers
"""
import json
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

PROC_DIR = Path(__file__).parent.parent / "data" / "processed"
DB_DIR = Path(__file__).parent.parent / "db"

COLLECTION_NAME = "ip_sakti_legal_corpus"
EMBEDDING_MODEL = "BAAI/bge-base-en-v1.5"  # stronger retrieval quality than MiniLM, still free/local


def main():
    with open(PROC_DIR / "all_chunks.json", encoding="utf-8") as f:
        chunks = json.load(f)
    print(f"Loaded {len(chunks)} chunks")

    print(f"Loading embedding model: {EMBEDDING_MODEL} (downloads once, then cached)")
    model = SentenceTransformer(EMBEDDING_MODEL)

    # BGE models: documents/passages are embedded as-is, no prefix needed.
    # (Only queries need a special instruction prefix - see 04_test_retrieval.py)
    texts = [c["text"] for c in chunks]
    print("Generating embeddings...")
    embeddings = model.encode(
        texts, show_progress_bar=True, batch_size=32, normalize_embeddings=True
    ).tolist()

    client = chromadb.PersistentClient(path=str(DB_DIR))
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = client.create_collection(
        COLLECTION_NAME, metadata={"hnsw:space": "cosine"}
    )

    ids = [c["chunk_id"] for c in chunks]
    metadatas = [
        {
            "source_document": c["source_document"] or "",
            "act_type": c["act_type"] or "",
            "section_number": c["section_number"] or "",
            "section_title": c["section_title"] or "",
        }
        for c in chunks
    ]

    BATCH = 500
    for i in range(0, len(ids), BATCH):
        collection.add(
            ids=ids[i:i + BATCH],
            embeddings=embeddings[i:i + BATCH],
            documents=texts[i:i + BATCH],
            metadatas=metadatas[i:i + BATCH],
        )
        print(f"  added {min(i + BATCH, len(ids))}/{len(ids)}")

    print(f"\nDone. Collection '{COLLECTION_NAME}' persisted at {DB_DIR}")
    print(f"Total vectors stored: {collection.count()}")


if __name__ == "__main__":
    main()