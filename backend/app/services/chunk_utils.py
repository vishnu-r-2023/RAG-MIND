from __future__ import annotations

import re

_BOILERPLATE_LINE = re.compile(
    r"^\s*(?:"
    r"contents?|table\s+of\s+contents|index|chapter\s+\d+|unit\s+\d+|objectives?|introduction|"
    r"overview|scope|summary|appendix|references|bibliography|"
    r"\d+(?:\.\d+)*\s+\w+|"
    r"page\s+\d+"
    r")\s*\.?\s*$",
    flags=re.I,
)


def is_boilerplate_line(line: str) -> bool:
    """Return True when a single line looks like a TOC/heading entry."""

    cleaned = line.strip()
    if not cleaned:
        return True
    if _BOILERPLATE_LINE.match(cleaned):
        return True
    if len(cleaned) < 80 and cleaned == cleaned.upper() and any(char.isalpha() for char in cleaned):
        return True
    return False


def boilerplate_line_ratio(text: str) -> float:
    """Fraction of non-empty lines that match boilerplate/TOC patterns."""

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return 0.0
    boilerplate_count = sum(1 for line in lines if is_boilerplate_line(line))
    return boilerplate_count / len(lines)


def is_boilerplate_chunk(text: str, *, threshold: float = 0.4) -> bool:
    """Return True when a chunk is mostly table-of-contents or heading noise."""

    cleaned = text.strip()
    if not cleaned:
        return True
    if boilerplate_line_ratio(cleaned) >= threshold:
        return True
    lowered = cleaned.lower()
    if "table of contents" in lowered or lowered.startswith("contents\n") or lowered.startswith("contents "):
        return True
    return False


def extract_substantive_passage(text: str, *, max_sentences: int = 2) -> str:
    """Extract readable prose from a chunk, skipping boilerplate lines."""

    lines = [line.strip() for line in text.splitlines() if line.strip() and not is_boilerplate_line(line)]
    if lines:
        prose = " ".join(lines)
    elif is_boilerplate_chunk(text):
        return ""
    else:
        prose = text.strip()

    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", prose) if sentence.strip()]
    substantive = [sentence for sentence in sentences if not is_boilerplate_line(sentence) and len(sentence.split()) >= 4]
    if substantive:
        return " ".join(substantive[:max_sentences])
    if sentences:
        return " ".join(sentences[:max_sentences])
    return ""
