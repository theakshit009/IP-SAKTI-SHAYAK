import os 
import re
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer
from google import genai
from dotenv import load_dotenv

load_dotenv() 

DB_DIR = Path(__file__).parent.parent / "db"
COLLECTION_NAME = "ip_sakti_legal_corpus"
EMBEDDING_MODEL = "BAAI/bge-base-en-v1.5"
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "
GEMINI_MODEL = "gemini-3.6-flash"
TOP_K = 3

ABSTENTION_DISTANCE_THRESHOLD = 0.38

SYSTEM_PROMPT = """
    You are IP-SAKTI Sahayak, an assistant that answers questions about Intellectual Property and regulatory guidance for Ayurveda, strictly using the sources provided below. Follow these rules exactly:
    1. Answer ONLY using information contained in the numbered SOURCES below. Do not use outside knowledge, even if you know it.
    2. Every factual claim in your answer must end with a citation tag like [SOURCE 1] or [SOURCE 2] pointing to the source(s) that support it.
    3. If the sources do not contain enough information to answer confidently, say so explicitly instead of guessing — do not fabricate an answer.
    4. Do not invent section numbers, act names, or citation tags that are not in the SOURCES list below.
    5. Keep the answer plain-language and concise. This is informational guidance, not legal advice — do not state or imply otherwise.
"""

def format_sources(retrieved) -> str:
    """
    Turns retrieval results into a numbered, labeled block the model can cite by number.
    """
    lines = []
    for i, (doc, meta) in enumerate(zip(retrieved["documents"][0], retrieved["metadatas"][0]), start=1):
        citiation = meta.get("act_type", "")
        if meta.get("section_numbr"):
            citiation += f", Section {meta['section_number']}"
        if meta.get("section_title"):
            citiation += f" ({meta['section_title']})"
        lines.append(f"[Source {i}: {citiation}]\n{doc.strip()}")
    return "\n\n".join(lines)

def extracted_cited_sources(answer_text: str) -> set[int]:
    return {int(n) for n in re.findall(r"\[SOURCE (\d+)\]", answer_text)}

def verify_citations(answer_text: str, num_retrieved: int) -> list[str]:
    problems = []
    cited = extracted_cited_sources(answer_text)
    invalid = {n for n in cited if n < 1 or n > num_retrieved}
    if invalid:
        problems.append(f"Cited source number(s) not among retrieved chunks: {sorted(invalid)}")
    if not cited:
        problems.append("No [SOURCE N] citiation tags found in the answer.")
    return problems

def answer_query(query: str, collection, embed_model, genai_client):
    prefixed_query = QUERY_INSTRUCTION + query
    query_embedding = embed_model.encode([prefixed_query], normalize_embeddings=True).tolist()
    retrieved = collection.query(query_embeddings=query_embedding, n_results=TOP_K)
 
    best_distance = retrieved["distances"][0][0]
    if best_distance > ABSTENTION_DISTANCE_THRESHOLD:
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
        }
 
    sources_block = format_sources(retrieved)
    prompt = f"{SYSTEM_PROMPT}\n\nSOURCES:\n{sources_block}\n\nQUESTION: {query}\n\nANSWER:"
 
    response = genai_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
    )
    answer_text = response.text
 
    problems = verify_citations(answer_text, num_retrieved=len(retrieved["documents"][0]))
 
    return {
        "query": query,
        "answer": answer_text,
        "abstained": False,
        "best_distance": best_distance,
        "citation_problems": problems,
        "sources_used": sorted(extracted_cited_sources(answer_text)),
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
                print("\n  ⚠ CITATION PROBLEMS:")
                for p in result["citation_problems"]:
                    print(f"    - {p}")
        print()
 
 
if __name__ == "__main__":
    main()
 

