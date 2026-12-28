# AI ↔ Backend Contracts (Single-Organisation v2)

All contracts below reflect the confirmed single-organisation architecture defined by `docs/project-reference/01_schema.sql` (Nisum). There are **no** `org_id`, `organization_id`, or `organisation_id` parameters anywhere in the AI or backend interfaces.

## Shared LLM (`app/ai/llm/`)

- `chat(messages, *, model=None, response_model=None, temperature=0.0, caller=None, course_id=None) -> ChatResult`
- `chat_stream(messages, *, model=None, temperature=0.0, caller=None, course_id=None) -> AsyncIterator[str]`
- `embed(texts, *, model=None, caller=None, course_id=None) -> EmbeddingResult`
- `UsageRecord` records `course_id: str | None = None`, `caller`, `model`, `prompt_tokens`, `completion_tokens`, `duration_ms`, `success`, `error`.
- `app/repositories/usage.py:map_caller_to_kind(caller, call_type)` maps internal callers strictly onto the 7 DB `usage_events.kind` values: `embedding`, `rerank`, `quiz_generation`, `assignment_generation`, `grading`, `tutor`, `evaluation`.

## Document Ingestion (`app/ai/ingestion/`)

- `DocumentForIngestion(document_id: str, course_id: str, file_path: str)`
- `ingest_document(document_id, *, doc_repo, chunk_repo, chunk_tokens, chunk_overlap, injection_classifier=None) -> IngestResult`
- `UploadInjectionClassifierProtocol.is_suspicious(chunk_text, *, course_id: str) -> bool`

## Retrieval (`app/ai/retrieval/`)

- `ChunkRepositoryProtocol`:
  - `keyword_search(*, course_id: UUID, query: str, limit: int)`
  - `semantic_search(*, course_id: UUID, query_embedding: Sequence[float], limit: int)`
- `EmbeddingClientProtocol.embed_query(text, *, course_id: UUID, user_id: UUID | None = None)`
- `HybridRetriever.retrieve(*, course_id: UUID, query: str, mode="hybrid", top_k=None, min_score=None, user_id=None)`
- `HybridTutorRetrieverAdapter.__call__(query: str, course_id: str) -> list[ContextChunk]`
- `TopicChunkRepositoryProtocol.get_chunks_for_topics(*, course_id: UUID, topic_ids: Sequence[UUID])`
- `TopicRetrieverAdapter.get_topic_chunks(course_id: UUID, topic_ids: list[UUID]) -> list[SourceChunk]`

## Quiz Generation (`app/ai/quiz/`)

- `QuizLLMAdapter(course_id: UUID)`
- `LLMModuleQuizJudge(course_id: UUID, *, caller="quiz_judge")`
- `generate_quiz(course_id, created_by, topic_ids, mcq_count, fill_blank_count, difficulty, *, retriever, llm, repository, language="en", split_mixed_batches=False, generation_batch_size=None, semantic_judge=None, enable_semantic_validation=True) -> UUID`
- `regenerate_question(*, course_id, question, chunks, accepted_questions=None, existing_embeddings=None, difficulty="medium", hint=None, language="en", llm, semantic_judge=None, enable_semantic_validation=True, max_attempts=2, duplicate_threshold=0.90)`
- `QuizRepository`:
  - `get_existing_question_embeddings(course_id: UUID) -> list[list[float]]`
  - `save_quiz(course_id: UUID, created_by: UUID, difficulty: str, quiz: GeneratedQuiz, embeddings: list[list[float]]) -> UUID`

## Assignments & Grading (`app/ai/assignments/`)

- `AssignmentLLMAdapter(course_id: UUID)`
- `generate_assignment(*, course_id, created_by, topic_ids, task_count, difficulty, learning_objectives, retriever, llm, repository=None, rubric=None, language="en")`
- `evaluate_assignment_submission(*, course_id, assignment_id, submission_id, assignment, submission_text, llm, repository=None)`
- `AssignmentRepository.save_assignment(*, course_id, created_by, assignment, status="draft") -> UUID`
- `AssignmentRepository.save_evaluation_feedback(*, course_id, assignment_id, submission_id, evaluation) -> UUID`

## AI Tutor (`app/ai/tutor/`)

- `Retriever = Callable[[str, str], Awaitable[List[ContextChunk]]]` (`(query, course_id)`)
- `make_llm(course_id, *, caller="tutor", temperature=0.0)`
- `make_grounding_checker(course_id, *, caller="tutor_grounding")`
- `make_stream_llm(course_id, *, caller="tutor_stream", temperature=0.0)`
- `run_tutor(*, course_id, question, retriever, llm, history=None, memory_summary=None, conversation_id=None, conversation_repo=None, grounding_checker=None, require_grounding=True, summarize_overflow=False) -> TutorResult`
- `stream_tutor(...) -> AsyncIterator[TutorEvent]` (buffered, validated `token`, `citations`, `done`)
- `ConversationRepository`: `get_history(*, course_id, conversation_id)`, `get_summary(*, course_id, conversation_id)`, `save_turn(*, course_id, conversation_id, user_message, assistant_message, citations, grounded=True, guardrail_flags=None, summary=None)`

## MCP Server (`app/ai/mcp_server/`)

- `MCPPrincipal(user_id: UUID, role: Literal["super_admin", "admin", "trainer", "learner"], allowed_course_ids: frozenset[UUID])`
- `PublishedQuizRepositoryProtocol.list_published_quizzes(*, course_id: UUID)`
- `CourseTopicsRepositoryProtocol.list_topics(*, course_id: UUID)`
