"""Temporal worker for ingestion workflows."""

import asyncio
import logging
from temporalio import worker
from temporalio.client import Client

from app.ingestion.workflows.document_ingestion import DocumentIngestionWorkflow
from app.ingestion.activities import (
    store_file_activity,
    parse_document_activity,
    chunk_document_activity,
    embed_chunks_activity,
    upsert_vectors_activity,
    update_status_activity,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    # Connect to Temporal
    client = await Client.connect("localhost:7233")

    # Run the worker
    async with worker.Worker(
        client,
        task_queue="ingestion-tasks",
        workflows=[DocumentIngestionWorkflow],
        activities=[
            store_file_activity,
            parse_document_activity,
            chunk_document_activity,
            embed_chunks_activity,
            upsert_vectors_activity,
            update_status_activity,
        ],
    ):
        logger.info("Worker started, awaiting tasks...")
        await asyncio.Future()  # run forever


if __name__ == "__main__":
    asyncio.run(main())