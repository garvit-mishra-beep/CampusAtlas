"""Analyze V2 chunk statistics."""
import json
from collections import Counter

with open("evaluation/corpus/chunk_mapping_v2.json") as f:
    mapping = json.load(f)

print(f"Total chunks: {len(mapping)}")
print(f"Unique documents: {len(set(c['document_name'] for c in mapping))}")
print()

sizes = [len(c["text"].split()) for c in mapping]
print(f"Average chunk size (words): {sum(sizes)/len(sizes):.0f}")
print(f"Min chunk size (words): {min(sizes)}")
print(f"Max chunk size (words): {max(sizes)}")
print()

# Show chunks with size < 30
small = [c for c in mapping if len(c["text"].split()) < 30]
if small:
    print(f"Chunks < 30 words: {len(small)}")
    for c in small[:5]:
        print(f"  chunk {c['chunk_id']}: doc={c['document_name']} heading={c['section_heading']} text={c['text'][:80]}")

doc_counts = Counter(c["document_name"] for c in mapping)
print(f"\nPer-document breakdown:")
for doc, count in sorted(doc_counts.items()):
    chunk_sizes = [len(c["text"].split()) for c in mapping if c["document_name"] == doc]
    headings = list(dict.fromkeys(c["section_heading"] for c in mapping if c["document_name"] == doc))
    print(f"  {doc}: {count} chunk(s), sizes={min(chunk_sizes)}-{max(chunk_sizes)} avg={sum(chunk_sizes)/len(chunk_sizes):.0f}, headings={len(headings)}")
