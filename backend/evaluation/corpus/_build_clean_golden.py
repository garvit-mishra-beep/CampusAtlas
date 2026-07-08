"""Build REAL_GOLDEN_SET using document-level matching (all chunks from expected_documents)."""
import json

def build(chunk_file, out_file, label):
    with open(chunk_file) as f:
        chunks = json.load(f)
    with open("evaluation/datasets/golden_set.json") as f:
        golden_set = json.load(f)

    # Build lookup: document_name -> list of chunk_ids
    doc_to_chunks = {}
    for c in chunks:
        doc_to_chunks.setdefault(c["document_name"], []).append(c["chunk_id"])

    real_golden = []
    for item in golden_set:
        q = item["question"]
        expected_docs = item.get("expected_documents", [])
        chunk_ids = []
        for d in expected_docs:
            chunk_ids.extend(doc_to_chunks.get(d, []))
        chunk_ids = sorted(set(chunk_ids))
        real_golden.append({
            "question": q,
            "expected_chunk_ids": chunk_ids,
            "category": item.get("category", "Unknown"),
            "tier_level": item.get("tier_level", 1),
            "department": item.get("department", "Unknown"),
        })
        print(f"{label} '{q[:50]}' -> {len(chunk_ids)} chunks (from {len(expected_docs)} docs)")

    with open(out_file, "w") as f:
        json.dump(real_golden, f, indent=2)
    print(f"Written {out_file}")

build("evaluation/corpus/chunk_mapping.json", "evaluation/corpus/REAL_GOLDEN_SET_DOC.json", "V1")
build("evaluation/corpus/chunk_mapping_v3.json", "evaluation/corpus/REAL_GOLDEN_SET_DOC_V3.json", "V3")
