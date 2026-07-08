"""Section-aware chunker for V2 corpus — splits by headings and paragraphs."""
import re
import uuid
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Chunk:
    chunk_id: str
    document_id: str
    document_name: str
    page_number: int
    section_heading: Optional[str]
    subsection: Optional[str]
    topic: Optional[str]
    chunk_type: str
    tier_level: int
    department: str
    content: str
    token_count: int


DEPARTMENT_MAP = {
    "cs_": "Computer Science",
    "academic_": "Academic Affairs",
    "student_": "Academic Affairs",
    "registration_": "Academic Affairs",
    "tuition_": "Bursar's Office",
    "billing_": "Bursar's Office",
    "financial_": "Bursar's Office",
    "housing_": "Residential Life",
    "residential_": "Residential Life",
    "library_": "Library",
    "immunization_": "Health Services",
    "mental_health_": "Health Services",
    "transfer_credit_": "Registrar",
    "attendance_": "Registrar",
    "exam_": "Registrar",
    "course_withdrawal_": "Registrar",
    "major_": "Registrar",
    "late_assignment_": "Academic Affairs",
    "tutoring_": "Academic Affairs",
    "undergraduate_catalog_": "Registrar",
    "disability_": "Disability Services",
    "academic_reinstatement": "Academic Affairs",
    "academic_calendar": "Registrar",
    "academic_regulations": "Academic Affairs",
    "academic_standing": "Academic Affairs",
}

TIER_KEYWORDS = {
    3: ["fee", "tuition", "billing", "payment", "financial aid", "scholarship"],
    2: ["admission", "catalog", "degree requirement", "graduation"],
    1: ["policy", "procedure", "handbook", "guide", "regulation", "service"],
}


def detect_department(filename: str) -> str:
    name = filename.lower().replace(".txt", "").replace(".pdf", "")
    for prefix, dept in DEPARTMENT_MAP.items():
        if name.startswith(prefix):
            return dept
    return "Unknown"


def detect_tier(text: str) -> int:
    lower = text.lower()
    for tier, keywords in TIER_KEYWORDS.items():
        for kw in keywords:
            if kw in lower:
                return tier
    return 1


def estimate_tokens(text: str) -> int:
    words = len(text.split())
    return int(words / 0.75)


def is_heading(segment: str) -> bool:
    lines = [l for l in segment.strip().split("\n") if l.strip()]
    if len(lines) != 1:
        return False
    line = lines[0].strip()
    if len(line) > 100:
        return False
    if line.endswith((".", ":", "?", "!", ";")):
        return False
    if re.match(r"^[\d\s\-]+$", line):
        return False
    if line.isupper():
        return True
    words = line.split()
    if len(words) > 8:
        return False
    for w in words:
        if len(w) <= 3:
            continue
        if w[0].isdigit():
            continue
        if not w[0].isupper():
            return False
    return True


def extract_topic(text: str) -> str:
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    for line in lines[:5]:
        if "University" in line and len(line) < 100:
            return line
    for line in lines[:3]:
        if len(line) < 100:
            return line
    return lines[0][:100] if lines else "Untitled"


def normalize_line_endings(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def split_sections(text: str):
    text = normalize_line_endings(text)
    segments = re.split(r"\n{2,}", text)
    sections = []
    current_heading = "General"
    current_paragraphs = []
    for seg in segments:
        seg = seg.strip()
        if not seg:
            continue
        if is_heading(seg):
            if current_paragraphs:
                sections.append({"heading": current_heading, "content": "\n\n".join(current_paragraphs)})
            current_heading = seg
            current_paragraphs = []
        else:
            current_paragraphs.append(seg)
    if current_paragraphs:
        sections.append({"heading": current_heading, "content": "\n\n".join(current_paragraphs)})
    return sections


def split_paragraphs(text: str):
    text = normalize_line_endings(text)
    return [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]


def chunk_paragraph(paragraph: str, target_words: int = 150, max_words: int = 200):
    import nltk
    try:
        nltk.data.find("tokenizers/punkt")
    except LookupError:
        nltk.download("punkt")
    try:
        nltk.data.find("tokenizers/punkt_tab")
    except LookupError:
        nltk.download("punkt_tab")

    sentences = nltk.sent_tokenize(paragraph)
    chunks = []
    current = []
    current_len = 0
    for sent in sentences:
        wc = len(sent.split())
        if current_len + wc > max_words and current:
            chunks.append(" ".join(current))
            current = [sent]
            current_len = wc
        else:
            current.append(sent)
            current_len += wc
    if current:
        chunks.append(" ".join(current))
    return chunks


def chunk_document(
    text: str,
    document_id: str,
    document_name: str,
    metadata: dict,
    target_words: int = 300,
    max_words: int = 450,
    min_words: int = 150,
):
    sections = split_sections(text)
    text = normalize_line_endings(text)
    topic = extract_topic(text)
    department = metadata.get("department") or detect_department(document_name)
    tier = metadata.get("tier_level") or detect_tier(text)

    # Phase 1: build per-section chunks
    section_chunk_groups: list[list[Chunk]] = []
    for sec in sections:
        heading = sec["heading"]
        content = sec["content"]
        paragraphs = split_paragraphs(content)

        section_chunks_texts = []
        current_group = []
        current_wc = 0
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            wc = len(para.split())
            if wc >= max_words:
                if current_group:
                    section_chunks_texts.append(" ".join(current_group))
                    current_group = []
                    current_wc = 0
                section_chunks_texts.extend(chunk_paragraph(para, target_words, max_words))
            elif current_wc + wc > max_words and current_group:
                section_chunks_texts.append(" ".join(current_group))
                current_group = [para]
                current_wc = wc
            else:
                current_group.append(para)
                current_wc += wc
        if current_group:
            section_chunks_texts.append(" ".join(current_group))

        if len(section_chunks_texts) > 1:
            merged = []
            for ct in section_chunks_texts:
                wc = len(ct.split())
                if merged and wc < min_words:
                    merged[-1] += "\n\n" + ct
                else:
                    merged.append(ct)
            section_chunks_texts = merged

        group_chunks = []
        for ct in section_chunks_texts:
            chunk = Chunk(
                chunk_id=str(uuid.uuid4()),
                document_id=document_id,
                document_name=document_name,
                page_number=metadata.get("page_number", 1),
                section_heading=heading,
                subsection=None,
                topic=topic,
                chunk_type="text",
                tier_level=tier,
                department=department,
                content=ct,
                token_count=estimate_tokens(ct),
            )
            group_chunks.append(chunk)
        section_chunk_groups.append(group_chunks)

    # Phase 2: merge adjacent small chunks across sections
    flat: list[Chunk] = []
    for grp in section_chunk_groups:
        if len(flat) == 0:
            flat.extend(grp)
        else:
            last = flat[-1]
            # merge if last chunk is small enough
            last_wc = len(last.content.split())
            # merging candidate: first chunk of next section
            candidate = grp[0]
            cand_wc = len(candidate.content.split())
            total_wc = last_wc + cand_wc
            if cand_wc < min_words and total_wc <= max_words:
                # merge candidate into the last chunk
                last.content += "\n\n" + candidate.content
                last.token_count = estimate_tokens(last.content)
                last.section_heading = last.section_heading  # keep first heading
                flat.extend(grp[1:])
            else:
                flat.extend(grp)

    return flat
