# API Endpoint Inventory

Source of truth: [openapi.json](openapi.json) (**75** registered operations: **71** protected with `BearerAuth`, **4** public).

| Method | Path | Module | Auth | Allowed Roles | Status |
|---|---|---|---|---|---|
| `GET` | `/` | General | Public | Public | Verified |
| `GET` | `/api/v1/analytics/courses/{course_id}/weak-topics` | Analytics | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/analytics/quizzes/{quiz_id}` | Analytics | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/analytics/usage` | Analytics | BearerAuth | super_admin, admin | Verified |
| `GET` | `/api/v1/assignments/{assignment_id}` | Assignments | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `PUT` | `/api/v1/assignments/{assignment_id}` | Assignments | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/assignments/{assignment_id}/publish` | Assignments | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/assignments/{assignment_id}/submissions` | Assignments | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/assignments/{assignment_id}/submissions` | Assignments | BearerAuth | learner | Verified |
| `GET` | `/api/v1/attempts/{attempt_id}` | Attempts | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `PUT` | `/api/v1/attempts/{attempt_id}/answers` | Attempts | BearerAuth | learner | Verified |
| `POST` | `/api/v1/attempts/{attempt_id}/submit` | Attempts | BearerAuth | learner | Verified |
| `POST` | `/api/v1/auth/login` | Auth | Public | Public | Verified |
| `POST` | `/api/v1/auth/signup` | Auth | Public | Public (always assigns learner) | Verified |
| `GET` | `/api/v1/courses` | Courses | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `POST` | `/api/v1/courses` | Courses | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `DELETE` | `/api/v1/courses/{course_id}` | Courses | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/courses/{course_id}` | Courses | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `PATCH` | `/api/v1/courses/{course_id}` | Courses | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/courses/{course_id}/assignments` | Assignments | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/assignments` | Assignments | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/assignments/generate` | Assignments | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/courses/{course_id}/documents` | Documents | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/documents` | Documents | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/courses/{course_id}/enrollments` | Courses | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/enrollments` | Courses | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `DELETE` | `/api/v1/courses/{course_id}/enrollments/{user_id}` | Courses | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/courses/{course_id}/eval-cases` | Evaluation | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/eval-cases` | Evaluation | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/evaluations` | Evaluation | BearerAuth | super_admin, admin | Verified |
| `GET` | `/api/v1/courses/{course_id}/quizzes` | Quizzes | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/quizzes` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/quizzes/generate` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/search` | Documents | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/courses/{course_id}/topics` | Courses | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/topics` | Courses | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/courses/{course_id}/tutor/conversations` | Tutor | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `POST` | `/api/v1/courses/{course_id}/tutor/conversations` | Tutor | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `GET` | `/api/v1/documents/` | Documents | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/documents/upload` | Documents | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `DELETE` | `/api/v1/documents/{document_id}` | Documents | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/documents/{document_id}` | Documents | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/documents/{document_id}/chunks` | Documents | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/documents/{document_id}/retry` | Documents | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/documents/{document_id}/status` | Documents | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/evaluations` | Evaluation | BearerAuth | super_admin, admin | Verified |
| `GET` | `/api/v1/evaluations/{run_id}` | Evaluation | BearerAuth | super_admin, admin | Verified |
| `GET` | `/api/v1/jobs/{job_id}` | Jobs | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `GET` | `/api/v1/me/attempts` | Attempts | BearerAuth | learner | Verified |
| `GET` | `/api/v1/me/progress` | Analytics | BearerAuth | learner | Verified |
| `GET` | `/api/v1/organizations` | Organizations | BearerAuth | super_admin | Verified |
| `POST` | `/api/v1/organizations` | Organizations | BearerAuth | super_admin | Verified |
| `DELETE` | `/api/v1/organizations/{organization_id}` | Organizations | BearerAuth | super_admin | Verified |
| `GET` | `/api/v1/organizations/{organization_id}` | Organizations | BearerAuth | super_admin | Verified |
| `PATCH` | `/api/v1/organizations/{organization_id}` | Organizations | BearerAuth | super_admin | Verified |
| `DELETE` | `/api/v1/quizzes/{quiz_id}` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/quizzes/{quiz_id}` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `PUT` | `/api/v1/quizzes/{quiz_id}` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `GET` | `/api/v1/quizzes/{quiz_id}/attempts` | Attempts | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/quizzes/{quiz_id}/attempts` | Attempts | BearerAuth | learner | Verified |
| `GET` | `/api/v1/quizzes/{quiz_id}/export` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/quizzes/{quiz_id}/publish` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/quizzes/{quiz_id}/questions` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `DELETE` | `/api/v1/quizzes/{quiz_id}/questions/{question_id}` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `PUT` | `/api/v1/quizzes/{quiz_id}/questions/{question_id}` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/quizzes/{quiz_id}/questions/{question_id}/regenerate` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `POST` | `/api/v1/quizzes/{quiz_id}/unpublish` | Quizzes | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `PATCH` | `/api/v1/submissions/{submission_id}/grade` | Assignments | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `DELETE` | `/api/v1/topics/{topic_id}` | Courses | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `PATCH` | `/api/v1/topics/{topic_id}` | Courses | BearerAuth | super_admin, admin, trainer (course-scoped) | Verified |
| `DELETE` | `/api/v1/tutor/conversations/{conversation_id}` | Tutor | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `GET` | `/api/v1/tutor/conversations/{conversation_id}` | Tutor | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `POST` | `/api/v1/tutor/conversations/{conversation_id}/messages` | Tutor | BearerAuth | super_admin, admin, trainer, learner (scoped) | Verified |
| `PATCH` | `/api/v1/users/{user_id}/role` | Auth, Roles | BearerAuth | super_admin, admin (admin cannot assign/edit super_admin) | Verified |
| `GET` | `/health` | General | Public | Public | Verified |
