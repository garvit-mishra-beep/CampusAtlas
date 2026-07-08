"""Debug section detection for immunization_policy.txt."""
import re
from evaluation.corpus.section_aware_chunker import split_sections, is_heading, chunk_document

text = open("evaluation/corpus/documents/immunization_policy.txt", encoding="utf-8").read()
text = text.replace("\r\n", "\n")

segments = re.split(r"\n{2,}", text)
print(f"Found {len(segments)} segments")
for i, seg in enumerate(segments):
    seg = seg.strip()
    if not seg:
        continue
    is_h = is_heading(seg)
    print(f"  [{i}] h={is_h} len={len(seg)}: {seg[:80]}")

print()
sections = split_sections(text)
print(f"Found {len(sections)} sections")
for s in sections:
    wc = len(s["content"].split())
    print(f'  heading="{s["heading"]}" content_words={wc}')
