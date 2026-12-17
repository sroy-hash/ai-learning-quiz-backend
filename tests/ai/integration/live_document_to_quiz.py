import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from app.ai.ingestion.pipeline import ingest_document
from app.ai.ingestion.repository import (
    DocumentForIngestion,
    FakeDocumentRepository,
    FakeChunkRepository,
)
from app.ai.ingestion.types import DocumentStatus
from app.ai.quiz.pipeline import generate_quiz
from app.ai.quiz.llm_adapter import QuizLLMAdapter

from tests.ai.quiz.fakes import FakeQuizRepository
from tests.ai.integration.repositories import InMemoryTopicRetriever


async def main():

    org_id = uuid4()
    course_id = uuid4()
    topic_id = uuid4()
    tutor_id = uuid4()
    document_id = str(uuid4())

    with TemporaryDirectory() as directory:

        file_path = Path(directory) / "python_basics.txt"

        file_path.write_text(
            "Python is a programming language. "
            "The def keyword defines functions. "
            "The return keyword returns a value from a function. "
            "The import keyword imports modules. "
            "The class keyword defines a class."
        )

        doc_repo = FakeDocumentRepository()
        chunk_repo = FakeChunkRepository()
        quiz_repo = FakeQuizRepository()

        doc_repo.add(
            DocumentForIngestion(
                document_id=document_id,
                org_id=str(org_id),
                course_id=str(course_id),
                file_path=str(file_path),
            )
        )

        print("\n1. Running ingestion...")

        result = await ingest_document(
            document_id,
            doc_repo=doc_repo,
            chunk_repo=chunk_repo,
            chunk_tokens=100,
            chunk_overlap=10,
        )

        print(result.model_dump_json(indent=2))

        assert result.status == DocumentStatus.READY, result.error_message

        stored = chunk_repo.chunks_by_document[document_id]

        print("Embedding dimensions:", len(stored[0].embedding))

        print("\n2. Retrieving topic chunks...")

        retriever = InMemoryTopicRetriever(
            doc_repo,
            chunk_repo,
            {document_id: topic_id},
        )

        chunks = await retriever.get_topic_chunks(
            org_id, course_id, [topic_id]
        )

        print("Retrieved chunks:", len(chunks))

        print("\n3. Generating quiz using Ollama...")

        quiz_id = await generate_quiz(
            org_id=org_id,
            course_id=course_id,
            created_by=tutor_id,
            topic_ids=[topic_id],
            mcq_count=1,
            fill_blank_count=0,
            difficulty="easy",
            retriever=retriever,
            llm=QuizLLMAdapter(org_id),
            repository=quiz_repo,
        )

        print("\n4. Quiz saved successfully")
        print("Quiz ID:", quiz_id)
        print("Status:", quiz_repo.quizzes[quiz_id]["status"])

        print(
            quiz_repo.quizzes[quiz_id]["quiz"]
            .model_dump_json(indent=2)
        )


if __name__ == "__main__":
    asyncio.run(main())
