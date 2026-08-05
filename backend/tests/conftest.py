"""Shared test fixtures.

Sets a self-contained environment before app config is constructed, then
provides an in-memory async SQLite database (schema via `create_all`) for
repository/service/API tests. SQLite is used so the full governance suite runs
anywhere with no external services; the same models run on Postgres in CI (see
tests/integration/test_postgres_schema.py, skipped without a Postgres URL).
"""

from __future__ import annotations

import io
import os
import uuid
import zipfile
from collections.abc import AsyncIterator, Iterator
from types import SimpleNamespace

import pytest
import pytest_asyncio

# Minimum viable environment for Settings — set before app.core.config imports.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("MINIO_ENDPOINT", "localhost:9000")
os.environ.setdefault("MINIO_ACCESS_KEY", "test")
os.environ.setdefault("MINIO_SECRET_KEY", "test")
os.environ.setdefault("AUTH_SECRET", "test-secret")
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("LOG_JSON", "false")
# The full suite makes far more requests than a production window allows; the
# rate limiter is exercised by dedicated tests instead (test_security_rate_limit).
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("RETRIEVAL_LEG_TIMEOUT_MS", "5000")

# A valid PDF checksum/mime used across version tests.
PDF_MIME = "application/pdf"
SAMPLE_CHECKSUM = "a" * 64


# --- fake upload files (well beyond MIN_UPLOAD_SIZE_BYTES, magic-byte valid) -

_MIN_FILE_BYTES = 1_024


def fake_pdf_bytes(*, unique: str | None = None) -> bytes:
    """A magic-byte-valid, structurally-valid PDF, well above the minimum
    upload size. `unique` varies the checksum (e.g. per test call) so
    multiple uploads don't collide on Phase 3A's duplicate-checksum check."""

    marker = (unique or "").encode()
    body = b"%PDF-1.4\n" + marker + b"\n" + (b"%" + b"0" * 60 + b"\n") * 20
    return body + b"\n%%EOF"


def _fake_ooxml_bytes(entry_name: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr(entry_name, "<xml>content</xml>")
        zf.writestr("pad.txt", "x" * _MIN_FILE_BYTES)
    return buf.getvalue()


def fake_docx_bytes() -> bytes:
    return _fake_ooxml_bytes("word/document.xml")


def fake_pptx_bytes() -> bytes:
    return _fake_ooxml_bytes("ppt/presentation.xml")


# --- fake storage / queue backends (no live MinIO/Redis needed for tests) ---


class FakeMinioClient:
    """Stands in for `minio.Minio` — enough surface for StorageRepository."""

    def __init__(self, *, bucket_already_exists: bool = True) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}
        self.fail_put = False
        self._bucket_exists = bucket_already_exists
        self.made_buckets: list[str] = []

    def bucket_exists(self, bucket: str) -> bool:
        return self._bucket_exists

    def make_bucket(self, bucket: str) -> None:
        self.made_buckets.append(bucket)
        self._bucket_exists = True

    def put_object(self, bucket, object_name, data, length, content_type=None):  # noqa: ANN001
        if self.fail_put:
            raise OSError("simulated storage failure")
        self.objects[(bucket, object_name)] = data.read(length)

    def remove_object(self, bucket, object_name) -> None:  # noqa: ANN001
        self.objects.pop((bucket, object_name), None)

    def stat_object(self, bucket, object_name):  # noqa: ANN001
        from minio.error import S3Error

        if (bucket, object_name) not in self.objects:
            raise S3Error(
                response=None,
                code="NoSuchKey",
                message="not found",
                resource="",
                request_id="",
                host_id="",
            )
        return SimpleNamespace(size=len(self.objects[(bucket, object_name)]))

    def get_object(self, bucket, object_name):  # noqa: ANN001
        from minio.error import S3Error

        key = (bucket, object_name)
        if key not in self.objects:
            raise S3Error(
                response=None,
                code="NoSuchKey",
                message="not found",
                resource="",
                request_id="",
                host_id="",
            )
        data = self.objects[key]
        return SimpleNamespace(read=lambda: data, close=lambda: None, release_conn=lambda: None)

    def put_bytes(self, bucket: str, object_name: str, data: bytes) -> None:
        """Test helper — seed an object directly (as if already uploaded)."""
        self.objects[(bucket, object_name)] = data


class FakeArqPool:
    """Stands in for `arq.connections.ArqRedis` — enough surface for
    CreateUploadJobService."""

    def __init__(self) -> None:
        self.enqueued: list[dict] = []
        self.fail_enqueue = False
        self.raise_on_enqueue: Exception | None = None

    async def enqueue_job(self, function_name: str, **kwargs):  # noqa: ANN201
        if self.raise_on_enqueue is not None:
            raise self.raise_on_enqueue
        if self.fail_enqueue:
            return None
        self.enqueued.append({"function": function_name, **kwargs})
        return SimpleNamespace(job_id=f"fake-{len(self.enqueued)}")

    async def ping(self) -> bool:
        return True

    async def close(self) -> None:
        pass

    async def aclose(self) -> None:
        pass


# --- ingestion (Phase 3B) fakes & helpers -----------------------------------


def _docling_full_available() -> bool:
    import importlib.util

    try:
        return importlib.util.find_spec("docling") is not None
    except Exception:
        return False


def _docling_core_available() -> bool:
    import importlib.util

    try:
        return importlib.util.find_spec("docling_core") is not None
    except Exception:
        return False


DOCLING_AVAILABLE = _docling_full_available()
DOCLING_CORE_AVAILABLE = _docling_core_available()


def make_normalized_document(*, text: str = "Students must maintain 75% attendance."):
    """Build a small, valid NormalizedDocument for pipeline tests (no parser)."""
    from app.ingestion.normalized import (
        ListBlock,
        ListItem,
        NormalizedDocument,
        PageInfo,
        Paragraph,
        Section,
        Table,
    )

    section = Section(
        section_path="",
        heading_text="1. General Rules",
        level=1,
        elements=[
            Paragraph(reading_order=1, page_number=1, text=text),
            ListBlock(
                reading_order=2,
                page_number=1,
                ordered=False,
                items=[ListItem(text="First"), ListItem(text="Second")],
            ),
            Table(
                reading_order=3,
                page_number=1,
                headers=["Course", "Min%"],
                rows=[["Math", "75"]],
                num_rows=2,
                num_cols=2,
            ),
        ],
    )
    return NormalizedDocument(
        pages=[PageInfo(page_number=1, width=612, height=792)],
        sections=[section],
        parser_name="fake",
        parser_version="0",
    )


class FakeParser:
    """Stands in for `app.ingestion.parser.DocumentParser`. Returns a preset
    document, or raises a preset ingestion error — so the worker/ingest pipeline
    is testable without the heavy Docling stack."""

    def __init__(self, *, document=None, error: Exception | None = None) -> None:
        self._document = document
        self._error = error
        self.calls = 0

    @property
    def name(self) -> str:
        return "fake"

    @property
    def version(self) -> str:
        return "0"

    async def parse(self, source):  # noqa: ANN001
        self.calls += 1
        if self._error is not None:
            raise self._error
        doc = self._document if self._document is not None else make_normalized_document()
        return doc.model_copy(deep=True)


# --- Phase 1 system-endpoint client (real lifespan, no DB access needed) ----


@pytest.fixture
def client() -> Iterator[TestClient]:  # noqa: F821
    from app.core.config import get_settings
    from app.main import create_app
    from fastapi.testclient import TestClient

    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


# --- Async database fixtures ------------------------------------------------


@pytest_asyncio.fixture
async def engine() -> AsyncIterator[AsyncEngine]:  # noqa: F821
    import app.models  # noqa: F401 — register models on Base.metadata
    from app.db.base import Base
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import StaticPool

    # StaticPool + a single shared connection = one in-memory DB across sessions.
    eng = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
def session_factory(engine: AsyncEngine):  # noqa: F821
    from sqlalchemy.ext.asyncio import async_sessionmaker

    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


@pytest_asyncio.fixture
async def db_session(session_factory) -> AsyncIterator[AsyncSession]:  # noqa: F821
    async with session_factory() as session:
        yield session


# --- Seeded users -----------------------------------------------------------


async def _create_user(session_factory, *, email: str, role) -> User:  # noqa: F821
    from app.models.user import User

    async with session_factory() as session:
        user = User(email=email, full_name=email.split("@")[0], role=role, is_active=True)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


@pytest_asyncio.fixture
async def admin_user(session_factory) -> User:  # noqa: F821
    from app.models.enums import UserRole

    return await _create_user(session_factory, email="admin@uni.edu", role=UserRole.ADMIN)


@pytest_asyncio.fixture
async def viewer_user(session_factory) -> User:  # noqa: F821
    from app.models.enums import UserRole

    return await _create_user(session_factory, email="student@uni.edu", role=UserRole.STUDENT)


# --- ASGI API client (shares the in-memory DB via dependency override) ------


@pytest.fixture
def fake_storage() -> FakeMinioClient:
    return FakeMinioClient()


@pytest.fixture
def fake_arq() -> FakeArqPool:
    return FakeArqPool()


@pytest_asyncio.fixture
async def api_client(
    engine, session_factory, fake_storage: FakeMinioClient, fake_arq: FakeArqPool
) -> AsyncIterator[AsyncClient]:  # noqa: F821
    from app.core.arq import get_arq_pool
    from app.core.config import get_settings
    from app.core.storage import get_storage_client
    from app.db.session import get_session
    from app.main import create_app
    from httpx import ASGITransport, AsyncClient

    get_settings.cache_clear()
    app = create_app()

    async def _override_get_session() -> AsyncIterator[AsyncSession]:  # noqa: F821
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    from app.core.dependencies import get_session_factory

    app.dependency_overrides[get_session] = _override_get_session
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_storage_client] = lambda: fake_storage
    app.dependency_overrides[get_arq_pool] = lambda: fake_arq
    # Query embedding (Phase 5 retrieval) uses the deterministic fake provider,
    # so API tests never load BGE-M3's weights.
    from app.core.dependencies import (
        get_embedding_provider,
        get_llm_provider,
        get_reranker_provider,
    )

    from tests.embedding_fixtures import FakeEmbeddingProvider
    from tests.generation_fixtures import FakeLLMProvider
    from tests.reranking_fixtures import FakeCrossEncoderProvider

    app.dependency_overrides[get_embedding_provider] = lambda: FakeEmbeddingProvider()
    # Reranking (Phase 6) uses the deterministic fake cross-encoder, so API tests
    # never load bge-reranker-v2-m3's weights.
    app.dependency_overrides[get_reranker_provider] = lambda: FakeCrossEncoderProvider()
    # Grounded generation (Phase 8) uses the deterministic fake LLM, so API tests
    # never call a real model/provider.
    app.dependency_overrides[get_llm_provider] = lambda: FakeLLMProvider()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()


def auth_headers(user) -> dict[str, str]:
    """Build the temporary actor header for a seeded user."""
    return {"X-Actor-Id": str(user.id)}


def new_uuid() -> str:
    return str(uuid.uuid4())


def pdf_upload_file(filename: str = "policy.pdf", *, unique: str | None = None) -> dict:
    """An httpx `files=` mapping carrying a valid, magic-byte-correct PDF.
    Pass `unique` (e.g. a per-call uuid) to avoid duplicate-checksum
    collisions when a test uploads more than one version."""
    return {"file": (filename, fake_pdf_bytes(unique=unique), PDF_MIME)}
