# IP-SAKTI Sahayak — Phase 2 Scaffold (Data Preprocessing, Chunking, Vector DB)

Group No. 57 — Akshit Kumar, Abhay Chauhan, Aryan Tyagi
Guide: Ms. Jyoti Sharma

This covers Phase 2 of the project timeline: **data preprocessing,
intelligent chunking of legal texts, and vector database setup.**

## Folder structure

```
IP-SAKTI/
├── data/
│   ├── raw/            <- your source PDFs + TKDL JSON go here
│   └── processed/      <- generated: extracted pages, chunks, manifest
├── db/                 <- generated: persistent ChromaDB storage
├── scripts/
│   ├── 01_load_documents.py       - extracts text from PDFs + loads TKDL JSON
│   ├── 02_chunk_by_section.py     - chunks each doc by legal section, attaches citations
│   ├── 03_build_vector_db.py      - embeds chunks, stores in ChromaDB (needs internet once)
│   ├── 03b_offline_retrieval_check.py  - TF-IDF sanity check, no internet needed
│   └── 04_test_retrieval.py       - real embedding-based retrieval test
└── requirements.txt
```

## How to run (on your Ubuntu machine)

```bash
cd IP-SAKTI
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

python3 scripts/01_load_documents.py
python3 scripts/02_chunk_by_section.py
python3 scripts/03_build_vector_db.py     # downloads all-MiniLM-L6-v2 the first time
python3 scripts/04_test_retrieval.py
```

If you just want to sanity-check the chunking/citation logic without
installing anything extra (already covered by `scikit-learn` if you have
it), you can run:

```bash
python3 scripts/03b_offline_retrieval_check.py
```

## What's already been verified

Steps 1 and 2 have been run and checked against your real documents:

- **Patents Act, 1970** → 154 section-based chunks (72 pages extracted)
- **Biological Diversity Act, 2002** → 56 section-based chunks (25 pages)
- **CGPDTM TK/Biological Material Guidelines** → 13 paragraph-based chunks (5 pages)
- **TKDL sample records** → 15 record-based chunks

Every chunk carries citation metadata: `source_document`, `act_type`,
`section_number`, `section_title` — this is what lets the eventual
system say "Section 3(p), Patents Act, 1970" instead of a vague page
number.

A TF-IDF-based retrieval sanity check (see `03b_offline_retrieval_check.py`
output) confirmed the pipeline correctly retrieves:
- The exact Ashwagandhadi Churna TKDL record for an Ashwagandha-patent query
- Relevant Biological Diversity Act sections for a bioresource-approval query
- Relevant CGPDTM guideline sections for a traditional-knowledge-novelty query

Steps 3 and 4 (real embeddings + ChromaDB) are written and ready to run,
but require internet access to download the `all-MiniLM-L6-v2` embedding
model the first time — run them on your own machine.

## Notes for your Phase 2 report / evaluation

- Chunking uses two patterns: a strict `"Section. Title.—"` regex for
  formal Acts, and a fallback plain-numbered-paragraph regex for
  guideline-style documents that don't follow that convention. This
  keeps citation accuracy high across different document formats
  instead of forcing one fixed-size chunking rule on everything.
- TKDL data currently uses the 15-record sample set provided — note this
  explicitly in your documentation as a stand-in for the real TKDL
  database, which is not publicly downloadable (only accessible to
  patent examiners under NDA). This is consistent with how your other
  project (competency-mapping PS) already planned to mock iGOT Karmayogi.
