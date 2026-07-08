"""Build REAL_GOLDEN_SET_V2.json from V2 chunk mapping."""
import json

with open("evaluation/corpus/chunk_mapping_v2.json") as f:
    chunks = json.load(f)
with open("evaluation/datasets/golden_set.json") as f:
    golden_set = json.load(f)

def chunk_contains(text, keywords):
    tl = text.lower()
    for kw in keywords:
        if kw.lower().strip() in tl:
            return True
    return False

real_golden = []
for item in golden_set:
    q = item["question"]
    keywords = item.get("expected_answer_contains", [])
    matched = sorted(set(
        c["chunk_id"] for c in chunks if chunk_contains(c["text"], keywords)
    ))
    real_golden.append({
        "question": q,
        "expected_chunk_ids": matched,
        "category": item.get("category", "Unknown"),
        "tier_level": item.get("tier_level", 1),
        "department": item.get("department", "Unknown"),
    })
    status = "OK" if matched else "MISS"
    print(f"{status} '{q[:60]}' -> {len(matched)} chunks")

with open("evaluation/corpus/REAL_GOLDEN_SET_V2.json", "w") as f:
    json.dump(real_golden, f, indent=2)
print("Written REAL_GOLDEN_SET_V2.json")
