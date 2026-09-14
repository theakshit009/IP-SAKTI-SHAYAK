
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

DB_DIR = Path(__file__).parent.parent / "db"
COLLECTION_NAME = "ip_sakti_legal_corpus"
EMBEDDING_MODEL = "BAAI/bge-base-en-v1.5"

# BGE models recommend this exact instruction prefix on queries only
# (not on the documents/passages side) for best retrieval accuracy.
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "

TEST_QUERIES = [
    "I've modified a classical Ashwagandha formula, can I patent it?",
    "Do I need approval before patenting something derived from an Indian biological resource?",
    "What happens if a patent application uses traditional knowledge without proper novelty?",
]

TOP_K = 3


def main():
    model = SentenceTransformer(EMBEDDING_MODEL)
    client = chromadb.PersistentClient(path=str(DB_DIR))
    collection = client.get_collection(COLLECTION_NAME)

    for query in TEST_QUERIES:
        print("=" * 80)
        print(f"QUERY: {query}")
        print("=" * 80)

        prefixed_query = QUERY_INSTRUCTION + query
        query_embedding = model.encode(
            [prefixed_query], normalize_embeddings=True
        ).tolist()
        results = collection.query(query_embeddings=query_embedding, n_results=TOP_K)

        for rank, (doc, meta, dist) in enumerate(
            zip(results["documents"][0], results["metadatas"][0], results["distances"][0]),
            start=1,
        ):
            citation = f"{meta['act_type']}"
            if meta.get("section_number"):
                citation += f", Section {meta['section_number']}"
            if meta.get("section_title"):
                citation += f" ({meta['section_title']})"

            print(f"\n  [{rank}] cosine_distance={dist:.4f}  CITATION: {citation}")
            print(f"      {doc[:300].strip()}...")

        print()


if __name__ == "__main__":
    main()