# IP-SAKTI Sahayak

Group No. 57 — Akshit Kumar, Abhay Chauhan, Aryan Tyagi  
Guide: Ms. Jyoti Sharma  
KIET Group of Institutions

**IP-SAKTI Sahayak** is a grounded Retrieval-Augmented Generation (RAG) assistant for Indian Ayurvedic Intellectual Property and biodiversity compliance. It combines a deterministic 5-category formulation classifier, section-indexed retrieval over Indian statutory texts and TKDL prior-art samples, citation verification, and a ChatGPT-style React interface.

> **Disclaimer:** This tool provides informational guidance only and does not constitute legal advice. Consult a qualified IP professional for your specific case.

---

## Architecture & Pipeline

1. **Ingestion & Section-Aware Chunking** (`scripts/01_load_documents.py`, `scripts/02_chunk_by_section.py`)
   * Extracts text from statutory PDFs and TKDL JSON records into `data/processed/`.
   * Uses `"Section. Title.—"` regex boundaries for formal Acts and numbered-paragraph fallback for guidelines, preserving citation metadata (`source_document`, `act_type`, `section_number`, `section_title`).
2. **Vector Store** (`scripts/03_build_vector_db.py`, `db/`)
   * Embeds **273 chunks** using `BAAI/bge-base-en-v1.5` and stores them in a persistent ChromaDB collection (`ip_sakti_legal_corpus`, cosine distance):
     * **Patents Act, 1970** — 173 chunks (72 pages)
     * **Biological Diversity Act, 2002** — 70 chunks (25 pages)
     * **CGPDTM Guidelines (Traditional Knowledge & Biological Material)** — 15 chunks (5 pages)
     * **TKDL Sample Records** — 15 record-based chunks
3. **Deterministic Formulation Classifier** (`scripts/classification.py`)
   * Routes formulations through up to five Yes/No regulatory questions into one of five categories (`CLASSICAL_GENERIC_MEDICINE`, `PATENT_PROPRIETARY_MEDICINE`, `NEW_NON_CLASSICAL_DRUG`, `PHYTOPHARMACEUTICAL`, `AYURVEDA_AAHAR_NUTRACEUTICAL_COSMETIC`) and attaches category-specific retrieval hints.
4. **Grounded RAG & Citation Verification** (`scripts/answergeneration.py`)
   * Retrieves the top 3 passages (`TOP_K = 3`) using the BGE query instruction prefix.
   * Abstains automatically when the best cosine distance exceeds `0.38` (`ABSTENTION_DISTANCE_THRESHOLD`).
   * Generates responses with Gemini (`GEMINI_MODEL`, defaulting to `gemini-3.6-flash` with automatic failover across `gemini-3.5-flash`, `gemini-3.8-flash`, `gemini-3.7-flash`, and `gemini-flash-latest`) and verifies every `[SOURCE N]` tag against retrieved chunks.
5. **Flask API & React Frontend** (`app.py`, `Frontend/`)
   * Flask loads the embedding model, ChromaDB collection, and Gemini client once at startup, serves the API, and hosts the built `Frontend/dist` bundle.
   * React + Vite + Tailwind CSS v4 frontend provides a ChatGPT-style chat workspace (`localStorage` session history, opt-in in-chat formulation classification, markdown rendering, clickable inline source chips, and expandable retrieved passages) alongside an overview landing page.

---

## Folder Structure

```text
IP-SAKTI/
├── app.py                              # Flask API server + static frontend host
├── requirements.txt                    # Python dependencies
├── data/
│   ├── raw/                            # Source PDFs + tkdl_sample.json
│   └── processed/                      # Extracted pages, all_chunks.json, load_manifest.json
├── db/                                 # Persistent ChromaDB storage (ip_sakti_legal_corpus)
├── scripts/
│   ├── 01_load_documents.py            # Extracts text from PDFs + loads TKDL JSON
│   ├── 02_chunk_by_section.py          # Chunks docs by section/paragraph, attaches citations
│   ├── 03_build_vector_db.py           # Embeds chunks with BGE and persists to ChromaDB
│   ├── 04_test_retrieval.py            # Retrieval sanity check
│   ├── classification.py               # 5-category deterministic classifier + CLI demo
│   └── answergeneration.py             # Grounded RAG, abstention, citation check, TEST_QUERIES
└── Frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js                  # Dev proxy (/api -> http://127.0.0.1:5000)
    └── src/
        ├── App.jsx
        ├── index.css
        ├── api/client.js               # API wrapper (/api/health, /api/classify, /api/query)
        └── components/
            ├── ChatWorkspace.jsx       # ChatGPT-style UI, sidebar, opt-in classifier, sources
            ├── MarkdownMessage.jsx     # Markdown & clickable [SOURCE N] chip renderer
            ├── Landing.jsx             # Project overview page
            └── Navbar.jsx              # Overview header + backend status indicator
```

---

## Setup

### 1. Python Backend

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt            # lightweight runtime (Gemini embeddings + numpy, ~97 MB RAM)
# Optional for rebuilding PDFs/ChromaDB or running local BGE mode:
# pip install -r requirements-local.txt
```

Create a `.env` file in the project root with your Gemini API key:

```env
GEMINI_API_KEY=your_api_key_here
# Optional overrides:
# RETRIEVAL_MODE=gemini          # "gemini" (default, low RAM) or "local" (BGE + ChromaDB)
# GEMINI_MODEL=gemini-3.6-flash
# PORT=5000
# FLASK_DEBUG=false
```

### 2. Frontend Build

```bash
cd Frontend
npm install
npm run build
cd ..
```

---

## Running the App

### Single-Server Mode (API + Built UI)

Serves both the REST API and the built React app at `http://localhost:5000`:

```bash
./venv/bin/python app.py
```

### Development Mode (Hot Reload)

Run Flask in one terminal and the Vite dev server (proxying `/api/*` to port `5000`) in another:

```bash
# Terminal 1
./venv/bin/python app.py

# Terminal 2
cd Frontend && npm run dev
```

Open `http://localhost:5173`.

---

## API Endpoints

All endpoints are available under both `/api/*` and root paths:

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Server status and indexed ChromaDB vector count |
| `GET` | `/api/questions` | Classification question IDs and prompt text |
| `POST` | `/api/classify` | Step-by-step or complete decision-tree evaluation (`{"answers": {...}}`) |
| `POST` | `/api/query` | Grounded RAG query (`{"question": "...", "classification_answers": {...}}` or optional `"category"` / uncategorized) |

---

## Rebuilding the Vector Index (Optional)

The repository already includes `data/processed/` and `db/`. To re-extract and re-embed from `data/raw/`:

```bash
./venv/bin/python scripts/01_load_documents.py
./venv/bin/python scripts/02_chunk_by_section.py
./venv/bin/python scripts/03_build_vector_db.py
./venv/bin/python scripts/04_test_retrieval.py
```

---

## Scope & Known Limitations

* **TKDL Sample Data:** Uses a 15-record sample (`data/raw/tkdl_sample.json`) as a stand-in for the full Traditional Knowledge Digital Library, which is restricted to patent examiners under NDA.
* **Current Corpus Coverage:** Patents Act 1970, Biological Diversity Act 2002, CGPDTM TK/Biological Material Guidelines, and TKDL sample records.
* **Planned Extensions:** Trade Marks Act, FSSAI Ayurveda-Aahar Regulations, CDSCO Phytopharmaceutical Guidelines, Drugs & Cosmetics Act/Rules, international regimes (TRIPS, Nagoya, WIPO GRATK, PCT, Madrid), Bhashini multilingual support, and knowledge-graph reasoning.
