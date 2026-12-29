"""Create the embeddings of existing chunks again, with the embedding model in .env.

    python -m scripts.reembed_chunks COURSE_ID            # only shows what is there
    python -m scripts.reembed_chunks COURSE_ID --apply    # writes the new embeddings

Needed when the chunks were inserted by hand with placeholder embeddings, or after changing the embedding model:
search compares vectors, so the chunks and the questions must use the same model. Texts are not changed.
"""

import argparse
import asyncio
from uuid import UUID

from sqlalchemy import func, select

from app.ai.llm import embed
from app.core.database import SessionFactory
from app.models.content import Document, DocumentChunk

BATCH = 16


async def main(course_id: UUID, apply: bool) -> None:
    async with SessionFactory() as session:
        statuses = await session.execute(
            select(Document.status, func.count()).where(Document.course_id == course_id).group_by(Document.status)
        )
        print("Documents by status (only 'ready' ones are searched):", {status: n for status, n in statuses})
        chunks = list(await session.scalars(
            select(DocumentChunk).where(DocumentChunk.course_id == course_id).order_by(DocumentChunk.id)
        ))
        empty = sum(1 for chunk in chunks if not any(chunk.embedding))
        print(f"{len(chunks)} chunks, {empty} with an all-zero placeholder embedding")
        if not apply:
            print("Nothing changed. Add --apply to create the embeddings again.")
            return
        for start in range(0, len(chunks), BATCH):
            batch = chunks[start : start + BATCH]
            result = await embed([c.content for c in batch], caller="ingestion", course_id=str(course_id))
            for chunk, vector in zip(batch, result.vectors, strict=True):
                chunk.embedding = vector
        await session.commit()  # all or nothing: a mix of two models would make search worse
        print(f"Updated {len(chunks)} chunks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("course_id", type=UUID)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.course_id, args.apply))
