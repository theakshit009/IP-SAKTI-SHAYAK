"""
Phase 2 - Step 2: Chunk each legal document by its actual section
boundaries (not fixed character windows), and attach citation metadata
to every chunk: source_document, section_number, section_title, act_type.

This is what lets the RAG system later say "Section 3(p), Patents Act,
1970" instead of a vague page reference.
"""
import json
import re
from pathlib import Path

PROC_DIR = Path(__file__).parent.parent / "data" / "processed"

# Matches things like "3. What are not inventions.—" or "11B. Request for examination.—"
# Used for formal Acts (Patents Act, Biological Diversity Act).
SECTION_PATTERN = re.compile(
    r"\n(?:\d{1,2}\[)?(\d{1,3}[A-Z]{0,2})\.\s*([\s\S]{3,150}?)\.—",
    re.MULTILINE,
)

# Matches plain numbered guidance paragraphs like "\n7. It should be ensured..."
# Used as fallback for guideline-style documents (e.g. CGPDTM TK guidelines)
# that don't follow the Act's "Section. Title.—" convention.
PARAGRAPH_PATTERN = re.compile(
    r"\n(\d{1,3})\.\s*(?=[A-Z])",
    re.MULTILINE,
)

MAX_CHUNK_CHARS = 3000  # split any single oversized section further
MIN_MATCHES_FOR_SECTION_MODE = 5  # below this, treat as guideline-style doc


def _chunk_by_matches(full_text, matches, act_type, source_document, has_titles: bool):
    chunks = []
    # capture any preamble text before the first numbered item as its own chunk
    if matches and matches[0].start() > 100:
        preamble = full_text[:matches[0].start()].strip()
        if len(preamble) > 50:
            chunks.append({
                "chunk_id": f"{source_document}_preamble",
                "source_document": source_document,
                "act_type": act_type,
                "section_number": None,
                "section_title": "Preamble",
                "text": preamble,
            })

    for idx, m in enumerate(matches):
        section_number = m.group(1)
        section_title = m.group(2).strip() if has_titles else None
        start = m.start() + 1  # skip leading \n
        end = matches[idx + 1].start() + 1 if idx + 1 < len(matches) else len(full_text)
        section_text = full_text[start:end].strip()

        # Split oversized sections into sub-chunks, keeping the same citation metadata
        if len(section_text) > MAX_CHUNK_CHARS:
            sub_parts = [
                section_text[i:i + MAX_CHUNK_CHARS]
                for i in range(0, len(section_text), MAX_CHUNK_CHARS)
            ]
            for sub_i, sub_text in enumerate(sub_parts):
                chunks.append({
                    "chunk_id": f"{source_document}_para_{section_number}_part{sub_i}",
                    "source_document": source_document,
                    "act_type": act_type,
                    "section_number": section_number,
                    "section_title": section_title,
                    "text": sub_text,
                })
        else:
            chunks.append({
                "chunk_id": f"{source_document}_para_{section_number}",
                "source_document": source_document,
                "act_type": act_type,
                "section_number": section_number,
                "section_title": section_title,
                "text": section_text,
            })

    return chunks


def chunk_document(full_text: str, act_type: str, source_document: str):
    """Try the formal 'Section. Title.—' pattern first (real Acts). If that
    yields too few matches, fall back to plain numbered-paragraph mode
    (guideline-style documents). If both fail, fall back to blank-line
    paragraph splitting so nothing is silently dropped."""
    section_matches = list(SECTION_PATTERN.finditer(full_text))
    if len(section_matches) >= MIN_MATCHES_FOR_SECTION_MODE:
        return _chunk_by_matches(full_text, section_matches, act_type, source_document, has_titles=True)

    para_matches = list(PARAGRAPH_PATTERN.finditer(full_text))
    if len(para_matches) >= 3:
        return _chunk_by_matches(full_text, para_matches, act_type, source_document, has_titles=False)

    # last-resort fallback: split on blank lines
    chunks = []
    for i, para in enumerate(full_text.split("\n\n")):
        para = para.strip()
        if len(para) < 50:
            continue
        chunks.append({
            "chunk_id": f"{source_document}_blankpara_{i}",
            "source_document": source_document,
            "act_type": act_type,
            "section_number": None,
            "section_title": None,
            "text": para,
        })
    return chunks


def tkdl_records_to_chunks(records):
    """Each TKDL record becomes one retrievable chunk with a readable text
    representation plus the original structured fields kept as metadata."""
    chunks = []
    for r in records:
        ingredients_str = ", ".join(
            f"{ing['local_name']} ({ing['botanical_name']}, {ing['part_used']})"
            for ing in r.get("ingredients", [])
        )
        text = (
            f"Formulation: {r['formulation_name']} (TKDL ID: {r['tkdl_id']})\n"
            f"System of medicine: {r['system_of_medicine']}\n"
            f"Classical reference: {r['classical_reference']['book_name']}, "
            f"{r['classical_reference']['chapter']}\n"
            f"Ingredients: {ingredients_str}\n"
            f"Therapeutic indications: {', '.join(r['therapeutic_indications'])}\n"
            f"IPC codes: {', '.join(r['ipc_codes'])}\n"
            f"Preparation: {r['preparation_details']}"
        )
        chunks.append({
            "chunk_id": f"tkdl_{r['tkdl_id'].replace('/', '_')}",
            "source_document": "TKDL Sample Records",
            "act_type": "TKDL Prior-Art Record",
            "section_number": r["tkdl_id"],
            "section_title": r["formulation_name"],
            "text": text,
        })
    return chunks


DOCUMENTS = {
    "patents_act_1970": "Patents Act, 1970",
    "biological_diversity_act_2002": "Biological Diversity Act, 2002",
    "tk_guidelines_cgpdtm": "CGPDTM Guidelines - Traditional Knowledge & Biological Material",
}


def main():
    all_chunks = []
 
    for doc_id, act_type in DOCUMENTS.items():
        with open(PROC_DIR / f"{doc_id}_pages.json", encoding="utf-8") as f:
            pages = json.load(f)
        full_text = "\n".join(p["text"] for p in pages)
        chunks = chunk_document(full_text, act_type, doc_id)
        print(f"[OK] {doc_id}: {len(chunks)} section-based chunks")
        all_chunks.extend(chunks)
 
    with open(PROC_DIR / "tkdl_sample_loaded.json", encoding="utf-8") as f:
        tkdl_records = json.load(f)
    tkdl_chunks = tkdl_records_to_chunks(tkdl_records)
    print(f"[OK] tkdl_sample: {len(tkdl_chunks)} record-based chunks")
    all_chunks.extend(tkdl_chunks)
 
    # Safety net: a widened section-detection regex occasionally misreads a
    # footnote/amendment marker (e.g. "3. Subs by s.31, ibid., for section
    # 39...") as if it were a real section header, producing a duplicate
    # chunk_id for the same section number. These are rare, small, low-value
    # chunks (footnote text) rather than lost real content - rather than
    # silently dropping or crashing on them, give each a unique suffix so
    # nothing is lost and ChromaDB's uniqueness requirement is satisfied.
    seen_ids = {}
    for c in all_chunks:
        base_id = c["chunk_id"]
        if base_id in seen_ids:
            seen_ids[base_id] += 1
            c["chunk_id"] = f"{base_id}_dup{seen_ids[base_id]}"
        else:
            seen_ids[base_id] = 0
 
    dup_count = sum(1 for v in seen_ids.values() if v > 0)
    if dup_count:
        print(f"[NOTE] {dup_count} chunk_id collisions resolved with _dupN suffixes "
              f"(likely footnote/amendment markers misread as section headers)")
 
    out_path = PROC_DIR / "all_chunks.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)
 
    print(f"\nTotal chunks: {len(all_chunks)}")
    print(f"Written to {out_path}")



if __name__ == "__main__":
    main()