"""Document ingestion workflow.

The workflow orchestrates the ingestion pipeline. It expects to receive a
document_id that already has a row in the documents table (created by the
admin upload endpoint). Each stage writes a progress_message so the admin
UI can show what is happening.
"""

from datetime import timedelta
from typing import Any, Dict

from temporalio import workflow

# Import activities for typing (not executed in workflow)
with workflow.unsafe.imports_passed_through():
    from app.ingestion.activities import (
        chunk_document_activity,
        embed_chunks_activity,
        mark_failed_activity,
        mark_indexed_activity,
        parse_document_activity,
        store_file_activity,
        upsert_vectors_activity,
    )


@workflow.defn
class DocumentIngestionWorkflow:
    """Workflow to ingest a document through parsing, chunking, embedding, and indexing."""

    @workflow.run
    async def run(self, input: Dict[str, Any]) -> Dict[str, Any]:
        document_id = input["document_id"]
        filename = input["filename"]
        file_data = input.get("file_data")
        storage_path = input.get("storage_path")
        department = input.get("department")
        tier_level = input.get("tier_level")
        uploaded_by = input.get("uploaded_by")
        is_reindex = bool(input.get("reindex"))

        embedding_model_version = input.get("embedding_model_version", "bge-large-en-v1.5")

        try:
            # 1. Store file (skip if reindexing an existing on-disk file)
            if file_data is not None and not is_reindex:
                store_result = await workflow.execute_activity(
                    store_file_activity,
                    args=[
                        document_id,
                        file_data,
                        filename,
                        department,
                        tier_level,
                        uploaded_by,
                    ],
                    start_to_close_timeout=timedelta(minutes=5),
                )
                storage_path = store_result["storage_path"]
            elif storage_path is None:
                raise ValueError("storage_path is required for reindex")

            # 2. Parse
            parse_result = await workflow.execute_activity(
                parse_document_activity,
                args=[document_id, storage_path],
                start_to_close_timeout=timedelta(minutes=5),
            )
            text = parse_result["text"]
            metadata = parse_result["metadata"]

            # 3. Chunk
            chunks = await workflow.execute_activity(
                chunk_document_activity,
                args=[document_id, text, metadata],
                start_to_close_timeout=timedelta(minutes=5),
            )

            # 4. Embed
            embeddings = await workflow.execute_activity(
                embed_chunks_activity,
                args=[document_id, chunks],
                start_to_close_timeout=timedelta(minutes=5),
            )

            # 5. Upsert
            chunk_count = await workflow.execute_activity(
                upsert_vectors_activity,
                args=[
                    document_id,
                    filename,
                    chunks,
                    embeddings,
                    department,
                    tier_level,
                ],
                start_to_close_timeout=timedelta(minutes=5),
            )

            # 6. Mark indexed
            await workflow.execute_activity(
                mark_indexed_activity,
                args=[document_id, chunk_count, embedding_model_version],
                start_to_close_timeout=timedelta(seconds=30),
            )

            return {
                "document_id": document_id,
                "status": "indexed",
                "chunk_count": chunk_count,
            }

        except Exception as exc:
            error_msg = f"{type(exc).__name__}: {exc}"
            try:
                await workflow.execute_activity(
                    mark_failed_activity,
                    args=[document_id, error_msg],
                    start_to_close_timeout=timedelta(seconds=30),
                )
            except Exception:
                # Even marking failed failed — nothing more we can do here.
                pass
            raise
