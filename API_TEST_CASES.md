# API Test Cases

All test results are separated honestly into **Live Read-Only Supabase (`SET TRANSACTION READ ONLY`)**, **Isolated Mocked API (`FakeDB`)**, **RBAC Mocked**, and **AI / Marking Unit Tests**. **Zero writes** were executed against Supabase.

| Suite | Passed | Failed |
|---|---|---|
| Live read-only Supabase (`qa_readonly_live.py`) | 73 | 0 |
| Isolated mocked API + RBAC + AI unit (`qa_isolated_suite.py`) | 116 | 0 |
| **Combined Total** | **189** | **0** |

| ID | Suite | Actor | Method | Endpoint | Scenario | Expected | Actual | Status |
|---|---|---|---|---|---|---|---|---|
| LIVE-001 | `live_readonly_supabase` | `public` | `GET` | `/` | Root check | 200 | 200 | **PASS** |
| LIVE-002 | `live_readonly_supabase` | `public` | `GET` | `/health` | Health + read-only DB check | 200 | 200 connected | **PASS** |
| LIVE-003 | `live_readonly_supabase` | `unauth` | `GET` | `/api/v1/courses` | No token -> 401 | 401 | 401 | **PASS** |
| LIVE-004 | `live_readonly_supabase` | `invalid` | `GET` | `/api/v1/courses` | Invalid JWT -> 401 | 401 | 401 | **PASS** |
| LIVE-005 | `live_readonly_supabase` | `expired` | `GET` | `/api/v1/courses` | Expired JWT -> 401 | 401 | 401 | **PASS** |
| LIVE-006 | `live_readonly_supabase` | `super_admin` | `GET` | `/api/v1/courses` | Sees all 3 courses | 200 total=3 | 200 total=3 | **PASS** |
| LIVE-007 | `live_readonly_supabase` | `admin` | `GET` | `/api/v1/courses` | Sees all 3 courses | 200 total=3 | 200 total=3 | **PASS** |
| LIVE-008 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/courses` | Sees only own Course 1 | 200 total=1 | 200 total=1 | **PASS** |
| LIVE-009 | `live_readonly_supabase` | `trainer4` | `GET` | `/api/v1/courses` | Owns 0 courses -> empty | 200 total=0 | 200 total=0 | **PASS** |
| LIVE-010 | `live_readonly_supabase` | `learner10` | `GET` | `/api/v1/courses` | Sees only enrolled C1 & C3 | 200 total=2 | 200 total=2 | **PASS** |
| LIVE-011 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/courses/{course_id}` | Own course detail + counts | 200 | 200 | **PASS** |
| LIVE-012 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/courses/{course_id}` | Cross-course trainer blocked -> 404 | 404 | 404 | **PASS** |
| LIVE-013 | `live_readonly_supabase` | `learner10` | `GET` | `/api/v1/courses/{course_id}` | Unenrolled learner blocked -> 404 | 404 | 404 | **PASS** |
| LIVE-014 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/courses/{course_id}/topics` | Enrolled learner sees topics | 200 len=3 | 200 len=3 | **PASS** |
| LIVE-015 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/courses/{course_id}/topics` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-016 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/courses/{course_id}/enrollments` | List enrollments for C1 | 200 total=10 | 200 total=10 | **PASS** |
| LIVE-017 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/courses/{course_id}/enrollments` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| LIVE-018 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/courses/{course_id}/enrollments` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-019 | `live_readonly_supabase` | `unauth` | `GET` | `/api/v1/documents/` | Legacy route now requires auth -> 401 | 401 | 401 | **PASS** |
| LIVE-020 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/documents/` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| LIVE-021 | `live_readonly_supabase` | `admin` | `GET` | `/api/v1/documents/` | Admin sees all 5 documents | 200 total=5 | 200 total=5 | **PASS** |
| LIVE-022 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/documents/` | Trainer1 sees only Course 1 docs | 200 total=2 | 200 total=2 | **PASS** |
| LIVE-023 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/courses/{course_id}/documents` | List C1 docs | 200 total=2 | 200 total=2 | **PASS** |
| LIVE-024 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/courses/{course_id}/documents` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-025 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/documents/{document_id}` | Own doc metadata | 200 | 200 | **PASS** |
| LIVE-026 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/documents/{document_id}` | Cross-course doc -> 404 | 404 | 404 | **PASS** |
| LIVE-027 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/documents/{document_id}/status` | Own doc status | 200 | 200 | **PASS** |
| LIVE-028 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/documents/{document_id}/status` | Cross-course status -> 404 | 404 | 404 | **PASS** |
| LIVE-029 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/documents/{document_id}/chunks` | List real chunks | 200 total=2 | 200 total=2 | **PASS** |
| LIVE-030 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/documents/{document_id}/chunks` | Cross-course chunks -> 404 | 404 | 404 | **PASS** |
| LIVE-031 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/courses/{course_id}/quizzes` | Trainer sees draft + published | 200 total=2 | 200 total=2 | **PASS** |
| LIVE-032 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/courses/{course_id}/quizzes` | Learner sees published only | 200 published only | 200 total=1 | **PASS** |
| LIVE-033 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/quizzes/{quiz_id}` | Learner blocked from quiz answer key -> 403 | 403 | 403 | **PASS** |
| LIVE-034 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/quizzes/{quiz_id}` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-035 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/quizzes/{quiz_id}` | Owner trainer gets QuizDetail | 200 | 200 | **PASS** |
| LIVE-036 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/quizzes/{quiz_id}/export` | Export CSV read-only | 200 text/csv | 200 | **PASS** |
| LIVE-037 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/quizzes/{quiz_id}/export` | Cross-course export -> 404 | 404 | 404 | **PASS** |
| LIVE-038 | `live_readonly_supabase` | `att_owner` | `GET` | `/api/v1/attempts/{attempt_id}` | Learner sees own submitted attempt | 200 | 200 | **PASS** |
| LIVE-039 | `live_readonly_supabase` | `other_learner` | `GET` | `/api/v1/attempts/{attempt_id}` | Other learner blocked -> 404 | 404 | 404 | **PASS** |
| LIVE-040 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/attempts/{attempt_id}` | Cross-course trainer blocked -> 404 | 404 | 404 | **PASS** |
| LIVE-041 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/attempts/{attempt_id}` | Owner trainer sees attempt | 200 | 200 | **PASS** |
| LIVE-042 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/quizzes/{quiz_id}/attempts` | Owner trainer lists attempts | 200 total=9 | 200 total=9 | **PASS** |
| LIVE-043 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/quizzes/{quiz_id}/attempts` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-044 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/me/attempts` | Learner own attempt history | 200 | 200 | **PASS** |
| LIVE-045 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/me/attempts` | Trainer forbidden from /me/attempts -> 403 | 403 | 403 | **PASS** |
| LIVE-046 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/courses/{course_id}/assignments` | Enrolled learner sees published assignments | 200 | 200 | **PASS** |
| LIVE-047 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/assignments/{assignment_id}` | Marking guide hidden (model_answer=None) | 200 None | 200 None | **PASS** |
| LIVE-048 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/assignments/{assignment_id}` | Owner trainer sees model_answer | 200 non-null | 200 | **PASS** |
| LIVE-049 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/assignments/{assignment_id}` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-050 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/assignments/{assignment_id}/submissions` | Owner trainer lists 5 submissions | 200 total=5 | 200 total=5 | **PASS** |
| LIVE-051 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/assignments/{assignment_id}/submissions` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-052 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/assignments/{assignment_id}/submissions` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| LIVE-053 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/courses/{course_id}/tutor/conversations` | Learner sees own conversation only | 200 total=1 | 200 total=1 | **PASS** |
| LIVE-054 | `live_readonly_supabase` | `learner10` | `GET` | `/api/v1/courses/{course_id}/tutor/conversations` | Unenrolled course -> 404 | 404 | 404 | **PASS** |
| LIVE-055 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/tutor/conversations/{conversation_id}` | Own conversation detail | 200 | 200 | **PASS** |
| LIVE-056 | `live_readonly_supabase` | `learner10` | `GET` | `/api/v1/tutor/conversations/{conversation_id}` | Other user conv -> 404 | 404 | 404 | **PASS** |
| LIVE-057 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/jobs/{job_id}` | Creator reads own job | 200 | 200 | **PASS** |
| LIVE-058 | `live_readonly_supabase` | `admin` | `GET` | `/api/v1/jobs/{job_id}` | Admin reads any job | 200 | 200 | **PASS** |
| LIVE-059 | `live_readonly_supabase` | `super_admin` | `GET` | `/api/v1/jobs/{job_id}` | Super Admin reads any job | 200 | 200 | **PASS** |
| LIVE-060 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/jobs/{job_id}` | Non-owner learner -> 404 | 404 | 404 | **PASS** |
| LIVE-061 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/analytics/quizzes/{quiz_id}` | Owner quiz analytics | 200 | 200 | **PASS** |
| LIVE-062 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/analytics/quizzes/{quiz_id}` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-063 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/analytics/courses/{course_id}/weak-topics` | Owner weak topics | 200 | 200 | **PASS** |
| LIVE-064 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/analytics/courses/{course_id}/weak-topics` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-065 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/me/progress` | Learner progress | 200 | 200 | **PASS** |
| LIVE-066 | `live_readonly_supabase` | `admin` | `GET` | `/api/v1/analytics/usage` | Admin sees usage events | 200 total=30 | 200 total=30 | **PASS** |
| LIVE-067 | `live_readonly_supabase` | `super_admin` | `GET` | `/api/v1/analytics/usage` | Super Admin sees usage events | 200 | 200 | **PASS** |
| LIVE-068 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/analytics/usage` | Trainer forbidden -> 403 | 403 | 403 | **PASS** |
| LIVE-069 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/courses/{course_id}/eval-cases` | Owner eval cases | 200 total=5 | 200 total=5 | **PASS** |
| LIVE-070 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/courses/{course_id}/eval-cases` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-071 | `live_readonly_supabase` | `admin` | `GET` | `/api/v1/evaluations` | Admin lists evaluations | 200 total=1 | 200 total=1 | **PASS** |
| LIVE-072 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/evaluations` | Trainer forbidden -> 403 | 403 | 403 | **PASS** |
| LIVE-073 | `live_readonly_supabase` | `super_admin` | `GET` | `/api/v1/evaluations/{run_id}` | Super Admin reads eval run detail | 200 | 200 | **PASS** |
| RBAC-001 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-002 | `rbac_mock` | `unauth` | `PATCH` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-003 | `rbac_mock` | `unauth` | `DELETE` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-004 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/topics` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-005 | `rbac_mock` | `unauth` | `PATCH` | `/api/v1/topics/d5ffabda-96ef-45be-a005-894c07f0e8c3` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-006 | `rbac_mock` | `unauth` | `DELETE` | `/api/v1/topics/d5ffabda-96ef-45be-a005-894c07f0e8c3` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-007 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/enrollments` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-008 | `rbac_mock` | `unauth` | `DELETE` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/enrollments/3f3059c9-982f-449e-b93e-9e877e76b017` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-009 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/documents` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-010 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/search` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-011 | `rbac_mock` | `unauth` | `POST` | `/api/v1/documents/upload` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-012 | `rbac_mock` | `unauth` | `POST` | `/api/v1/documents/3d13776c-d85d-47d7-bb3c-12a4e6e64f42/retry` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-013 | `rbac_mock` | `unauth` | `DELETE` | `/api/v1/documents/3d13776c-d85d-47d7-bb3c-12a4e6e64f42` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-014 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/quizzes` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-015 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/quizzes/generate` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-016 | `rbac_mock` | `unauth` | `PUT` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-017 | `rbac_mock` | `unauth` | `DELETE` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-018 | `rbac_mock` | `unauth` | `POST` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/questions` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-019 | `rbac_mock` | `unauth` | `PUT` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/questions/fc1994ab-b725-4844-867e-e7c02389a461` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-020 | `rbac_mock` | `unauth` | `DELETE` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/questions/fc1994ab-b725-4844-867e-e7c02389a461` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-021 | `rbac_mock` | `unauth` | `POST` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/questions/fc1994ab-b725-4844-867e-e7c02389a461/regenerate` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-022 | `rbac_mock` | `unauth` | `POST` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/publish` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-023 | `rbac_mock` | `unauth` | `POST` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/unpublish` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-024 | `rbac_mock` | `unauth` | `POST` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/attempts` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-025 | `rbac_mock` | `unauth` | `PUT` | `/api/v1/attempts/44b82ca5-3202-4010-94d3-5e1012a1802e/answers` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-026 | `rbac_mock` | `unauth` | `POST` | `/api/v1/attempts/44b82ca5-3202-4010-94d3-5e1012a1802e/submit` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-027 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/assignments` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-028 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/assignments/generate` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-029 | `rbac_mock` | `unauth` | `PUT` | `/api/v1/assignments/00119918-64bb-4875-982e-90bb0c5f111c` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-030 | `rbac_mock` | `unauth` | `POST` | `/api/v1/assignments/00119918-64bb-4875-982e-90bb0c5f111c/publish` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-031 | `rbac_mock` | `unauth` | `POST` | `/api/v1/assignments/00119918-64bb-4875-982e-90bb0c5f111c/submissions` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-032 | `rbac_mock` | `unauth` | `PATCH` | `/api/v1/submissions/4caf9d87-163d-4d07-9441-98452c4ad7e6/grade` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-033 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/tutor/conversations` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-034 | `rbac_mock` | `unauth` | `POST` | `/api/v1/tutor/conversations/40a50066-d1a5-4016-8882-5d6126b009a5/messages` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-035 | `rbac_mock` | `unauth` | `DELETE` | `/api/v1/tutor/conversations/40a50066-d1a5-4016-8882-5d6126b009a5` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-036 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/eval-cases` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-037 | `rbac_mock` | `unauth` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/evaluations` | Missing auth -> 401 | 401 | 401 | **PASS** |
| RBAC-038 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-039 | `rbac_mock` | `learner` | `PATCH` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-040 | `rbac_mock` | `learner` | `DELETE` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-041 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/topics` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-042 | `rbac_mock` | `learner` | `PATCH` | `/api/v1/topics/d5ffabda-96ef-45be-a005-894c07f0e8c3` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-043 | `rbac_mock` | `learner` | `DELETE` | `/api/v1/topics/d5ffabda-96ef-45be-a005-894c07f0e8c3` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-044 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/enrollments` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-045 | `rbac_mock` | `learner` | `DELETE` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/enrollments/3f3059c9-982f-449e-b93e-9e877e76b017` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-046 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/documents` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-047 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/search` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-048 | `rbac_mock` | `learner` | `POST` | `/api/v1/documents/upload` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-049 | `rbac_mock` | `learner` | `POST` | `/api/v1/documents/3d13776c-d85d-47d7-bb3c-12a4e6e64f42/retry` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-050 | `rbac_mock` | `learner` | `DELETE` | `/api/v1/documents/3d13776c-d85d-47d7-bb3c-12a4e6e64f42` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-051 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/quizzes` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-052 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/quizzes/generate` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-053 | `rbac_mock` | `learner` | `PUT` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-054 | `rbac_mock` | `learner` | `DELETE` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-055 | `rbac_mock` | `learner` | `POST` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/questions` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-056 | `rbac_mock` | `learner` | `PUT` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/questions/fc1994ab-b725-4844-867e-e7c02389a461` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-057 | `rbac_mock` | `learner` | `DELETE` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/questions/fc1994ab-b725-4844-867e-e7c02389a461` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-058 | `rbac_mock` | `learner` | `POST` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/questions/fc1994ab-b725-4844-867e-e7c02389a461/regenerate` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-059 | `rbac_mock` | `learner` | `POST` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/publish` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-060 | `rbac_mock` | `learner` | `POST` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/unpublish` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-061 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/assignments` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-062 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/assignments/generate` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-063 | `rbac_mock` | `learner` | `PUT` | `/api/v1/assignments/00119918-64bb-4875-982e-90bb0c5f111c` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-064 | `rbac_mock` | `learner` | `POST` | `/api/v1/assignments/00119918-64bb-4875-982e-90bb0c5f111c/publish` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-065 | `rbac_mock` | `learner` | `PATCH` | `/api/v1/submissions/4caf9d87-163d-4d07-9441-98452c4ad7e6/grade` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-066 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/eval-cases` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-067 | `rbac_mock` | `learner` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/evaluations` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-068 | `rbac_mock` | `trainer` | `POST` | `/api/v1/quizzes/66321b28-84f0-4569-92ec-8cfc03ebcc0e/attempts` | Trainer forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-069 | `rbac_mock` | `trainer` | `PUT` | `/api/v1/attempts/44b82ca5-3202-4010-94d3-5e1012a1802e/answers` | Trainer forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-070 | `rbac_mock` | `trainer` | `POST` | `/api/v1/attempts/44b82ca5-3202-4010-94d3-5e1012a1802e/submit` | Trainer forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-071 | `rbac_mock` | `trainer` | `POST` | `/api/v1/assignments/00119918-64bb-4875-982e-90bb0c5f111c/submissions` | Trainer forbidden -> 403 | 403 | 403 | **PASS** |
| RBAC-072 | `rbac_mock` | `trainer` | `POST` | `/api/v1/courses/100209d0-5f8f-4079-be1c-78818dd01fb2/evaluations` | Trainer forbidden -> 403 | 403 | 403 | **PASS** |
| MOCK-073 | `mock_api` | `admin` | `POST` | `/api/v1/courses` | Create course (mocked) | 201 | 201 | **PASS** |
| MOCK-074 | `mock_api` | `admin` | `PATCH` | `/api/v1/courses/{course_id}` | Update course (mocked) | 200 | 200 | **PASS** |
| MOCK-075 | `mock_api` | `admin` | `DELETE` | `/api/v1/courses/{course_id}` | Delete course (mocked) | 204 | 204 | **PASS** |
| MOCK-076 | `mock_api` | `admin` | `POST` | `/api/v1/courses/{course_id}/topics` | Create topic (mocked) | 201 | 201 | **PASS** |
| MOCK-077 | `mock_api` | `admin` | `PATCH` | `/api/v1/topics/{topic_id}` | Update topic (mocked) | 200 | 200 | **PASS** |
| MOCK-078 | `mock_api` | `admin` | `DELETE` | `/api/v1/topics/{topic_id}` | Delete topic (mocked) | 204 | 204 | **PASS** |
| MOCK-079 | `mock_api` | `admin` | `DELETE` | `/api/v1/courses/{course_id}/enrollments/{user_id}` | Remove enrollment (mocked) | 204 | 204 | **PASS** |
| MOCK-080 | `mock_api` | `admin` | `POST` | `/api/v1/courses/{course_id}/documents` | Upload + ingest job (mocked) | 202 | 202 | **PASS** |
| MOCK-081 | `mock_api` | `admin` | `POST` | `/api/v1/courses/{course_id}/search` | Debug search (mocked) | 200 hits=1 | 200 | **PASS** |
| MOCK-082 | `mock_api` | `admin` | `POST` | `/api/v1/courses/{course_id}/documents` | Reject .exe (mocked) | 415 | 415 | **PASS** |
| MOCK-083 | `mock_api` | `admin` | `POST` | `/api/v1/documents/upload` | Legacy upload (mocked) | 201 | 201 | **PASS** |
| MOCK-084 | `mock_api` | `admin` | `POST` | `/api/v1/courses/{course_id}/quizzes` | Create quiz (mocked) | 201 | 201 | **PASS** |
| MOCK-085 | `mock_api` | `admin` | `POST` | `/api/v1/courses/{course_id}/quizzes/generate` | Queue quiz gen (mocked) | 202 | 202 | **PASS** |
| MOCK-086 | `mock_api` | `admin` | `PUT` | `/api/v1/quizzes/{quiz_id}` | Update draft quiz (mocked) | 200 | 200 | **PASS** |
| MOCK-087 | `mock_api` | `admin` | `POST` | `/api/v1/quizzes/{quiz_id}/questions` | Add question (mocked) | 201 | 201 | **PASS** |
| MOCK-088 | `mock_api` | `admin` | `PUT` | `/api/v1/quizzes/{quiz_id}/questions/{question_id}` | Update question (mocked) | 200 | 200 | **PASS** |
| MOCK-089 | `mock_api` | `admin` | `POST` | `/api/v1/quizzes/{quiz_id}/questions/{question_id}/regenerate` | Regenerate question (mocked) | 202 | 202 | **PASS** |
| MOCK-090 | `mock_api` | `admin` | `POST` | `/api/v1/quizzes/{quiz_id}/publish` | Publish quiz (mocked) | 200 | 200 | **PASS** |
| MOCK-091 | `mock_api` | `admin` | `POST` | `/api/v1/quizzes/{quiz_id}/unpublish` | Unpublish quiz (mocked) | 200 | 200 | **PASS** |
| MOCK-092 | `mock_api` | `admin` | `DELETE` | `/api/v1/quizzes/{quiz_id}/questions/{question_id}` | Delete question (mocked) | 204 | 204 | **PASS** |
| MOCK-093 | `mock_api` | `admin` | `DELETE` | `/api/v1/quizzes/{quiz_id}` | Delete quiz (mocked) | 204 | 204 | **PASS** |
| MOCK-094 | `mock_api` | `admin` | `POST` | `/api/v1/courses/{course_id}/assignments` | Create assignment (mocked) | 201 | 201 | **PASS** |
| MOCK-095 | `mock_api` | `admin` | `POST` | `/api/v1/courses/{course_id}/assignments/generate` | Queue assignment gen (mocked) | 202 | 202 | **PASS** |
| MOCK-096 | `mock_api` | `admin` | `PUT` | `/api/v1/assignments/{assignment_id}` | Update draft assignment (mocked) | 200 | 200 | **PASS** |
| MOCK-097 | `mock_api` | `admin` | `POST` | `/api/v1/assignments/{assignment_id}/publish` | Publish assignment (mocked) | 200 | 200 | **PASS** |
| MOCK-098 | `mock_api` | `admin` | `PATCH` | `/api/v1/submissions/{submission_id}/grade` | Grade override (mocked) | 200 | 200 | **PASS** |
| MOCK-099 | `mock_api` | `admin` | `POST` | `/api/v1/courses/{course_id}/eval-cases` | Create eval case (mocked) | 201 | 201 | **PASS** |
| MOCK-100 | `mock_api` | `admin` | `POST` | `/api/v1/courses/{course_id}/evaluations` | Trigger eval run (mocked) | 202 | 202 | **PASS** |
| MOCK-101 | `mock_api` | `learner` | `POST` | `/api/v1/quizzes/{quiz_id}/attempts` | Start attempt (mocked) | 201 | 201 | **PASS** |
| MOCK-102 | `mock_api` | `learner` | `PUT` | `/api/v1/attempts/{attempt_id}/answers` | Save answers (mocked) | 204 | 204 | **PASS** |
| MOCK-103 | `mock_api` | `learner` | `POST` | `/api/v1/attempts/{attempt_id}/submit` | Submit attempt (mocked) | 200 | 200 | **PASS** |
| MOCK-104 | `mock_api` | `learner` | `POST` | `/api/v1/assignments/{assignment_id}/submissions` | Submit assignment (mocked) | 201 | 201 | **PASS** |
| MOCK-105 | `mock_api` | `learner` | `POST` | `/api/v1/courses/{course_id}/tutor/conversations` | Create conv (mocked) | 201 | 201 | **PASS** |
| MOCK-106 | `mock_api` | `learner` | `POST` | `/api/v1/tutor/conversations/{conversation_id}/messages` | SSE stream (mocked) | 200 | 200 | **PASS** |
| MOCK-107 | `mock_api` | `learner` | `DELETE` | `/api/v1/tutor/conversations/{conversation_id}` | Delete conv (mocked) | 204 | 204 | **PASS** |
| RBAC-108 | `rbac_mock` | `trainer2` | `POST` | `/api/v1/courses/{course_id}/topics` | Cross-course write -> 404 | 404 | 404 | **PASS** |
| RBAC-109 | `rbac_mock` | `super_admin` | `POST` | `/api/v1/courses/{course_id}/evaluations` | Super Admin triggers eval -> 202 | 202 | 202 | **PASS** |
| AI-110 | `ai_unit` | `system` | `UNIT` | `marking_service.grade_question_answer` | MCQ exact match | (True, 1) | (True, Decimal('1')) | **PASS** |
| AI-111 | `ai_unit` | `system` | `UNIT` | `marking_service.grade_question_answer` | MCQ bool rejected | (False, 0) | (False, Decimal('0')) | **PASS** |
| AI-112 | `ai_unit` | `system` | `UNIT` | `ai_provider.generate_tutor_answer` | Grounded tutor answer | grounded=True | True | **PASS** |
| AI-113 | `ai_unit` | `system` | `UNIT` | `ai_provider.generate_quiz_questions` | Quiz gen 3 items | len=3 | 3 | **PASS** |
| AI-114 | `ai_unit` | `system` | `UNIT` | `ai_provider.generate_assignment_draft` | Assignment draft 2 tasks | len=2 | 2 | **PASS** |
| AI-115 | `ai_unit` | `system` | `UNIT` | `ai_provider.grade_submission_with_ai` | Draft AI grading | 0<=total<=10 | 7.0 | **PASS** |
| AI-116 | `ai_unit` | `system` | `UNIT` | `ai_provider.evaluate_case_with_ai` | Eval metrics shape | faithfulness key | ['faithfulness', 'answer_relevancy', 'context_precision', 'context_recall'] | **PASS** |
