"""Corpus seeder for benchmarking retrieval (Phase 5.5).

Bulk inserts mock documents, versions, and chunks with correct fields and pre-computed
fake embeddings so they can be retrieved deterministically by the FakeEmbeddingProvider.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tests.embedding_fixtures import fake_dense, fake_sparse

from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.enums import ChunkType, LifecycleStatus, ProcessingStatus, SourceType
from app.models.user import User


def get_embedding_checksum(text: str) -> str:
    """Matches app.embedding.inputs.embedding_checksum."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


async def get_or_create_benchmark_user(session: AsyncSession) -> User:
    """Ensure at least one admin user exists for created_by FK."""
    stmt = select(User).limit(1)
    user = (await session.execute(stmt)).scalar()
    if not user:
        user = User(
            id=uuid.uuid4(),
            email="benchmark-admin@university.edu",
            full_name="Benchmark Administrator",
            role="admin",
            is_active=True,
        )
        session.add(user)
        await session.flush()
    return user


async def seed_benchmark_corpus(
    session: AsyncSession,
    institution_id: uuid.UUID,
    num_documents: int = 100,
    wrong_tenant_id: uuid.UUID | None = None,
) -> dict[str, list[uuid.UUID]]:
    """Seed documents and chunks with various states.

    Returns a dictionary of created chunk IDs categorized by role (active, superseded, wrong_tenant, etc.).
    """
    user = await get_or_create_benchmark_user(session)
    wt_id = wrong_tenant_id or uuid.UUID(int=999)

    created_ids: dict[str, list[uuid.UUID]] = {
        "active": [],
        "superseded": [],
        "retired": [],
        "draft": [],
        "expired": [],
        "wrong_tenant": [],
    }

    # Standard topics for generation
    topics = [
        (
            "Attendance Rules",
            "Students must maintain 75% attendance to write the end-semester examinations. Medical leave allows 65% minimum.",
            SourceType.REGULATION,
            "academic",
        ),
        (
            "End Semester Exam Fees",
            "The fees for end semester examinations must be paid by November 15. The fee is INR 2000.",
            SourceType.FEE_SCHEDULE,
            "accounts",
        ),
        (
            "Scholarship Eligibility",
            "The merit scholarship requires maintaining a CGPA of 9.0 or above with no backlog or active disciplinary action.",
            SourceType.POLICY,
            "academic",
        ),
        (
            "Hostel Mess Dues",
            "Mess dues must be cleared by the 5th of every month. Non-payment results in hostel dining room suspension.",
            SourceType.POLICY,
            "hostel",
        ),
        (
            "Transport Bus Permits",
            "Bus permit challans can be obtained from block-a admin block. The pass must be renewed every semester.",
            SourceType.CIRCULAR,
            "transport",
        ),
        (
            "Transfer Certificate NOC",
            "To receive a transfer certificate, students must get a no dues clearance from the COE, library, and accounts.",
            SourceType.NOTICE,
            "admin",
        ),
        (
            "Academic Calendar Deadlines",
            "Registration for the autumn semester begins on July 15 and ends on July 22. Late fees apply after.",
            SourceType.CIRCULAR,
            "admin",
        ),
        (
            "Re-evaluation Regulations",
            "Students unsatisfied with grades can apply for answer sheet re-evaluation / rechecking within 10 days of results.",
            SourceType.REGULATION,
            "academic",
        ),
        (
            "On-Duty (OD) Leave",
            "On-duty leave (OD) for sports or cultural events must be approved by the HOD and submitted to the COE.",
            SourceType.POLICY,
            "academic",
        ),
        (
            "ERP Portal Login",
            "The university ERP portal accounts are managed by the IT helpdesk. Student password resets require ID proof.",
            SourceType.NOTICE,
            "admin",
        ),
    ]

    base_time = datetime.now(UTC)

    # Let's seed the requested number of documents
    for i in range(num_documents):
        # Pick topic circularly
        title_base, content_base, src_type, dept = topics[i % len(topics)]
        title = f"{title_base} Vol {i // len(topics) + 1}"

        # Decide the status configuration to seed various governance states
        # 1. First 5% -> Superseded document version
        # 2. Next 5% -> Retired document version
        # 3. Next 5% -> Draft document version
        # 4. Next 5% -> Future effective date (expired/not yet active)
        # 5. Next 5% -> Wrong tenant
        # 6. Remaining 75% -> Active live documents

        pct = (i * 100) // num_documents

        if pct < 5:
            # Superseded: Create V1 (superseded) and V2 (active)
            doc = Document(
                id=uuid.uuid4(),
                title=f"[OLD] {title}",
                source_type=src_type,
                priority_tier=3,
                institution_id=institution_id,
                department=dept,
                language="en",
                created_by=user.id,
            )
            session.add(doc)
            await session.flush()

            # V1 (superseded)
            v1 = DocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                version_number=1,
                lifecycle_status=LifecycleStatus.SUPERSEDED,
                effective_date=base_time - timedelta(days=60),
                publication_date=base_time - timedelta(days=60),
                file_path=f"documents/{doc.id}/v1.pdf",
                original_filename="rules_v1.pdf",
                mime_type="application/pdf",
                checksum="checksum1_" + str(i),
                file_size=5000,
                processing_status=ProcessingStatus.READY_FOR_RETRIEVAL,
                raw_text=f"Superseded regulatory content: {content_base}",
                uploaded_by=user.id,
            )
            session.add(v1)
            await session.flush()

            # V2 (active)
            v2 = DocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                version_number=2,
                lifecycle_status=LifecycleStatus.ACTIVE,
                effective_date=base_time - timedelta(days=30),
                publication_date=base_time - timedelta(days=30),
                file_path=f"documents/{doc.id}/v2.pdf",
                original_filename="rules_v2.pdf",
                mime_type="application/pdf",
                checksum="checksum2_" + str(i),
                file_size=5500,
                processing_status=ProcessingStatus.READY_FOR_RETRIEVAL,
                raw_text=f"Active regulatory content: {content_base}",
                uploaded_by=user.id,
            )
            session.add(v2)
            await session.flush()

            # Update v1 superseded_by
            v1.superseded_by = v2.id

            # Add V1 chunks (superseded)
            c1 = _create_mock_chunk(v1, doc, 0, f"SUPERSEDED: {content_base}", dept)
            session.add(c1)
            created_ids["superseded"].append(c1.id)

            # Add V2 chunks (active)
            c2 = _create_mock_chunk(v2, doc, 0, f"ACTIVE: {content_base}", dept)
            session.add(c2)
            created_ids["active"].append(c2.id)

        elif pct < 10:
            # Retired
            doc = Document(
                id=uuid.uuid4(),
                title=f"[RETIRED] {title}",
                source_type=src_type,
                priority_tier=4,
                institution_id=institution_id,
                department=dept,
                language="en",
                created_by=user.id,
            )
            session.add(doc)
            await session.flush()

            v = DocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                version_number=1,
                lifecycle_status=LifecycleStatus.RETIRED,
                effective_date=base_time - timedelta(days=30),
                publication_date=base_time - timedelta(days=30),
                file_path=f"documents/{doc.id}/v1.pdf",
                original_filename="retired.pdf",
                mime_type="application/pdf",
                checksum="checksum_ret_" + str(i),
                file_size=4000,
                processing_status=ProcessingStatus.READY_FOR_RETRIEVAL,
                raw_text=f"Retired policy content: {content_base}",
                uploaded_by=user.id,
            )
            session.add(v)
            await session.flush()

            c = _create_mock_chunk(v, doc, 0, f"RETIRED: {content_base}", dept)
            session.add(c)
            created_ids["retired"].append(c.id)

        elif pct < 15:
            # Draft
            doc = Document(
                id=uuid.uuid4(),
                title=f"[DRAFT] {title}",
                source_type=src_type,
                priority_tier=2,
                institution_id=institution_id,
                department=dept,
                language="en",
                created_by=user.id,
            )
            session.add(doc)
            await session.flush()

            v = DocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                version_number=1,
                lifecycle_status=LifecycleStatus.DRAFT,
                effective_date=base_time - timedelta(days=10),
                publication_date=None,
                file_path=f"documents/{doc.id}/draft.pdf",
                original_filename="draft.pdf",
                mime_type="application/pdf",
                checksum="checksum_draft_" + str(i),
                file_size=4500,
                processing_status=ProcessingStatus.READY_FOR_EMBEDDING,
                raw_text=f"Draft content: {content_base}",
                uploaded_by=user.id,
            )
            session.add(v)
            await session.flush()

            c = _create_mock_chunk(
                v, doc, 0, f"DRAFT: {content_base}", dept, lifecycle_status=LifecycleStatus.DRAFT
            )
            session.add(c)
            created_ids["draft"].append(c.id)

        elif pct < 20:
            # Expired / Future effective date
            doc = Document(
                id=uuid.uuid4(),
                title=f"[FUTURE] {title}",
                source_type=src_type,
                priority_tier=3,
                institution_id=institution_id,
                department=dept,
                language="en",
                created_by=user.id,
            )
            session.add(doc)
            await session.flush()

            v = DocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                version_number=1,
                lifecycle_status=LifecycleStatus.ACTIVE,
                effective_date=base_time + timedelta(days=30),  # Not yet effective!
                publication_date=base_time - timedelta(days=1),
                file_path=f"documents/{doc.id}/v1.pdf",
                original_filename="future_effective.pdf",
                mime_type="application/pdf",
                checksum="checksum_fut_" + str(i),
                file_size=6000,
                processing_status=ProcessingStatus.READY_FOR_RETRIEVAL,
                raw_text=f"Future policy content: {content_base}",
                uploaded_by=user.id,
            )
            session.add(v)
            await session.flush()

            c = _create_mock_chunk(
                v, doc, 0, f"FUTURE: {content_base}", dept, effective_date=v.effective_date
            )
            session.add(c)
            created_ids["expired"].append(c.id)

        elif pct < 25:
            # Wrong tenant isolation test
            doc = Document(
                id=uuid.uuid4(),
                title=f"[TENANT-B] {title}",
                source_type=src_type,
                priority_tier=3,
                institution_id=wt_id,
                department=dept,
                language="en",
                created_by=user.id,
            )
            session.add(doc)
            await session.flush()

            v = DocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                version_number=1,
                lifecycle_status=LifecycleStatus.ACTIVE,
                effective_date=base_time - timedelta(days=15),
                publication_date=base_time - timedelta(days=15),
                file_path=f"documents/{doc.id}/v1.pdf",
                original_filename="tenant_b.pdf",
                mime_type="application/pdf",
                checksum="checksum_wt_" + str(i),
                file_size=5000,
                processing_status=ProcessingStatus.READY_FOR_RETRIEVAL,
                raw_text=f"Wrong tenant content: {content_base}",
                uploaded_by=user.id,
            )
            session.add(v)
            await session.flush()

            c = _create_mock_chunk(
                v, doc, 0, f"WRONG TENANT: {content_base}", dept, institution_id=wt_id
            )
            session.add(c)
            created_ids["wrong_tenant"].append(c.id)

        else:
            # Normal active document
            doc = Document(
                id=uuid.uuid4(),
                title=title,
                source_type=src_type,
                priority_tier=2,
                institution_id=institution_id,
                department=dept,
                language="en",
                created_by=user.id,
            )
            session.add(doc)
            await session.flush()

            v = DocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                version_number=1,
                lifecycle_status=LifecycleStatus.ACTIVE,
                effective_date=base_time - timedelta(days=20),
                publication_date=base_time - timedelta(days=20),
                file_path=f"documents/{doc.id}/v1.pdf",
                original_filename="v1.pdf",
                mime_type="application/pdf",
                checksum="checksum_act_" + str(i),
                file_size=5000,
                processing_status=ProcessingStatus.READY_FOR_RETRIEVAL,
                raw_text=content_base,
                uploaded_by=user.id,
            )
            session.add(v)
            await session.flush()

            # Create a few chunks (e.g. 2 chunks per active document to test search diversity)
            c1 = _create_mock_chunk(v, doc, 0, f"{title}. {content_base}", dept)
            session.add(c1)
            created_ids["active"].append(c1.id)

            c2 = _create_mock_chunk(
                v,
                doc,
                1,
                f"Detailed procedure for {title_base.lower()}: ensure all requirements are satisfied.",
                dept,
            )
            session.add(c2)
            created_ids["active"].append(c2.id)

    await session.commit()
    return created_ids


def _create_mock_chunk(
    version: DocumentVersion,
    document: Document,
    index: int,
    content: str,
    department: str,
    lifecycle_status: LifecycleStatus | None = None,
    effective_date: datetime | None = None,
    institution_id: uuid.UUID | None = None,
) -> Chunk:
    """Helper to create a chunk and precompute fake embeddings matching the deterministic hashing."""
    unique_content = f"{content} (Ref: {document.id}, Index: {index})"
    heading_path = ["Rules", document.title]
    text_to_embed = f"Rules > {document.title}\n\n{unique_content}"

    chunk = Chunk(
        id=uuid.uuid4(),
        document_id=document.id,
        document_version_id=version.id,
        chunk_index=index,
        section_path=f"1.{index}",
        section_heading="Rules",
        parent_section=None,
        heading_path=heading_path,
        chunk_type=ChunkType.PARAGRAPH,
        content=unique_content,
        start_element=index,
        end_element=index,
        page_start=1,
        page_end=1,
        references_section=["1.0"],
        institution_id=institution_id or document.institution_id,
        department=department,
        language="en",
        source_priority=document.priority_tier,
        effective_date=effective_date or version.effective_date,
        lifecycle_status_at_ingest=lifecycle_status or version.lifecycle_status,
        char_count=len(unique_content),
        token_estimate=max(1, len(unique_content) // 4),
        content_hash=hashlib.sha256(unique_content.encode("utf-8")).hexdigest(),
        # Precomputed embedding
        dense_embedding=fake_dense(text_to_embed),
        sparse_embedding=fake_sparse(text_to_embed),
        embedding_model="fake-model",
        embedding_version="1",
        embedded_at=datetime.now(UTC),
        token_count=max(1, len(text_to_embed) // 4),
        embedding_checksum=get_embedding_checksum(text_to_embed),
    )
    return chunk
