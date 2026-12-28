# app/ai: owned by the AI team. The backend imports entry points only and never edits this package.

| Entry point | Called by | Input | Output |
|---|---|---|---|
| Ingest | worker, `ingest` job | document_id | chunk count, or error message |
| Generate quiz | worker, `quiz_generation` job | course, topics, counts, difficulty | quiz_id |
| Regenerate question | worker, `quiz_generation` job | quiz, question, optional hint | replaced question |
| Generate assignment | worker, `assignment_generation` job | course, topics, task count | assignment_id |
| Grade submission | worker, `grading` job | submission_id | AI grade on the submission |
| Retrieve | search endpoint, tutor | query, course, mode | ranked chunks |
| Tutor answer | streaming endpoint | conversation, message | token, citations, done events |

Names and payloads are agreed with B3 in days 1-2 (Backend Team Guide, job table).
