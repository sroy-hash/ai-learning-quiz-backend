-- Failed and stuck AI jobs, newest first. For the daily check-in:
--   psql "$DATABASE_URL_WITHOUT_ASYNCPG" -f scripts/failed_jobs.sql
SELECT id, type,
       CASE WHEN status = 'failed' THEN 'failed' ELSE 'stuck' END AS problem,
       attempts, created_at, updated_at, left(error, 200) AS error
FROM ai_jobs
WHERE status = 'failed'
   OR (status = 'running' AND updated_at < now() - interval '30 minutes')
   OR (status = 'queued' AND run_after < now() - interval '30 minutes')
ORDER BY created_at DESC
LIMIT 100;
