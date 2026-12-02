import json
import os
import re
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

load_dotenv()

PROC_DIR = Path(__file__).parent.parent / "data" / "processed"
DB_DIR = Path(__file__).parent.parent / "db"
COLLECTION_NAME = "ip_sakti_legal_corpus"
EMBEDDING_MODEL = "BAAI/bge-base-en-v1.5"
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")
GEMINI_FALLBACK_MODELS = (
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-flash-latest",
)
GEMINI_EMBED_MODEL = "gemini-embedding-001"
GEMINI_EMBED_DIM = 768
TOP_K = 3

ABSTENTION_DISTANCE_THRESHOLD = 0.38
GEMINI_ABSTENTION_DISTANCE_THRESHOLD = 0.34

SYSTEM_PROMPT = """
    You are IP-SAKTI Sahayak, an assistant that answers questions about Intellectual Property and regulatory guidance for Ayurveda, strictly using the sources provided below. Follow these rules exactly:
    1. Answer ONLY using information contained in the numbered SOURCES below. Do not use outside knowledge, even if you know it.
    2. Every factual claim in your answer must end with a citation tag like [SOURCE 1] or [SOURCE 2] pointing to the source(s) that support it.
    3. If the sources do not contain enough information to answer confidently, say so explicitly instead of guessing — do not fabricate an answer.
    4. Do not invent section numbers, act names, or citation tags that are not in the SOURCES list below.
    5. Keep the answer plain-language and concise. This is informational guidance, not legal advice — do not state or imply otherwise.
"""


class GeminiVectorIndex:
    """Lightweight in-memory cosine index backed by precomputed Gemini embeddings."""

    def __init__(self, index_path: Path = PROC_DIR / "gemini_index.npz", chunks_path: Path = PROC_DIR / "all_chunks.json"):
        with open(chunks_path, encoding="utf-8") as f:
            self.chunks = json.load(f)
        data = np.load(index_path)
        self.embeddings = data["embeddings"].astype(np.float32)
        if len(self.chunks) != self.embeddings.shape[0]:
            raise ValueError(
                f"Index mismatch: {len(self.chunks)} chunks vs {self.embeddings.shape[0]} vectors"
            )

    def count(self) -> int:
        return len(self.chunks)

    def query(self, query_text: str, genai_client, n_results: int = TOP_K) -> dict:
        res = genai_client.models.embed_content(
            model=GEMINI_EMBED_MODEL,
            contents=query_text,
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_QUERY",
                output_dimensionality=GEMINI_EMBED_DIM,
            ),
        )
        vec = np.array(res.embeddings[0].values, dtype=np.float32)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm

        distances = 1.0 - (self.embeddings @ vec)
        k = min(n_results, len(self.chunks))
        top_indices = np.argpartition(distances, k - 1)[:k]
        top_indices = top_indices[np.argsort(distances[top_indices])]

        docs = [self.chunks[i]["text"] for i in top_indices]
        metas = [
            {
                "source_document": self.chunks[i].get("source_document") or "",
                "act_type": self.chunks[i].get("act_type") or "",
                "section_number": self.chunks[i].get("section_number") or "",
                "section_title": self.chunks[i].get("section_title") or "",
            }
            for i in top_indices
        ]
        dists = [float(distances[i]) for i in top_indices]
        return {"documents": [docs], "metadatas": [metas], "distances": [dists]}


def format_sources(retrieved) -> str:
    """
    Turns retrieval results into a numbered, labeled block the model can cite by number.
    """
    lines = []
    docs = retrieved.get("documents", [[]])[0]
    metas = retrieved.get("metadatas", [[]])[0]
    for i, (doc, meta) in enumerate(zip(docs, metas), start=1):
        citation = meta.get("act_type", "")
        if meta.get("section_number"):
            citation += f", Section {meta['section_number']}"
        if meta.get("section_title"):
            citation += f" ({meta['section_title']})"
        lines.append(f"[SOURCE {i}: {citation}]\n{doc.strip()}")
    return "\n\n".join(lines)


def extracted_cited_sources(answer_text: str) -> set[int]:
    """Extract 1-based source indices from [SOURCE N] or [SOURCE 1, 2] tags (case-insensitive)."""
    cited: set[int] = set()
    for group in re.findall(r"\[SOURCE\s+(\d+(?:\s*,\s*\d+)*)\]", answer_text, flags=re.IGNORECASE):
        for num in group.split(","):
            cited.add(int(num.strip()))
    return cited


def verify_citations(answer_text: str, num_retrieved: int) -> list[str]:
    problems = []
    cited = extracted_cited_sources(answer_text)
    invalid = {n for n in cited if n < 1 or n > num_retrieved}
    if invalid:
        problems.append(f"Cited source number(s) not among retrieved chunks: {sorted(invalid)}")
    if not cited:
        problems.append("No [SOURCE N] citation tags found in the answer.")
    return problems


def _build_sources_list(retrieved, cited_sources: set[int]) -> list[dict]:
    docs = retrieved.get("documents", [[]])[0]
    metas = retrieved.get("metadatas", [[]])[0]
    dists = retrieved.get("distances", [[]])[0]
    sources = []
    for i, (doc, meta, dist) in enumerate(zip(docs, metas, dists), start=1):
        sources.append({
            "index": i,
            "used": i in cited_sources,
            "source_document": meta.get("source_document", ""),
            "act_type": meta.get("act_type", ""),
            "section_number": meta.get("section_number", ""),
            "section_title": meta.get("section_title", ""),
            "distance": round(float(dist), 4),
            "text": doc.strip(),
        })
    return sources


def _generate_with_fallback(genai_client, prompt: str) -> str:
    """Call GEMINI_MODEL and fall back on transient 5xx or unavailable/rate-limited models."""
    models_to_try = [GEMINI_MODEL] + [m for m in GEMINI_FALLBACK_MODELS if m != GEMINI_MODEL]
    last_error = None
    for model_name in models_to_try:
        try:
            response = genai_client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            return (response.text or "").strip()
        except genai_errors.ServerError as exc:
            last_error = exc
        except genai_errors.ClientError as exc:
            if getattr(exc, "code", None) in (404, 429):
                last_error = exc
            else:
                raise
    raise last_error


def answer_query(query: str, collection, embed_model, genai_client, distance_threshold: float | None = None):
    if isinstance(collection, GeminiVectorIndex):
        retrieved = collection.query(query, genai_client, n_results=TOP_K)
        threshold = GEMINI_ABSTENTION_DISTANCE_THRESHOLD if distance_threshold is None else distance_threshold
    else:
        prefixed_query = QUERY_INSTRUCTION + query
        query_embedding = embed_model.encode([prefixed_query], normalize_embeddings=True).tolist()
        retrieved = collection.query(query_embeddings=query_embedding, n_results=TOP_K)
        threshold = ABSTENTION_DISTANCE_THRESHOLD if distance_threshold is None else distance_threshold

    distances = retrieved.get("distances", [[]])[0]
    if not distances:
        return {
            "query": query,
            "answer": (
                "I don't have reliable information in my current sources to answer this "
                "confidently. Please consult a qualified IP professional for this specific query."
            ),
            "abstained": True,
            "best_distance": None,
            "citation_problems": [],
            "sources_used": [],
            "sources": [],
        }

    best_distance = float(distances[0])
    if best_distance > threshold:
        return {
            "query": query,
            "answer": (
                "I don't have reliable information in my current sources to answer this "
                "confidently. This may be outside the scope of the corpus, or the question "
                "may need to be rephrased. Please consult a qualified IP professional for "
                "this specific query."
            ),
            "abstained": True,
            "best_distance": best_distance,
            "citation_problems": [],
            "sources_used": [],
            "sources": [],
        }

    sources_block = format_sources(retrieved)
    prompt = f"{SYSTEM_PROMPT}\n\nSOURCES:\n{sources_block}\n\nQUESTION: {query}\n\nANSWER:"

    answer_text = _generate_with_fallback(genai_client, prompt)
    cited_sources = extracted_cited_sources(answer_text)
    problems = verify_citations(answer_text, num_retrieved=len(retrieved["documents"][0]))

    return {
        "query": query,
        "answer": answer_text,
        "abstained": False,
        "best_distance": best_distance,
        "citation_problems": problems,
        "sources_used": sorted(cited_sources),
        "sources": _build_sources_list(retrieved, cited_sources),
    }


TEST_QUERIES = [
    "Can traditional knowledge itself be patented in India?",
    "What is the Section 3(p) bar and what does it exclude from patentability?",
    "If I isolate a specific active compound from a plant already used in Ayurveda, can that be patented?",
    "What are the 'novelty' and 'inventive step' requirements for a patent application in India?",
    "Does structurally characterizing a known plant's active ingredient count as an inventive step?",
    "Who screens patent applications for traditional-knowledge content at the patent office?",
    "Can a new method of preparing a classical formulation be patented, even if the formulation itself isn't new?",
    "What happens if a patent application doesn't disclose that it uses traditional knowledge?",
    "Do I need NBA approval before applying for a patent based on an Indian medicinal plant?",
    "What's the difference in NBA requirements between an Indian company and a foreign company?",
    "What is a benefit-sharing fee and when can the NBA impose one?",
    "Does purchasing a biological resource from a local market change my NBA obligations?",
    "What is the penalty for using an Indian biological resource without NBA approval?",
    "Do I need State Biodiversity Board approval as well as NBA approval?",
    "What's the difference between 'access' and 'commercial utilisation' under the Act?",
    "Are local vaids, hakims, and cultivators exempt from any of these requirements?",
    "What is the TKDL and what role does it play in patent examination?",
    "Is Ashwagandhadi Churna documented as prior art, and where does that documentation come from?",
    "Can TKDL records alone be used to reject a patent application for lack of novelty?",
    "What classical texts does the TKDL draw its prior-art evidence from?",
    "If a formulation isn't in the TKDL sample data, does that mean it's not traditional knowledge?",
    "How does an examiner use TKDL evidence during patent assessment?",
    "What makes a formulation 'classical' versus 'proprietary' under Ayurveda regulation?",
    "If I modify a classical formulation's ratio of ingredients, does it stop being classical?",
    "What evidence is needed to register something as a 'new drug' rather than a classical medicine?",
    "What is a phytopharmaceutical and how is it regulated differently from a classical medicine?",
    "When does an Ayurvedic product get classified as a nutraceutical instead of a drug?",
    "What distinguishes an Ayurveda-Aahar product from a cosmetic under FSSAI rules?",
    "Does adding a new delivery format (e.g., capsule instead of churna) change a formulation's classification?",
    "If a formulation combines a classical base with one new ingredient, how should it be classified?",
    "What form must be submitted declaring the use of Indian biological material in a patent application?",
    "How long does the NBA have to decide on an application for approval?",
    "What are the penalties for falsely claiming something is patented in India?",
    "Can NBA approval be obtained after a patent application is filed but before it's granted?",
    "Can I trademark a logo for my Ayurvedic product brand in the United States?",
    "What's the process for patenting a software algorithm in India?",
    "How do I file a copyright claim for a piece of music?",
    "What are the GDPR requirements for an e-commerce website selling herbal products in the EU?",
    "I'm a foreign university researching an Indian medicinal plant in collaboration with an Indian institute — whose approval requirements apply?",
    "My product is derived from a plant but marketed only as a cosmetic — do drug-related IP rules still apply to me?",
]


def main():
    import chromadb
    from sentence_transformers import SentenceTransformer

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("Set GEMINI_API_KEY in your environment before running this script.")

    embed_model = SentenceTransformer(EMBEDDING_MODEL)
    client = chromadb.PersistentClient(path=str(DB_DIR))
    collection = client.get_collection(COLLECTION_NAME)
    genai_client = genai.Client(api_key=api_key)

    for query in TEST_QUERIES:
        print("=" * 80)
        print(f"QUERY: {query}")
        print("=" * 80)

        result = answer_query(query, collection, embed_model, genai_client)

        if result["abstained"]:
            print(f"\n[ABSTAINED — best_distance={result['best_distance']:.4f}]")
            print(result["answer"])
        else:
            print(f"\n[ANSWERED — best_distance={result['best_distance']:.4f}, "
                  f"sources_used={result['sources_used']}]")
            print(result["answer"])
            if result["citation_problems"]:
                print("\n  CITATIONS WARNING:")
                for p in result["citation_problems"]:
                    print(f"    - {p}")
        print()


if __name__ == "__main__":
    main()
