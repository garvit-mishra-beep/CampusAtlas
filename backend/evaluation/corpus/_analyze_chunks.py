"""Analyze chunk sizes and document coverage."""
import json
from collections import Counter

with open("evaluation/corpus/chunk_mapping.json") as f:
    mapping = json.load(f)

print(f"Total chunks: {len(mapping)}")
print(f"Unique documents: {len(set(c['document_name'] for c in mapping))}")
print()

sizes = [len(c["text"].split()) for c in mapping]
print(f"Average chunk size (words): {sum(sizes)/len(sizes):.0f}")
print(f"Min chunk size (words): {min(sizes)}")
print(f"Max chunk size (words): {max(sizes)}")
print()

doc_counts = Counter(c["document_name"] for c in mapping)
for doc, count in sorted(doc_counts.items()):
    chunk_sizes = [len(c["text"].split()) for c in mapping if c["document_name"] == doc]
    print(f"{doc}: {count} chunk(s), sizes={chunk_sizes}")
