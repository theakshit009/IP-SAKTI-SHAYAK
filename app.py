"""
Phase 3 - Step 2: Flask API wrapping the classification + RAG pipeline.

Loads the embedding model, ChromaDB collection, and Gemini client ONCE at
startup (not per-request) — BGE weight loading is slow enough that doing it
per-request would make every query take several extra seconds for no reason.

Run with:
    export GEMINI_API_KEY=...
    python3 app.py
Then POST to http://localhost:5000/query with JSON body:
    {
        "question": "Can I patent this?",
        "classification_answers": {
            "q1_classical": false,
            "q2_food_cosmetic": false,
            "q3_phytopharma": false,
            "q4_new_drug": false,
            "q5_proprietary": true
        }
    }
"""
import os
import sys
from pathlib import Path

from flask import Flask, jsonify, request
from flask_cors import CORS

import chromadb
from google import genai
from sentence_transformers import SentenceTransformer

# app.py now lives at the project root, but answergeneration.py and
# classification.py still live inside scripts/ — add that folder to the
# import path so a plain `from X import Y` can find them.
sys.path.insert(0, str(Path(__file__).parent / "scripts"))

from answergeneration import answer_query as answerQuery  # scripts/answergeneration.py
from classification import (  # scripts/06_classification.py renamed to classification.py
    CATEGORY_LABELS,
    QUESTIONS,
    build_grounded_query,
    classify_from_answers,
)

app = Flask(__name__)
CORS(app)  # allow requests from your React dev server (localhost:5173/3000)

# ============================== STARTUP: LOAD ONCE ==============================

print("Loading embedding model (this happens once, not per-request)...")
EMBED_MODEL = SentenceTransformer("BAAI/bge-base-en-v1.5")

# app.py is at the project root now, so db/ is a direct child — no need to
# go up any parent directories (unlike the scripts, which needed one .parent
# to escape the scripts/ folder first).
DB_DIR = Path(__file__).parent / "db"
CLIENT = chromadb.PersistentClient(path=str(DB_DIR))
COLLECTION = CLIENT.get_collection("ip_sakti_legal_corpus")

API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise SystemExit("Set GEMINI_API_KEY before starting the server.")
GENAI_CLIENT = genai.Client(api_key=API_KEY)

print("Pipeline ready. Starting Flask server...")


# ============================== ROUTES ==============================

@app.route("/questions", methods=["GET"])
def get_classification_questions():
    """
    Returns the classification question set so the frontend can render the
    form without hardcoding question text on the client side. Only sends
    question id + text — the routing logic (if_yes/if_no/source) stays
    server-side.
    """
    return jsonify({
        qid: {"text": q["text"]} for qid, q in QUESTIONS.items()
    })


@app.route("/query", methods=["POST"])
def query():
    body = request.get_json(force=True) or {}
    question = (body.get("question") or "").strip()
    answers = body.get("classification_answers") or {}

    if not question:
        return jsonify({"error": "question is required"}), 400

    try:
        category = classify_from_answers(answers)
    except ValueError as e:
        return jsonify({"error": f"Incomplete classification: {e}"}), 400

    expanded_query = build_grounded_query(question, category)
    result = answerQuery(expanded_query, COLLECTION, EMBED_MODEL, GENAI_CLIENT)

    return jsonify({
        "category": category,
        "category_label": CATEGORY_LABELS[category],
        "question": question,
        "expanded_query": expanded_query,
        "answer": result["answer"],
        "abstained": result["abstained"],
        "best_distance": result["best_distance"],
        "sources_used": result.get("sources_used", []),
        "citation_problems": result.get("citation_problems", []),
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "collection_count": COLLECTION.count()})


if __name__ == "__main__":
    app.run(debug=True, port=5000)