"""Build REAL_GOLDEN_SET.json by matching golden questions to real corpus chunks."""
import json
from pathlib import Path

CORPUS_DIR = Path(__file__).parent
CHUNK_MAPPING_PATH = CORPUS_DIR / "chunk_mapping.json"
GOLDEN_SET_PATH = CORPUS_DIR.parent / "datasets" / "golden_set.json"
REAL_GOLDEN_SET_PATH = CORPUS_DIR / "REAL_GOLDEN_SET.json"


def normalize(text: str) -> str:
    return text.lower().strip()


def chunk_contains(chunk_text: str, keywords: list[str]) -> bool:
    text_lower = normalize(chunk_text)
    for kw in keywords:
        if normalize(kw) in text_lower:
            return True
    return False


def main():
    with open(CHUNK_MAPPING_PATH) as f:
        chunks = json.load(f)

    with open(GOLDEN_SET_PATH) as f:
        golden_set = json.load(f)

    real_golden = []
    matched_total = 0

    for item in golden_set:
        question = item["question"]
        expected_keywords = item.get("expected_answer_contains", [])

        matched_chunk_ids = []
        for chunk in chunks:
            if chunk_contains(chunk["text"], expected_keywords):
                matched_chunk_ids.append(chunk["chunk_id"])

        deduped = sorted(set(matched_chunk_ids))

        real_golden.append({
            "question": question,
            "expected_chunk_ids": deduped,
            "category": item.get("category", "Unknown"),
            "tier_level": item.get("tier_level", 1),
            "department": item.get("department", "Unknown"),
        })

        if deduped:
            matched_total += 1
        print(f"[{'OK' if deduped else 'MISS'}] \"{question[:50]}...\" -> {len(deduped)} chunk(s)")

    REAL_GOLDEN_SET_PATH.write_text(
        json.dumps(real_golden, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nWritten {REAL_GOLDEN_SET_PATH}")
    print(f"Questions with matches: {matched_total}/{len(golden_set)}")


if __name__ == "__main__":
    main()
