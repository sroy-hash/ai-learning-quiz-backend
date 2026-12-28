import { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { Alert } from './States';
import type { JobState } from '@/hooks/useJob';

/** Where an AI job stands. The backend reports waiting / working / done, so no invented percentage is shown. */
export function JobProgress({ job, label }: { job: JobState; label: string }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (!job.running) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [job.running]);

  if (job.error) return <Alert>{job.error}</Alert>;
  if (!job.running) return null;
  const seconds = Math.max(0, Math.floor((now - job.startedAt) / 1000));
  const working = job.status === 'running';
  return (
    <div role="status" className="rounded-md border border-secondary/40 bg-secondary-container/40 p-4 flex flex-col gap-2.5">
      <div className="flex items-center justify-between gap-3">
        <span className="inline-flex items-center gap-2 font-label text-label-md text-on-secondary-container">
          <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
          {working ? label : 'Waiting for the AI to start…'}
          {job.attempt > 1 && ` (try ${job.attempt})`}
        </span>
        <span className="font-mono text-mono-sm text-on-surface-variant tabular-nums" aria-hidden="true">
          {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')}
        </span>
      </div>
      <div className="h-1.5 rounded-full bg-surface-container overflow-hidden" aria-hidden="true">
        <div className="h-full w-full bg-secondary rounded-full animate-pulse" />
      </div>
      <p className="font-body text-[12px] text-on-surface-variant">
        This can take a few minutes. You can leave this page; the work continues and is here when you come back.
      </p>
    </div>
  );
}
