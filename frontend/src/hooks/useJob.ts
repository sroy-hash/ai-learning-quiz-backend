import { useCallback, useEffect, useRef, useState } from 'react';
import { errorText, waitForJob, type Job } from '@/services/apiClient';

export interface JobState {
  running: boolean;
  status: Job['status'] | null;
  attempt: number;
  startedAt: number;
  error: string | null;
}

const IDLE: JobState = { running: false, status: null, attempt: 0, startedAt: 0, error: null };

/**
 * Follow one AI job. The job's id is remembered under `key` for this tab, so leaving the page
 * and coming back shows the same job again instead of losing it.
 */
export function useJob(key: string, onDone: (result: Record<string, unknown>) => void | Promise<void>) {
  const storageKey = `meridian_job_${key}`;
  const [state, setState] = useState<JobState>(IDLE);
  const onDoneRef = useRef(onDone);
  onDoneRef.current = onDone;
  const controller = useRef<AbortController | null>(null);
  const shownKey = useRef<string | null>(null);

  const follow = useCallback((id: string, startedAt: number) => {
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    setState({ running: true, status: 'queued', attempt: 0, startedAt, error: null });
    waitForJob(
      id,
      (job) => {
        if (!abort.signal.aborted) setState((s) => ({ ...s, status: job.status, attempt: job.attempts }));
      },
      abort.signal
    )
      .then(async (job) => {
        if (abort.signal.aborted) return;
        sessionStorage.removeItem(storageKey);
        await onDoneRef.current(job.result ?? {});
        if (!abort.signal.aborted) setState(IDLE);
      })
      .catch((err) => {
        if (abort.signal.aborted) return;
        sessionStorage.removeItem(storageKey);
        setState({ ...IDLE, error: errorText(err) });
      });
  }, [storageKey]);

  /** `queue` starts the work and returns the job's id. */
  const start = useCallback(async (queue: () => Promise<string>) => {
    setState({ ...IDLE, running: true, startedAt: Date.now() });
    try {
      const id = await queue();
      const startedAt = Date.now();
      sessionStorage.setItem(storageKey, JSON.stringify({ id, startedAt }));
      // If the user left meanwhile, the page picks the job up from the saved id next time.
      if (shownKey.current === storageKey) follow(id, startedAt);
    } catch (err) {
      setState({ ...IDLE, error: errorText(err) });
    }
  }, [follow, storageKey]);

  useEffect(() => {
    shownKey.current = storageKey;
    setState(IDLE);
    const saved = sessionStorage.getItem(storageKey);
    if (saved) {
      const { id, startedAt } = JSON.parse(saved);
      follow(id, startedAt);
    }
    return () => {
      shownKey.current = null;
      controller.current?.abort();
    };
  }, [follow, storageKey]);

  return { ...state, start };
}
