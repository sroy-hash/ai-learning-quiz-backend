# Work plan per role (days from project start, 15 working days; shared milestone day 10)

| Days | B1 | B2 | B3 |
|---|---|---|---|
| 1-2 | Skeleton, config, DB session, Alembic, account-table migrations | Read the schema; prepare course and document modules | Job table, queue claim logic, worker loop skeleton |
| 3-5 | Sign-up, login, refresh, logout, role guard, org-scoping dependency, isolation test with Q1 | Courses, topics, enrolments; document upload, storage, status; retry and delete | Job status endpoint; tutor conversation endpoints with a stub answer |
| 6-8 | Invitations and accept-invite; rate limiter; seed script support | Quizzes and questions CRUD, generation request, publish; attempts with shuffled order and marking | Assignment and submission models and endpoints; usage events for every AI call |
| 9-10 | Security review of every router; fix isolation gaps from Q1 | Quiz export, attempt results for trainers, edge cases (late and double submit) | Analytics endpoints; worker hardening (retries, timeouts, stuck-job recovery); streaming endpoint with the AI team |
| 11-13 | Team page endpoints; admin audit of roles | Course search debug endpoint; pagination and filters everywhere | Trainer grading; usage and cost endpoint; evaluation endpoints |
| 14-15 | Bug fixing, API docs polish | Bug fixing, list query performance | Bug fixing, final worker checks |
