from __future__ import annotations

from app.api.dependencies import get_llm_service, get_rag_service, get_vector_service
from app.services.rag_service import RagService


def test_dependency_providers_return_singletons():
    vector_a = get_vector_service()
    vector_b = get_vector_service()
    llm_a = get_llm_service()
    llm_b = get_llm_service()

    assert vector_a is vector_b
    assert llm_a is llm_b
    assert isinstance(get_rag_service(), RagService)
