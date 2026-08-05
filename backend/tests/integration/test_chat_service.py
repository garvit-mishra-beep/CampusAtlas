"""ChatService — grounded generation end to end (brief §2, §4, §11, §12, §19)."""

from __future__ import annotations

import uuid

import pytest
from app.context.types import ContextRequest
from app.core.config import get_settings
from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.errors import ProviderUnavailableError
from app.generation.types import ChatRequest, Language, ResponseMode
from app.reranking.types import RerankRequest
from app.retrieval.types import RetrievalRequest
from app.services.chat_service import ChatService

from tests.embedding_fixtures import FakeEmbeddingProvider
from tests.generation_fixtures import FakeLLMProvider
from tests.reranking_fixtures import FakeCrossEncoderProvider
from tests.retrieval_fixtures import query_for, seed_indexed_document

pytestmark = pytest.mark.asyncio

TEXTS = [
    "Students must maintain 75% attendance in every course.",
    "Medical leave is exempt from the attendance requirement.",
]


def _service(session, *, llm=None, settings=None):
    return ChatService(
        session,
        settings=settings or get_settings(),
        embedding_provider=FakeEmbeddingProvider(),
        reranker_provider=FakeCrossEncoderProvider(),
        llm_provider=llm or FakeLLMProvider(),
    )


def _request(institution_id, query, *, language=Language.EN, mode=ResponseMode.ANSWER):
    return ChatRequest(
        context=ContextRequest(
            rerank=RerankRequest(
                retrieval=RetrievalRequest(query=query, institution_id=institution_id)
            )
        ),
        language=language,
        mode=mode,
    )


async def test_grounded_answer(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    resp = await _service(db_session).answer(_request(doc.institution_id, query_for(chunks[0])))
    assert resp.refused is False
    assert resp.answer
    assert resp.citations  # cited from the package
    assert resp.grounding is not None and resp.grounding.passed
    assert resp.validation is not None and resp.validation.passed
    assert resp.provider == "fake"


async def test_insufficient_context_never_calls_the_llm(db_session, admin_user) -> None:
    await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    llm = FakeLLMProvider()
    resp = await _service(db_session, llm=llm).answer(_request(uuid.uuid4(), "anything"))
    assert resp.refused is True
    assert resp.answer == NOT_FOUND_RESPONSE
    assert llm.calls == 0  # LLM was never called


async def test_ungrounded_answer_is_refused(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    resp = await _service(db_session, llm=FakeLLMProvider(mode="ungrounded")).answer(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    assert resp.refused is True
    assert resp.answer == NOT_FOUND_RESPONSE
    assert resp.fallback_reason is not None


async def test_fabricated_citation_is_refused(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    resp = await _service(db_session, llm=FakeLLMProvider(mode="fabricated_citation")).answer(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    assert resp.refused is True


async def test_retry_then_succeeds(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    llm = FakeLLMProvider(fail_first=1)
    resp = await _service(db_session, llm=llm).answer(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    assert resp.refused is False
    assert resp.retries == 1
    assert llm.calls == 2


async def test_provider_error_refuses(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    resp = await _service(
        db_session, llm=FakeLLMProvider(error=ProviderUnavailableError("boom"))
    ).answer(_request(doc.institution_id, query_for(chunks[0])))
    assert resp.refused is True
    assert resp.fallback_reason == "ProviderUnavailableError"


async def test_model_refusal_is_a_valid_refusal(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    resp = await _service(db_session, llm=FakeLLMProvider(mode="refuse")).answer(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    assert resp.refused is True
    assert resp.answer == NOT_FOUND_RESPONSE
    assert resp.fallback_reason == "model_refused"


async def test_multilingual_grounds_via_citation(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    resp = await _service(db_session).answer(
        _request(doc.institution_id, query_for(chunks[0]), language=Language.HI)
    )
    assert resp.refused is False
    assert resp.language is Language.HI
    assert resp.citations


# --- streaming --------------------------------------------------------------


async def test_streaming_emits_grounded_content(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    chunks_out = [
        c
        async for c in _service(db_session).stream(
            _request(doc.institution_id, query_for(chunks[0]))
        )
    ]
    joined = "".join(chunks_out)
    assert NOT_FOUND_RESPONSE not in joined
    assert "attendance" in joined.lower()


async def test_streaming_aborts_on_unsupported(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    stream = _service(db_session, llm=FakeLLMProvider(mode="ungrounded")).stream(
        _request(doc.institution_id, query_for(chunks[0]))
    )
    joined = "".join([c async for c in stream])
    assert NOT_FOUND_RESPONSE in joined


async def test_streaming_insufficient_context_refuses(db_session, admin_user) -> None:
    await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    stream = _service(db_session).stream(_request(uuid.uuid4(), "anything"))
    joined = "".join([c async for c in stream])
    assert joined.strip() == NOT_FOUND_RESPONSE
