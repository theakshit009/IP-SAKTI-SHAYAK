import json
from pathlib import Path
from pypdf import PdfReader

RAW_DIR = Path(__file__).parent.parent / "data" / "raw"
OUT_DIR = Path(__file__).parent.parent / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_pdf_pages(pdf_path: Path):
    reader = PdfReader(str(pdf_path))
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append({"page_number": i, "text": text})
    return pages


def load_tkdl_json(json_path: Path):
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


DOCUMENTS = {
    "patents_act_1970": {
        "path": RAW_DIR / "patents_act_1970.pdf",
        "act_type": "Patents Act, 1970",
    },
    "biological_diversity_act_2002": {
        "path": RAW_DIR / "biological_diversity_act_2002.pdf",
        "act_type": "Biological Diversity Act, 2002",
    },
    "tk_guidelines_cgpdtm": {
        "path": RAW_DIR / "tk_guidelines_cgpdtm.pdf",
        "act_type": "CGPDTM Guidelines - Traditional Knowledge & Biological Material",
    },
}


def main():
    manifest = {}

    for doc_id, meta in DOCUMENTS.items():
        pages = load_pdf_pages(meta["path"])
        out_path = OUT_DIR / f"{doc_id}_pages.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(pages, f, ensure_ascii=False, indent=2)
        total_chars = sum(len(p["text"]) for p in pages)
        manifest[doc_id] = {
            "source_document": meta["act_type"],
            "num_pages": len(pages),
            "total_chars": total_chars,
            "output_file": str(out_path.name),
        }
        print(f"[OK] {doc_id}: {len(pages)} pages, {total_chars} chars -> {out_path.name}")

    tkdl_records = load_tkdl_json(RAW_DIR / "tkdl_sample.json")
    out_path = OUT_DIR / "tkdl_sample_loaded.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(tkdl_records, f, ensure_ascii=False, indent=2)
    manifest["tkdl_sample"] = {
        "source_document": "TKDL Sample Records",
        "num_records": len(tkdl_records),
        "output_file": str(out_path.name),
    }
    print(f"[OK] tkdl_sample: {len(tkdl_records)} records -> {out_path.name}")

    with open(OUT_DIR / "load_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("\nManifest written to data/processed/load_manifest.json")


if __name__ == "__main__":
    main()
