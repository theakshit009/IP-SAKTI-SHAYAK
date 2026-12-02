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
import importlib.util
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

import chromadb
from google import genai
from google.genai import errors as genai_errors
from sentence_transformers import SentenceTransformer

load_dotenv()

# app.py now lives at the project root, but answergeneration.py and
# classification.py still live inside scripts/ — add that folder to the
# import path so a plain `from X import Y` can find them.
sys.path.insert(0, str(Path(__file__).parent / "scripts"))

from answergeneration import (  # scripts/answergeneration.py
    COLLECTION_NAME,
    DB_DIR,
    EMBEDDING_MODEL,
    answer_query as answerQuery,
)
from classification import (  # scripts/06_classification.py renamed to classification.py
    CATEGORY_LABELS,
    QUESTIONS,
    build_grounded_query,
    classify_from_answers,
    next_question_or_category,
)

FRONTEND_DIST = Path(__file__).parent / "Frontend" / "dist"
app = Flask(__name__, static_folder=None)

allowed_origins_raw = os.environ.get("ALLOWED_ORIGINS", "*").strip()
allowed_origins = (
    "*"
    if allowed_origins_raw == "*"
    else [o.strip() for o in allowed_origins_raw.split(",") if o.strip()]
)
CORS(app, origins=allowed_origins)

# ============================== STARTUP: LOAD ONCE ==============================

print("Loading embedding model (this happens once, not per-request)...")
EMBED_MODEL = SentenceTransformer(EMBEDDING_MODEL)

CLIENT = chromadb.PersistentClient(path=str(DB_DIR))
try:
    COLLECTION = CLIENT.get_collection(COLLECTION_NAME)
except Exception:
    print(f"Collection '{COLLECTION_NAME}' not found — building vector DB from processed chunks...")
    build_script = Path(__file__).parent / "scripts" / "03_build_vector_db.py"
    spec = importlib.util.spec_from_file_location("build_vector_db", build_script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.main()
    CLIENT = chromadb.PersistentClient(path=str(DB_DIR))
    COLLECTION = CLIENT.get_collection(COLLECTION_NAME)

API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise SystemExit("Set GEMINI_API_KEY before starting the server.")
GENAI_CLIENT = genai.Client(api_key=API_KEY)

print("Pipeline ready. Starting Flask server...")


# ============================== ROUTES ==============================

@app.route("/questions", methods=["GET"])
@app.route("/api/questions", methods=["GET"])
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


@app.route("/classify", methods=["POST"])
@app.route("/api/classify", methods=["POST"])
def classify():
    """
    Server-side step-by-step or complete classification endpoint.
    Accepts {"answers": {qid: bool, ...}} and returns either the next
    question to ask or the resolved formulation category.
    """
    body = request.get_json(force=True, silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "Invalid JSON request body"}), 400

    answers = body.get("answers", {})
    try:
        return jsonify(next_question_or_category(answers))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/query", methods=["POST"])
@app.route("/api/query", methods=["POST"])
def query():
    body = request.get_json(force=True, silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "Invalid JSON request body"}), 400

    raw_question = body.get("question")
    question = raw_question.strip() if isinstance(raw_question, str) else ""
    category = body.get("category")
    answers = body.get("classification_answers")

    if not question:
        return jsonify({"error": "question is required"}), 400

    if category is not None:
        if not isinstance(category, str) or category not in CATEGORY_LABELS:
            return jsonify({"error": f"Unknown category: {category}"}), 400
        category_label = CATEGORY_LABELS[category]
    elif answers is not None and answers != {}:
        try:
            category = classify_from_answers(answers)
        except ValueError as e:
            return jsonify({"error": f"Incomplete classification: {e}"}), 400
        category_label = CATEGORY_LABELS[category]
    else:
        category = None
        category_label = "General (All Corpus)"

    expanded_query = build_grounded_query(question, category) if category else question
    try:
        result = answerQuery(expanded_query, COLLECTION, EMBED_MODEL, GENAI_CLIENT)
    except genai_errors.APIError as e:
        return jsonify({"error": f"Upstream LLM service error: {e}"}), 503
    except Exception as e:
        return jsonify({"error": f"Query processing failed: {e}"}), 500

    return jsonify({
        "category": category,
        "category_label": category_label,
        "question": question,
        "expanded_query": expanded_query,
        "answer": result["answer"],
        "abstained": result["abstained"],
        "best_distance": result["best_distance"],
        "sources_used": result.get("sources_used", []),
        "sources": result.get("sources", []),
        "citation_problems": result.get("citation_problems", []),
    })


@app.route("/health", methods=["GET"])
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "collection_count": COLLECTION.count()})


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    if path.startswith("api/"):
        return jsonify({"error": "Not found"}), 404
    dist_root = FRONTEND_DIST.resolve()
    if dist_root.is_dir():
        if path:
            candidate = (dist_root / path).resolve()
            if candidate.is_relative_to(dist_root) and candidate.is_file():
                return send_from_directory(dist_root, path)
        index_file = dist_root / "index.html"
        if index_file.is_file():
            return send_from_directory(dist_root, "index.html")
    return jsonify({
        "message": "IP-SAKTI Sahayak API is running. Run 'cd Frontend && npm run build' to serve the web UI."
    }), 200


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "").lower() in ("1", "true", "yes")
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=debug_mode, use_reloader=False, port=port)