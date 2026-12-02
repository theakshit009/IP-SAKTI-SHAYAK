"""
Build a lightweight precomputed Gemini embedding index (data/processed/gemini_index.npz)
for low-memory cloud deployments (e.g. Render Free 512 MB RAM) without PyTorch.

Requires GEMINI_API_KEY in environment or .env.
"""
import json
import os
import re
import time
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

load_dotenv()

PROC_DIR = Path(__file__).parent.parent / "data" / "processed"
CHUNKS_PATH = PROC_DIR / "all_chunks.json"
OUT_PATH = PROC_DIR / "gemini_index.npz"

GEMINI_EMBED_MODEL = "gemini-embedding-001"
EMBED_DIM = 768
BATCH_SIZE = 20


def _retry_delay_seconds(exc: Exception, default: float = 25.0) -> float:
    match = re.search(r"retry in (\d+(?:\.\d+)?)s", str(exc), flags=re.IGNORECASE)
    if match:
        return float(match.group(1)) + 2.0
    return default


def embed_batch_with_retry(client: genai.Client, texts: list[str]) -> list[list[float]]:
    config = types.EmbedContentConfig(
        task_type="RETRIEVAL_DOCUMENT",
        output_dimensionality=EMBED_DIM,
    )
    while True:
        try:
            res = client.models.embed_content(
                model=GEMINI_EMBED_MODEL,
                contents=texts,
                config=config,
            )
            return [e.values for e in res.embeddings]
        except genai_errors.ClientError as exc:
            if getattr(exc, "code", None) == 429:
                wait_s = _retry_delay_seconds(exc)
                print(f"  Rate limit hit; waiting {wait_s:.1f}s...")
                time.sleep(wait_s)
            else:
                raise


def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("Set GEMINI_API_KEY before building the Gemini index.")

    with open(CHUNKS_PATH, encoding="utf-8") as f:
        chunks = json.load(f)
    print(f"Loaded {len(chunks)} chunks from {CHUNKS_PATH}")

    client = genai.Client(api_key=api_key)
    all_vecs: list[list[float]] = []

    for i in range(0, len(chunks), BATCH_SIZE):
        batch_texts = [c["text"] for c in chunks[i : i + BATCH_SIZE]]
        vecs = embed_batch_with_retry(client, batch_texts)
        all_vecs.extend(vecs)
        print(f"  Embedded {min(i + BATCH_SIZE, len(chunks))}/{len(chunks)}")
        if i + BATCH_SIZE < len(chunks):
            time.sleep(1.5)

    matrix = np.array(all_vecs, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    matrix = matrix / norms

    chunk_ids = np.array([c["chunk_id"] for c in chunks])
    np.savez_compressed(OUT_PATH, embeddings=matrix, chunk_ids=chunk_ids)
    print(f"Saved {matrix.shape} normalized embeddings to {OUT_PATH} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
