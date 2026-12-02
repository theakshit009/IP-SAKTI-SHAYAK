"""
Phase 3 - Step 1: Formulation classification flow.

Before answering an IP question, the system first determines which of the
five formulation categories the user's product falls into, since the IP/
regulatory treatment differs completely by category. Each classifying
question below is derived from a specific statutory/regulatory source, not
authored arbitrarily (see the SOURCE comment on each question) — keep these
comments intact, you'll want them for your report's methodology section.

This is a deterministic decision tree, NOT an LLM call — classification
should be debuggable and reproducible, not a black box. The LLM is only
used later, in the RAG generation step, to answer the actual IP question
once the category is known.

NOTE ON FILE NAMING: your existing generation script is
05_answergeneration.py (not 05_generate_answer.py as an earlier draft
assumed). This script is written standalone so it doesn't depend on
Python-importing a module name that starts with a digit (not valid syntax
for a plain `import`). To wire it into your actual pipeline, either:
  (a) copy the `answer_query`-equivalent logic from 05_answergeneration.py
      into build_grounded_query() below, or
  (b) load 05_answergeneration.py dynamically with importlib.util, using
      the pattern shown at the bottom of this file.
"""
from pathlib import Path

from answergeneration import answer_query as answerQuery

# ============================== CLASSIFICATION QUESTIONS ==============================
# Each question isolates ONE distinction between adjacent categories, sourced from
# a specific regulation — not an independently authored judgment call.

QUESTIONS = {
    "q1_classical": {
        "text": (
            "Is this formulation's composition and method of preparation drawn "
            "directly from a recognized classical/authoritative text (e.g., Charaka "
            "Samhita, Sushruta Samhita, or a First-Schedule text under the Drugs & "
            "Cosmetics Act), used WITHOUT modification to ingredients or method?"
        ),
        "source": "Drugs & Cosmetics Act, First Schedule; PS classical-medicine definition",
        "if_yes": "CLASSICAL_GENERIC_MEDICINE",
        "if_no": "q2_food_cosmetic",
    },
    "q2_food_cosmetic": {
        "text": (
            "Is the product marketed as a food supplement, nutraceutical, or "
            "cosmetic — NOT as a therapeutic drug making disease-treatment claims?"
        ),
        "source": "FSSAI Ayurveda-Aahar Regulations",
        "if_yes": "AYURVEDA_AAHAR_NUTRACEUTICAL_COSMETIC",
        "if_no": "q3_phytopharma",
    },
    "q3_phytopharma": {
        "text": (
            "Is the formulation a standardised, chemically/analytically "
            "characterised plant-derived extract or fraction — rather than a "
            "whole-herb classical preparation (churna, kwatha, etc.)?"
        ),
        "source": "CDSCO Phytopharmaceutical Drugs Guidelines, 2018",
        "if_yes": "PHYTOPHARMACEUTICAL",
        "if_no": "q4_new_drug",
    },
    "q4_new_drug": {
        "text": (
            "Does the formulation require NEW clinical safety/efficacy evidence "
            "that is not already established in classical texts — e.g. a "
            "genuinely new composition, new ingredient combination, or new "
            "therapeutic claim?"
        ),
        "source": "Drugs & Cosmetics Rules, Rule 122-E (new drug definition)",
        "if_yes": "NEW_NON_CLASSICAL_DRUG",
        "if_no": "q5_proprietary",
    },
    "q5_proprietary": {
        "text": (
            "Is the formulation marketed under a specific brand name distinct "
            "from its classical/generic name (even if the composition itself "
            "is unmodified)?"
        ),
        "source": "Drugs & Cosmetics Rules, Rule 158-B (patent/proprietary medicine)",
        "if_yes": "PATENT_PROPRIETARY_MEDICINE",
        # Falls back to classical if none of the distinguishing conditions apply —
        # an unmodified, unbranded formulation defaults to classical/generic.
        "if_no": "CLASSICAL_GENERIC_MEDICINE",
    },
}

START_QUESTION = "q1_classical"

# ============================== RETRIEVAL BIAS PER CATEGORY ==============================
# Once a category is known, this text is appended to the user's raw question before
# embedding, to bias retrieval toward the legal provisions most relevant to that
# category. This is simple query expansion — it doesn't change the RAG mechanism
# itself, just gives it a better-aimed query.

CATEGORY_QUERY_HINTS = {
    "CLASSICAL_GENERIC_MEDICINE": (
        " Focus on Section 3(p) patentability bar, traditional knowledge status, "
        "and TKDL prior-art evidence."
    ),
    "PATENT_PROPRIETARY_MEDICINE": (
        " Focus on the limited patentability of an unmodified underlying "
        "formulation marketed under a brand name, and the Section 3(p) "
        "traditional-knowledge bar where applicable. (Note: trademark/brand "
        "protection itself is outside this corpus's current scope — Trade "
        "Marks Act text is not yet ingested.)"
    ),
    "NEW_NON_CLASSICAL_DRUG": (
        " Focus on novelty and inventive-step requirements, and clinical safety/"
        "efficacy evidence needed for patentability."
    ),
    "PHYTOPHARMACEUTICAL": (
        " Focus on the CDSCO phytopharmaceutical regulatory pathway and its "
        "distinct IP posture from classical formulations."
    ),
    "AYURVEDA_AAHAR_NUTRACEUTICAL_COSMETIC": (
        " Focus on FSSAI food/cosmetic regulation rather than drug-law "
        "patentability, and note that drug-specific IP provisions may not apply."
    ),
}

CATEGORY_LABELS = {
    "CLASSICAL_GENERIC_MEDICINE": "Classical / Generic Medicine",
    "PATENT_PROPRIETARY_MEDICINE": "Patent-or-Proprietary Medicine",
    "NEW_NON_CLASSICAL_DRUG": "New / Non-Classical Drug",
    "PHYTOPHARMACEUTICAL": "Phytopharmaceutical",
    "AYURVEDA_AAHAR_NUTRACEUTICAL_COSMETIC": "Ayurveda-Aahar / Nutraceutical / Cosmetic",
}


# ============================== CLASSIFICATION LOGIC ==============================

def classify_from_answers(answers: dict) -> str:
    """
    Walks the decision tree given a dict of {question_id: bool}.
    Programmatic entry point — use this once you have a UI collecting answers
    instead of the interactive CLI below.

    Example:
        classify_from_answers({"q1_classical": False, "q2_food_cosmetic": False,
                                "q3_phytopharma": False, "q4_new_drug": True})
        -> "NEW_NON_CLASSICAL_DRUG"
    """
    if not isinstance(answers, dict):
        raise ValueError("classification_answers must be an object mapping question IDs to booleans")
    current = START_QUESTION
    while current not in CATEGORY_LABELS:
        if current not in answers:
            raise ValueError(f"Missing answer for '{current}' — classification incomplete")
        val = answers[current]
        if not isinstance(val, bool):
            raise ValueError(f"Answer for '{current}' must be a boolean")
        node = QUESTIONS[current]
        current = node["if_yes"] if val else node["if_no"]
    return current


def next_question_or_category(answers: dict) -> dict:
    """
    Walks the decision tree with partial or complete {question_id: bool} answers.
    Returns either the next unanswered question or the resolved category.
    """
    if not isinstance(answers, dict):
        raise ValueError("answers must be an object mapping question IDs to booleans")
    current = START_QUESTION
    while current not in CATEGORY_LABELS:
        if current not in answers:
            return {
                "complete": False,
                "next_question": {
                    "id": current,
                    "text": QUESTIONS[current]["text"],
                },
            }
        val = answers[current]
        if not isinstance(val, bool):
            raise ValueError(f"Answer for '{current}' must be a boolean")
        node = QUESTIONS[current]
        current = node["if_yes"] if val else node["if_no"]
    return {
        "complete": True,
        "category": current,
        "category_label": CATEGORY_LABELS[current],
    }


def classify_interactive() -> tuple[str, dict]:
    """CLI flow: asks each question in sequence, returns (category, answers_given)."""
    answers = {}
    current = START_QUESTION
    while current not in CATEGORY_LABELS:
        node = QUESTIONS[current]
        print(f"\n[{current}] {node['text']}")
        raw = input("  (y/n): ").strip().lower()
        yes = raw in ("y", "yes")
        answers[current] = yes
        current = node["if_yes"] if yes else node["if_no"]
    return current, answers


# ============================== RAG INTEGRATION ==============================

def build_grounded_query(user_question: str, category: str) -> str:
    """
    Combines the user's raw question with the category-specific retrieval
    hint. Feed the RETURNED string into your existing embedding + retrieval
    step (same QUERY_INSTRUCTION prefix pattern as 04/05) instead of the
    raw user_question.
    """
    hint = CATEGORY_QUERY_HINTS.get(category, "")
    return f"{user_question}{hint}"


def run_classification_and_answer(user_question: str, collection, embed_model, genai_client):
    """
    Full flow: classify, build a category-aware query, then call the actual
    answerQuery function (imported at module level from answergeneration.py)
    with the expanded query. Pass in the same collection/embed_model/
    genai_client you already set up in that script's main().
    """
    category, answers = classify_interactive()
    print(f"\n>>> Classified as: {CATEGORY_LABELS[category]}")
    print(f">>> Answers given: {answers}")

    expanded_query = build_grounded_query(user_question, category)
    print(f">>> Expanded query for retrieval: {expanded_query}\n")

    result = answerQuery(expanded_query, collection, embed_model, genai_client)
    return category, result


# ============================== DEMO / TEST ==============================

TEST_SCENARIOS = [
    # (description, expected_category) — use these to sanity-check the tree logic
    ("Unmodified Ashwagandhadi Churna per Charaka Samhita", "CLASSICAL_GENERIC_MEDICINE"),
    ("Branded tablet form of a classical formulation under a company name", "PATENT_PROPRIETARY_MEDICINE"),
    ("A newly combined herbal formula with new clinical trial data", "NEW_NON_CLASSICAL_DRUG"),
    ("A standardized, chemically characterized withanolide extract", "PHYTOPHARMACEUTICAL"),
    ("An herbal wellness capsule sold as a dietary supplement", "AYURVEDA_AAHAR_NUTRACEUTICAL_COSMETIC"),
]


def main():
    import os
    import chromadb
    from google import genai
    from sentence_transformers import SentenceTransformer

    print("=" * 80)
    print("IP-SAKTI Sahayak — Formulation Classification Flow (interactive demo)")
    print("=" * 80)
    user_question = input("\nWhat's your IP question? (e.g. 'Can I patent this?'): ").strip()
    if not user_question:
        user_question = "Can I patent this formulation?"

    # Same setup pattern as 05_answergeneration.main() — reuse those exact
    # constants (EMBEDDING_MODEL, DB_DIR, COLLECTION_NAME) if they live in
    # a shared config; duplicated here for a standalone runnable demo.
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("Set GEMINI_API_KEY in your environment before running this script.")

    db_dir = Path(__file__).parent.parent / "db"
    embed_model = SentenceTransformer("BAAI/bge-base-en-v1.5")
    client = chromadb.PersistentClient(path=str(db_dir))
    collection = client.get_collection("ip_sakti_legal_corpus")
    genai_client = genai.Client(api_key=api_key)

    category, result = run_classification_and_answer(user_question, collection, embed_model, genai_client)

    print("\n" + "=" * 80)
    print(f"CATEGORY: {CATEGORY_LABELS[category]}")
    print("=" * 80)
    if result["abstained"]:
        print(f"\n[ABSTAINED — best_distance={result['best_distance']:.4f}]")
    else:
        print(f"\n[ANSWERED — best_distance={result['best_distance']:.4f}, "
              f"sources_used={result['sources_used']}]")
    print(result["answer"])


if __name__ == "__main__":
    main()