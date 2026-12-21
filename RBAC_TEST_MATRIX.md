# RBAC Test Matrix

Executed with **zero writes to Supabase**: live GET checks ran inside `SET TRANSACTION READ ONLY` using real seeded users and signed HS256 JWTs; write-endpoint RBAC checks ran against an isolated in-memory `FakeDB`.

| Metric | Result |
|---|---|
| Total RBAC checks executed | 115 |
| Passed | 115 |
| Failed | 0 |
| Pass rate | 100.0% |

| ID | Suite | Actor | Method | Endpoint | Scenario | Expected | Actual | Status |
|---|---|---|---|---|---|---|---|---|
| LIVE-003 | `live_readonly_supabase` | `unauth` | `GET` | `/api/v1/courses` | No token -> 401 | 401 | 401 | **PASS** |
| LIVE-004 | `live_readonly_supabase` | `invalid` | `GET` | `/api/v1/courses` | Invalid JWT -> 401 | 401 | 401 | **PASS** |
| LIVE-005 | `live_readonly_supabase` | `expired` | `GET` | `/api/v1/courses` | Expired JWT -> 401 | 401 | 401 | **PASS** |
| LIVE-008 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/courses` | Sees only own Course 1 | 200 total=1 | 200 total=1 | **PASS** |
| LIVE-009 | `live_readonly_supabase` | `trainer4` | `GET` | `/api/v1/courses` | Owns 0 courses -> empty | 200 total=0 | 200 total=0 | **PASS** |
| LIVE-010 | `live_readonly_supabase` | `learner10` | `GET` | `/api/v1/courses` | Sees only enrolled C1 & C3 | 200 total=2 | 200 total=2 | **PASS** |
| LIVE-012 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/courses/{course_id}` | Cross-course trainer blocked -> 404 | 404 | 404 | **PASS** |
| LIVE-013 | `live_readonly_supabase` | `learner10` | `GET` | `/api/v1/courses/{course_id}` | Unenrolled learner blocked -> 404 | 404 | 404 | **PASS** |
| LIVE-015 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/courses/{course_id}/topics` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-017 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/courses/{course_id}/enrollments` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| LIVE-018 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/courses/{course_id}/enrollments` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-019 | `live_readonly_supabase` | `unauth` | `GET` | `/api/v1/documents/` | Legacy route now requires auth -> 401 | 401 | 401 | **PASS** |
| LIVE-020 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/documents/` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| LIVE-022 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/documents/` | Trainer1 sees only Course 1 docs | 200 total=2 | 200 total=2 | **PASS** |
| LIVE-024 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/courses/{course_id}/documents` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-026 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/documents/{document_id}` | Cross-course doc -> 404 | 404 | 404 | **PASS** |
| LIVE-028 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/documents/{document_id}/status` | Cross-course status -> 404 | 404 | 404 | **PASS** |
| LIVE-030 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/documents/{document_id}/chunks` | Cross-course chunks -> 404 | 404 | 404 | **PASS** |
| LIVE-032 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/courses/{course_id}/quizzes` | Learner sees published only | 200 published only | 200 total=1 | **PASS** |
| LIVE-033 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/quizzes/{quiz_id}` | Learner blocked from quiz answer key -> 403 | 403 | 403 | **PASS** |
| LIVE-034 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/quizzes/{quiz_id}` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-037 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/quizzes/{quiz_id}/export` | Cross-course export -> 404 | 404 | 404 | **PASS** |
| LIVE-039 | `live_readonly_supabase` | `other_learner` | `GET` | `/api/v1/attempts/{attempt_id}` | Other learner blocked -> 404 | 404 | 404 | **PASS** |
| LIVE-040 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/attempts/{attempt_id}` | Cross-course trainer blocked -> 404 | 404 | 404 | **PASS** |
| LIVE-043 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/quizzes/{quiz_id}/attempts` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-045 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/me/attempts` | Trainer forbidden from /me/attempts -> 403 | 403 | 403 | **PASS** |
| LIVE-047 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/assignments/{assignment_id}` | Marking guide hidden (model_answer=None) | 200 None | 200 None | **PASS** |
| LIVE-049 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/assignments/{assignment_id}` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-051 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/assignments/{assignment_id}/submissions` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-052 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/assignments/{assignment_id}/submissions` | Learner forbidden -> 403 | 403 | 403 | **PASS** |
| LIVE-054 | `live_readonly_supabase` | `learner10` | `GET` | `/api/v1/courses/{course_id}/tutor/conversations` | Unenrolled course -> 404 | 404 | 404 | **PASS** |
| LIVE-056 | `live_readonly_supabase` | `learner10` | `GET` | `/api/v1/tutor/conversations/{conversation_id}` | Other user conv -> 404 | 404 | 404 | **PASS** |
| LIVE-058 | `live_readonly_supabase` | `admin` | `GET` | `/api/v1/jobs/{job_id}` | Admin reads any job | 200 | 200 | **PASS** |
| LIVE-059 | `live_readonly_supabase` | `super_admin` | `GET` | `/api/v1/jobs/{job_id}` | Super Admin reads any job | 200 | 200 | **PASS** |
| LIVE-060 | `live_readonly_supabase` | `learner1` | `GET` | `/api/v1/jobs/{job_id}` | Non-owner learner -> 404 | 404 | 404 | **PASS** |
| LIVE-062 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/analytics/quizzes/{quiz_id}` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-064 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/analytics/courses/{course_id}/weak-topics` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-067 | `live_readonly_supabase` | `super_admin` | `GET` | `/api/v1/analytics/usage` | Super Admin sees usage events | 200 | 200 | **PASS** |
| LIVE-068 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/analytics/usage` | Trainer forbidden -> 403 | 403 | 403 | **PASS** |
| LIVE-070 | `live_readonly_supabase` | `trainer2` | `GET` | `/api/v1/courses/{course_id}/eval-cases` | Cross-course trainer -> 404 | 404 | 404 | **PASS** |
| LIVE-072 | `live_readonly_supabase` | `trainer1` | `GET` | `/api/v1/evaluations` | Trainer forbidden -> 403 | 403 | 403 | **PASS** |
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
| RBAC-108 | `rbac_mock` | `trainer2` | `POST` | `/api/v1/courses/{course_id}/topics` | Cross-course write -> 404 | 404 | 404 | **PASS** |
| RBAC-109 | `rbac_mock` | `super_admin` | `POST` | `/api/v1/courses/{course_id}/evaluations` | Super Admin triggers eval -> 202 | 202 | 202 | **PASS** |
