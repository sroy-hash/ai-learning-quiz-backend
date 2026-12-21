# Backend API Test Matrix

Run ID: `76c17e1d` (all synthetic records prefixed `e2e_test_76c17e1d_` and cleaned up in dependency-safe order; all **26** baseline table row counts verified unchanged).

| Metric | Count |
|---|---|
| OpenAPI operations discovered | 75 |
| OpenAPI operations exercised live in this E2E run | 56 |
| Total live E2E assertions executed | 106 |
| Passed | 106 |
| Failed | 0 |
| Skipped | 0 |

## Live E2E Test Cases

| ID | Category | Actor | Method | Endpoint | Scenario | Expected | Actual | Status |
|---|---|---|---|---|---|---|---|---|
| E2E-001 | `openapi` | `public` | `GET` | `/` | Root endpoint alive | 200 | 200 | **PASS** |
| E2E-002 | `db` | `public` | `GET` | `/health` | Health + live Supabase DB check | 200 connected | 200 connected | **PASS** |
| E2E-003 | `auth` | `public` | `POST` | `/api/v1/auth/signup` | Signup forces learner role & hides password_hash | 201 role=learner | 201 role=learner | **PASS** |
| E2E-004 | `security` | `system` | `POST` | `/api/v1/auth/signup` | Password stored as valid Argon2id hash | argon2id verified | prefix=$argon2id$ | **PASS** |
| E2E-005 | `validation` | `public` | `POST` | `/api/v1/auth/signup` | Duplicate email rejected | 409 | 409 | **PASS** |
| E2E-006 | `validation` | `public` | `POST` | `/api/v1/auth/signup` | Invalid email + short password rejected | 422 | 422 | **PASS** |
| E2E-007 | `auth` | `public` | `POST` | `/api/v1/auth/login` | Valid login returns Bearer JWT | 200 bearer | 200 | **PASS** |
| E2E-008 | `auth` | `public` | `POST` | `/api/v1/auth/login` | Wrong password rejected generically | 401 generic | 401 | **PASS** |
| E2E-009 | `auth` | `public` | `POST` | `/api/v1/auth/login` | Nonexistent email rejected generically | 401 generic | 401 | **PASS** |
| E2E-010 | `auth` | `expired_jwt` | `GET` | `/api/v1/courses` | Expired JWT rejected | 401 | 401 | **PASS** |
| E2E-011 | `auth` | `invalid_jwt` | `GET` | `/api/v1/courses` | Invalid JWT rejected | 401 | 401 | **PASS** |
| E2E-012 | `auth` | `inactive_user` | `POST` | `/api/v1/auth/login` | Inactive test user rejected | 403 | 403 | **PASS** |
| E2E-013 | `rbac` | `learner` | `PATCH` | `/api/v1/users/{user_id}/role` | Learner cannot change own role | 403 | 403 | **PASS** |
| E2E-014 | `rbac` | `trainer` | `PATCH` | `/api/v1/users/{user_id}/role` | Trainer cannot change roles | 403 | 403 | **PASS** |
| E2E-015 | `rbac` | `admin` | `PATCH` | `/api/v1/users/{user_id}/role` | Admin cannot assign super_admin | 403 | 403 | **PASS** |
| E2E-016 | `rbac` | `admin` | `PATCH` | `/api/v1/users/{user_id}/role` | Admin promotes test learner -> trainer | 200 trainer | 200 trainer | **PASS** |
| E2E-017 | `rbac` | `super_admin` | `PATCH` | `/api/v1/users/{user_id}/role` | Super Admin resets test user -> learner | 200 learner | 200 learner | **PASS** |
| E2E-018 | `rbac` | `unauth` | `POST` | `/api/v1/organizations` | Unauth blocked from org create | 401 | 401 | **PASS** |
| E2E-019 | `rbac` | `admin` | `POST` | `/api/v1/organizations` | admin blocked from org create | 403 | 403 | **PASS** |
| E2E-020 | `rbac` | `trainer` | `POST` | `/api/v1/organizations` | trainer blocked from org create | 403 | 403 | **PASS** |
| E2E-021 | `rbac` | `learner` | `POST` | `/api/v1/organizations` | learner blocked from org create | 403 | 403 | **PASS** |
| E2E-022 | `crud` | `super_admin` | `POST` | `/api/v1/organizations` | Create organization live | 201 | 201 | **PASS** |
| E2E-023 | `validation` | `super_admin` | `POST` | `/api/v1/organizations` | Duplicate slug rejected | 409 | 409 | **PASS** |
| E2E-024 | `validation` | `super_admin` | `POST` | `/api/v1/organizations` | Invalid slug rejected | 422 | 422 | **PASS** |
| E2E-025 | `validation` | `super_admin` | `POST` | `/api/v1/organizations` | Invalid plan rejected | 422 | 422 | **PASS** |
| E2E-026 | `crud` | `super_admin` | `GET` | `/api/v1/organizations` | List organizations live | 200 | 200 total=2 | **PASS** |
| E2E-027 | `crud` | `super_admin` | `GET` | `/api/v1/organizations/{organization_id}` | Get created organization | 200 | 200 | **PASS** |
| E2E-028 | `error` | `super_admin` | `GET` | `/api/v1/organizations/{organization_id}` | Nonexistent org -> 404 | 404 | 404 | **PASS** |
| E2E-029 | `crud` | `super_admin` | `PATCH` | `/api/v1/organizations/{organization_id}` | Partial update org plan->pro | 200 pro | 200 pro | **PASS** |
| E2E-030 | `crud` | `super_admin` | `DELETE` | `/api/v1/organizations/{organization_id}` | Delete test organization | 204 | 204 | **PASS** |
| E2E-031 | `crud` | `trainer1` | `POST` | `/api/v1/courses` | Create course live | 201 | 201 | **PASS** |
| E2E-032 | `rbac` | `trainer2` | `GET` | `/api/v1/courses/{course_id}` | Cross-course trainer blocked | 404 | 404 | **PASS** |
| E2E-033 | `crud` | `trainer1` | `PATCH` | `/api/v1/courses/{course_id}` | Update own course | 200 | 200 | **PASS** |
| E2E-034 | `crud` | `trainer1` | `GET` | `/api/v1/courses` | List & filter own courses | 200 total=1 | 200 total=1 | **PASS** |
| E2E-035 | `crud` | `trainer1` | `POST` | `/api/v1/courses/{course_id}/topics` | Create topic | 201 | 201 | **PASS** |
| E2E-036 | `crud` | `trainer1` | `GET` | `/api/v1/courses/{course_id}/topics` | List topics | 200 len=1 | 200 | **PASS** |
| E2E-037 | `crud` | `trainer1` | `PATCH` | `/api/v1/topics/{topic_id}` | Update topic | 200 | 200 | **PASS** |
| E2E-038 | `crud` | `trainer1` | `POST` | `/api/v1/courses/{course_id}/enrollments` | Enroll test learner | 201 | 201 | **PASS** |
| E2E-039 | `crud` | `trainer1` | `GET` | `/api/v1/courses/{course_id}/enrollments` | List enrollments | 200 total=1 | 200 | **PASS** |
| E2E-040 | `documents` | `trainer1` | `POST` | `/api/v1/courses/{course_id}/documents` | Upload DOCX + queue ingest job | 202 + job_id | 202 | **PASS** |
| E2E-041 | `worker` | `worker` | `WORKER` | `job:ingest` | Worker extracts & chunks DOCX -> ready | status=ready | {'document_id': '572d35f9-e171-4289-961d-33bcce15d3a9', 'chunk_count': 1, 'page_count': None, 'status': 'ready'} | **PASS** |
| E2E-042 | `validation` | `trainer1` | `POST` | `/api/v1/courses/{course_id}/documents` | Reject unsupported .exe | 415 | 415 | **PASS** |
| E2E-043 | `documents` | `trainer1` | `GET` | `/api/v1/courses/{course_id}/documents` | List course documents | 200 total=1 | 200 | **PASS** |
| E2E-044 | `documents` | `trainer1` | `GET` | `/api/v1/documents/{document_id}/status` | Get doc status=ready | 200 ready | 200 ready | **PASS** |
| E2E-045 | `documents` | `trainer1` | `GET` | `/api/v1/documents/{document_id}/chunks` | List real chunks (seed doc read-only) | 200 total>=1 | 200 total=2 | **PASS** |
| E2E-046 | `ai` | `trainer1` | `POST` | `/api/v1/courses/{course_id}/search` | Debug retrieval search (keyword fallback) | 200 hits>=1 | 200 hits=1 | **PASS** |
| E2E-047 | `documents` | `trainer1` | `GET` | `/api/v1/documents/` | Legacy list docs (scoped) | 200 | 200 | **PASS** |
| E2E-048 | `documents` | `trainer1` | `GET` | `/api/v1/documents/{document_id}` | Legacy get doc metadata | 200 | 200 | **PASS** |
| E2E-049 | `validation` | `trainer1` | `POST` | `/api/v1/documents/{document_id}/retry` | Retry non-failed doc -> 409 | 409 | 409 | **PASS** |
| E2E-050 | `documents` | `trainer1` | `POST` | `/api/v1/documents/upload` | Legacy TXT upload | 201 | 201 | **PASS** |
| E2E-051 | `documents` | `trainer1` | `DELETE` | `/api/v1/documents/{document_id}` | Delete test doc + storage file | 204 | 204 | **PASS** |
| E2E-052 | `ai` | `trainer1` | `POST` | `/api/v1/courses/{course_id}/quizzes/generate` | Queue quiz_generation job | 202 | 202 | **PASS** |
| E2E-053 | `worker` | `worker` | `WORKER` | `job:quiz_generation` | Worker creates draft quiz | quiz_id returned | {'quiz_id': '78426bb5-fcd0-4d88-85d4-02cd6c0c677f', 'question_count': 2} | **PASS** |
| E2E-054 | `crud` | `trainer1` | `POST` | `/api/v1/courses/{course_id}/quizzes` | Create quiz | 201 | 201 | **PASS** |
| E2E-055 | `crud` | `trainer1` | `POST` | `/api/v1/quizzes/{quiz_id}/questions` | Add MCQ question | 201 | 201 | **PASS** |
| E2E-056 | `crud` | `trainer1` | `POST` | `/api/v1/quizzes/{quiz_id}/publish` | Publish valid quiz | 200 | 200 | **PASS** |
| E2E-057 | `crud` | `trainer1` | `GET` | `/api/v1/quizzes/{quiz_id}/export` | Export CSV | 200 | 200 | **PASS** |
| E2E-058 | `rbac` | `learner` | `GET` | `/api/v1/courses/{course_id}/quizzes` | Sees published quiz only | 200 total=1 | 200 total=1 | **PASS** |
| E2E-059 | `integration` | `learner` | `POST` | `/api/v1/quizzes/{quiz_id}/attempts` | Start shuffled attempt (answers hidden) | 201 | 201 | **PASS** |
| E2E-060 | `integration` | `learner` | `PUT` | `/api/v1/attempts/{attempt_id}/answers` | Save answer | 204 | 204 | **PASS** |
| E2E-061 | `integration` | `learner` | `POST` | `/api/v1/attempts/{attempt_id}/submit` | Submit & auto-mark 2/2 | 200 2/2 | 200 2.00/2.00 | **PASS** |
| E2E-062 | `validation` | `learner` | `POST` | `/api/v1/attempts/{attempt_id}/submit` | Double submit rejected | 409 | 409 | **PASS** |
| E2E-063 | `crud` | `learner` | `GET` | `/api/v1/attempts/{attempt_id}` | Read own submitted attempt | 200 | 200 | **PASS** |
| E2E-064 | `crud` | `learner` | `GET` | `/api/v1/me/attempts` | Own attempt history | 200 | 200 | **PASS** |
| E2E-065 | `crud` | `trainer1` | `GET` | `/api/v1/quizzes/{quiz_id}/attempts` | Trainer sees quiz attempts | 200 total=1 | 200 | **PASS** |
| E2E-066 | `crud` | `trainer1` | `POST` | `/api/v1/courses/{course_id}/assignments` | Create assignment | 201 | 201 | **PASS** |
| E2E-067 | `crud` | `trainer1` | `POST` | `/api/v1/assignments/{assignment_id}/publish` | Publish assignment | 200 | 200 | **PASS** |
| E2E-068 | `rbac` | `learner` | `GET` | `/api/v1/assignments/{assignment_id}` | Marking guide hidden (model_answer=None) | 200 None | 200 | **PASS** |
| E2E-069 | `integration` | `learner` | `POST` | `/api/v1/assignments/{assignment_id}/submissions` | Submit assignment + grading job | 201 | 201 | **PASS** |
| E2E-070 | `crud` | `trainer1` | `PATCH` | `/api/v1/submissions/{submission_id}/grade` | Trainer final grade override | 200 graded | 200 graded | **PASS** |
| E2E-071 | `crud` | `learner` | `POST` | `/api/v1/courses/{course_id}/tutor/conversations` | Create conversation | 201 | 201 | **PASS** |
| E2E-072 | `ai` | `learner` | `POST` | `/api/v1/tutor/conversations/{conversation_id}/messages` | SSE stream token/citations/done | 200 SSE | 200 ['citations', 'done', 'token'] | **PASS** |
| E2E-073 | `crud` | `learner` | `DELETE` | `/api/v1/tutor/conversations/{conversation_id}` | Delete conversation | 204 | 204 | **PASS** |
| E2E-074 | `analytics` | `trainer1` | `GET` | `/api/v1/analytics/quizzes/{quiz_id}` | Quiz analytics | 200 avg=2.0 | 200 avg=2.0 | **PASS** |
| E2E-075 | `analytics` | `trainer1` | `GET` | `/api/v1/analytics/courses/{course_id}/weak-topics` | Weak topics | 200 | 200 | **PASS** |
| E2E-076 | `analytics` | `learner` | `GET` | `/api/v1/me/progress` | Learner progress | 200 | 200 | **PASS** |
| E2E-077 | `analytics` | `admin` | `GET` | `/api/v1/analytics/usage` | Usage analytics | 200 | 200 | **PASS** |
| E2E-078 | `evaluation` | `trainer1` | `POST` | `/api/v1/courses/{course_id}/eval-cases` | Create eval case | 201 | 201 | **PASS** |
| E2E-079 | `evaluation` | `admin` | `POST` | `/api/v1/courses/{course_id}/evaluations` | Trigger eval run | 202 | 202 | **PASS** |
| E2E-080 | `worker` | `admin` | `GET` | `/api/v1/jobs/{job_id}` | Poll created job status | 200 | 200 | **PASS** |
| E2E-081 | `cleanup` | `system` | `DB` | `table:ai_jobs` | Baseline row count preserved | 5 | 5 | **PASS** |
| E2E-082 | `cleanup` | `system` | `DB` | `table:assignment_criteria` | Baseline row count preserved | 3 | 3 | **PASS** |
| E2E-083 | `cleanup` | `system` | `DB` | `table:assignments` | Baseline row count preserved | 1 | 1 | **PASS** |
| E2E-084 | `cleanup` | `system` | `DB` | `table:attempt_answers` | Baseline row count preserved | 42 | 42 | **PASS** |
| E2E-085 | `cleanup` | `system` | `DB` | `table:attempts` | Baseline row count preserved | 9 | 9 | **PASS** |
| E2E-086 | `cleanup` | `system` | `DB` | `table:courses` | Baseline row count preserved | 3 | 3 | **PASS** |
| E2E-087 | `cleanup` | `system` | `DB` | `table:document_chunks` | Baseline row count preserved | 12 | 12 | **PASS** |
| E2E-088 | `cleanup` | `system` | `DB` | `table:documents` | Baseline row count preserved | 5 | 5 | **PASS** |
| E2E-089 | `cleanup` | `system` | `DB` | `table:enrollments` | Baseline row count preserved | 22 | 22 | **PASS** |
| E2E-090 | `cleanup` | `system` | `DB` | `table:eval_cases` | Baseline row count preserved | 5 | 5 | **PASS** |
| E2E-091 | `cleanup` | `system` | `DB` | `table:evaluation_results` | Baseline row count preserved | 5 | 5 | **PASS** |
| E2E-092 | `cleanup` | `system` | `DB` | `table:evaluation_runs` | Baseline row count preserved | 1 | 1 | **PASS** |
| E2E-093 | `cleanup` | `system` | `DB` | `table:invitations` | Baseline row count preserved | 4 | 4 | **PASS** |
| E2E-094 | `cleanup` | `system` | `DB` | `table:organizations` | Baseline row count preserved | 1 | 1 | **PASS** |
| E2E-095 | `cleanup` | `system` | `DB` | `table:question_sources` | Baseline row count preserved | 5 | 5 | **PASS** |
| E2E-096 | `cleanup` | `system` | `DB` | `table:questions` | Baseline row count preserved | 9 | 9 | **PASS** |
| E2E-097 | `cleanup` | `system` | `DB` | `table:quizzes` | Baseline row count preserved | 3 | 3 | **PASS** |
| E2E-098 | `cleanup` | `system` | `DB` | `table:refresh_tokens` | Baseline row count preserved | 1 | 1 | **PASS** |
| E2E-099 | `cleanup` | `system` | `DB` | `table:submission_scores` | Baseline row count preserved | 12 | 12 | **PASS** |
| E2E-100 | `cleanup` | `system` | `DB` | `table:submissions` | Baseline row count preserved | 5 | 5 | **PASS** |
| E2E-101 | `cleanup` | `system` | `DB` | `table:topics` | Baseline row count preserved | 8 | 8 | **PASS** |
| E2E-102 | `cleanup` | `system` | `DB` | `table:tutor_conversations` | Baseline row count preserved | 4 | 4 | **PASS** |
| E2E-103 | `cleanup` | `system` | `DB` | `table:tutor_message_citations` | Baseline row count preserved | 3 | 3 | **PASS** |
| E2E-104 | `cleanup` | `system` | `DB` | `table:tutor_messages` | Baseline row count preserved | 8 | 8 | **PASS** |
| E2E-105 | `cleanup` | `system` | `DB` | `table:usage_events` | Baseline row count preserved | 30 | 30 | **PASS** |
| E2E-106 | `cleanup` | `system` | `DB` | `table:users` | Baseline row count preserved | 18 | 18 | **PASS** |

## OpenAPI Operations Not Repeated in `qa_final_e2e.py` (covered in earlier QA runs)

- `DELETE /api/v1/courses/{course_id}`
- `DELETE /api/v1/courses/{course_id}/enrollments/{user_id}`
- `DELETE /api/v1/quizzes/{quiz_id}`
- `DELETE /api/v1/quizzes/{quiz_id}/questions/{question_id}`
- `DELETE /api/v1/topics/{topic_id}`
- `GET /api/v1/assignments/{assignment_id}/submissions`
- `GET /api/v1/courses/{course_id}/assignments`
- `GET /api/v1/courses/{course_id}/eval-cases`
- `GET /api/v1/courses/{course_id}/tutor/conversations`
- `GET /api/v1/evaluations`
- `GET /api/v1/evaluations/{run_id}`
- `GET /api/v1/quizzes/{quiz_id}`
- `GET /api/v1/tutor/conversations/{conversation_id}`
- `POST /api/v1/courses/{course_id}/assignments/generate`
- `POST /api/v1/quizzes/{quiz_id}/questions/{question_id}/regenerate`
- `POST /api/v1/quizzes/{quiz_id}/unpublish`
- `PUT /api/v1/assignments/{assignment_id}`
- `PUT /api/v1/quizzes/{quiz_id}`
- `PUT /api/v1/quizzes/{quiz_id}/questions/{question_id}`
