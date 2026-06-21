from __future__ import annotations

from dataclasses import dataclass
import re
from pathlib import Path

from app.schemas.document import SearchResult
from app.services.chunk_utils import is_boilerplate_chunk

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"
SYSTEM_PROMPT_PATH = PROMPT_DIR / "system_prompt.txt"


def load_system_prompt() -> str:
    try:
        if SYSTEM_PROMPT_PATH.exists():
            return SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()
    except Exception:
        pass
    return (
        "You are an intelligent assistant with access to the user's uploaded documents.\n\n"
        "Your job is to answer the user's question directly, concisely, and naturally — like a knowledgeable colleague would.\n\n"
        "RULES:\n"
        "- Answer the question asked. Nothing more.\n"
        "- Be concise. Most answers should be 30–120 words unless the user asks for detail.\n"
        "- Use the retrieved document context to reason and synthesize. Do not quote it.\n"
        "- Never reproduce headings, table of contents entries, chapter names, or raw document text.\n"
        "- Never list unrelated topics retrieved from the document.\n"
        "- Do not pad answers with \"Additionally, the document also mentions...\"\n"
        "- Do not say \"Based on the retrieved context...\" — just answer.\n"
        "- Cite sources only at the end, in a clean Sources block.\n"
        "- If documents don't cover the question, answer from general knowledge and say so briefly.\n\n"
        "TONE: Direct. Clear. Human. Never robotic or bureaucratic.\n\n"
        "CITATIONS FORMAT:\n"
        "Sources:\n"
        "• filename.pdf (Page N)"
    )


SYSTEM_PROMPT = load_system_prompt()


@dataclass(slots=True)
class PromptContext:
    """Context bundle used to build a grounded RAG prompt."""

    question: str
    chunks: list[SearchResult]
    history: list[tuple[str, str]]


class PromptBuilder:
    """Construct prompts that force answers to stay grounded in retrieved context."""

    context_token_budget = 1400
    history_turn_limit = 6

    def build(self, context: PromptContext) -> str:
        """Build the final prompt passed to the LLM."""

        _, user_prompt = self.build_parts(context)
        return f"{SYSTEM_PROMPT}\n{user_prompt}"

    def build_parts(self, context: PromptContext) -> tuple[str, str]:
        """Return system and user prompt sections separately."""

        prepared_chunks = self._prepare_chunks(context.chunks)
        history_block = self._format_history(context.history)
        context_block = self._format_chunks(prepared_chunks)
        user_prompt = (
            f"Conversation History:\n{history_block}\n\n"
            f"Retrieved Context:\n{context_block}\n\n"
            f"Question:\n{context.question}\n\n"
            f"Instructions:\n"
            f"1. Use the provided Evidence Blocks to reason and synthesize your answer.\n"
            f"2. Route based on document coverage:\n"
            f"   - Case A (Documents fully answer the question): Answer from documents only. No mention of general knowledge.\n"
            f"   - Case B (Documents partially answer the question): Lead with the document-based answer. Then append a clearly labeled 'Additional Context:' section with 1-3 sentences of general knowledge at the very end.\n"
            f"   - Case C (Documents do not answer the question): Answer using general knowledge, and append this exact sentence at the end: 'Note: This answer is based on general knowledge — your uploaded documents don\'t cover this topic.'\n"
            f"3. Do not include inline citations inside your answer sentences.\n"
            f"4. If you used document evidence (Case A or Case B), list the sources at the end in this format:\n"
            f"Sources:\n"
            f"• filename.pdf (Page N)\n"
        )
        return SYSTEM_PROMPT, user_prompt

    @staticmethod
    def _format_history(history: list[tuple[str, str]]) -> str:
        if not history:
            return "No prior conversation."
        lines: list[str] = []
        for index, (question, answer) in enumerate(history[-PromptBuilder.history_turn_limit :], start=1):
            lines.append(f"[{index}] Q: {question}\n[{index}] A: {answer}")
        return "\n".join(lines)

    def _prepare_chunks(self, chunks: list[SearchResult]) -> list[SearchResult]:
        ordered = sorted(chunks, key=self._chunk_sort_key)
        prepared: list[SearchResult] = []
        normalized_seen: list[str] = []

        for chunk in ordered:
            text = self._normalize_whitespace(chunk.text)
            if not text or is_boilerplate_chunk(text):
                continue

            normalized = self._normalize_text(text)
            if any(self._is_near_duplicate(normalized, seen) for seen in normalized_seen):
                continue

            if prepared and self._same_source(prepared[-1], chunk):
                merged_text = self._merge_overlapping_text(prepared[-1].text, text)
                if merged_text != prepared[-1].text:
                    prepared[-1] = SearchResult(
                        filename=prepared[-1].filename,
                        page=prepared[-1].page,
                        text=merged_text,
                        score=max(prepared[-1].score, chunk.score),
                        document_id=prepared[-1].document_id,
                    )
                    normalized_seen[-1] = self._normalize_text(merged_text)
                    continue

            prepared.append(
                SearchResult(
                    filename=chunk.filename,
                    page=chunk.page,
                    text=text,
                    score=chunk.score,
                    document_id=chunk.document_id,
                )
            )
            normalized_seen.append(normalized)

        return prepared

    def _format_chunks(self, chunks: list[SearchResult]) -> str:
        if not chunks:
            return "No retrieved context."
        lines: list[str] = []
        for index, chunk in enumerate(chunks, start=1):
            page = f"Page {chunk.page}" if chunk.page is not None else "Unknown page"
            evidence_header = f"Evidence Block [{index}]: Source: {chunk.filename} ({page})"
            evidence_body = f"Content:\n\"\"\"\n{chunk.text.strip()}\n\"\"\""
            lines.append(f"{evidence_header}\n{evidence_body}")
        return "\n\n".join(lines)

    @staticmethod
    def _chunk_sort_key(chunk: SearchResult) -> tuple[str, int, float, int]:
        page = chunk.page if chunk.page is not None else 10**9
        score = -chunk.score
        document_id = chunk.document_id if chunk.document_id is not None else 10**9
        return (chunk.filename.lower(), page, score, document_id)

    @staticmethod
    def _same_source(left: SearchResult, right: SearchResult) -> bool:
        return left.filename == right.filename and left.page == right.page and left.document_id == right.document_id

    @staticmethod
    def _normalize_whitespace(text: str) -> str:
        return " ".join(text.split())

    @staticmethod
    def _normalize_text(text: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

    @staticmethod
    def _is_near_duplicate(candidate: str, existing: str) -> bool:
        if not candidate or not existing:
            return False
        if candidate in existing or existing in candidate:
            return True
        candidate_tokens = candidate.split()
        existing_tokens = existing.split()
        if not candidate_tokens or not existing_tokens:
            return False
        overlap = len(set(candidate_tokens) & set(existing_tokens))
        coverage = overlap / min(len(candidate_tokens), len(existing_tokens))
        return coverage >= 0.9

    @staticmethod
    def _merge_overlapping_text(left: str, right: str) -> str:
        left = PromptBuilder._normalize_whitespace(left)
        right = PromptBuilder._normalize_whitespace(right)
        if not left:
            return right
        if not right:
            return left

        left_normalized = PromptBuilder._normalize_text(left)
        right_normalized = PromptBuilder._normalize_text(right)
        if left_normalized in right_normalized:
            return right
        if right_normalized in left_normalized:
            return left

        left_tokens = left.split()
        right_tokens = right.split()
        max_overlap = min(50, len(left_tokens), len(right_tokens))
        for overlap in range(max_overlap, 0, -1):
            if left_tokens[-overlap:] == right_tokens[:overlap]:
                return " ".join([*left_tokens, *right_tokens[overlap:]])
            if right_tokens[-overlap:] == left_tokens[:overlap]:
                return " ".join([*right_tokens, *left_tokens[overlap:]])
        return f"{left} {right}"

    @staticmethod
    def _truncate_to_tokens(text: str, max_tokens: int) -> str:
        if max_tokens <= 0:
            return ""
        tokens = text.split()
        if len(tokens) <= max_tokens:
            return text
        return " ".join(tokens[:max_tokens]) + " ..."

    @staticmethod
    def _count_tokens(text: str) -> int:
        return len(text.split())
