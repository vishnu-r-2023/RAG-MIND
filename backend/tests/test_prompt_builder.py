from __future__ import annotations

from app.schemas.document import SearchResult
from app.services.prompt_builder import PromptBuilder, PromptContext


def test_prompt_builder_includes_history_and_context():
    builder = PromptBuilder()
    prompt = builder.build(
        PromptContext(
            question="What is the leave policy?",
            chunks=[
                SearchResult(filename="policy.pdf", page=12, text="Leave requires manager approval.", score=0.94, document_id=1),
                SearchResult(filename="policy.pdf", page=12, text="Leave requires manager approval.", score=0.90, document_id=1),
            ],
            history=[("What is PTO?", "PTO is paid time off.")],
        )
    )

    assert "intelligent assistant" in prompt
    assert "Conversation History" in prompt
    assert "Retrieved Context" in prompt
    assert "policy.pdf" in prompt
    assert "Leave requires manager approval." in prompt
    assert prompt.count("Leave requires manager approval.") == 1
    assert "Evidence Block" in prompt
