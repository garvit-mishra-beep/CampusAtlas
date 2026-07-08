"""Analyze retrieval failures from the real baseline report."""
import json

with open("evaluation/reports/real_baseline_report.json") as f:
    report = json.load(f)

with open("evaluation/corpus/chunk_mapping.json") as f:
    mapping = json.load(f)

chunk_doc = {c["chunk_id"]: c["document_name"] for c in mapping}
chunk_text = {c["chunk_id"]: c["text"][:400] for c in mapping}

for r in report["detailed_results"]:
    q = r["question"][:80]
    expected = r["expected_ids"]
    retrieved = r["retrieved_ids"]
    recall10 = r["recall_at_10"]
    if recall10 >= 1.0:
        continue
    print(f"=== FAILURE: {q} (R@10={recall10:.3f}) ===")
    print(f"  Expected chunks: {expected}")
    print(f"  Expected docs:   {[chunk_doc.get(e, '?') for e in expected]}")
    missing = [e for e in expected if e not in retrieved[:10]]
    print(f"  Missing chunks:  {missing}")
    print(f"  Missing docs:    {[chunk_doc.get(m, '?') for m in missing]}")
    print(f"  Retrieved top10: {retrieved[:10]}")
    print(f"  Retrieved docs:  {[chunk_doc.get(r, '?') for r in retrieved[:10]]}")
    for m in missing:
        ctext = chunk_text.get(m, "N/A")
        print(f"  --- Missing chunk {m} text snippet ---")
        print(f"  {ctext}")
        print()
