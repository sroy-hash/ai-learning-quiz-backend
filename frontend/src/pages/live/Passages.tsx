import { BookOpen } from 'lucide-react';

export interface Passage { chunk_id: string; document: string; page: number | null; content: string }

/** The course material behind a question, closed until someone wants to read it. */
export function Passages({ sources }: { sources: Passage[] }) {
  if (sources.length === 0) return null;
  return (
    <details className="font-body text-body-sm">
      <summary className="inline-flex items-center gap-1.5 font-label text-label-sm text-primary hover:underline cursor-pointer">
        <BookOpen className="w-3.5 h-3.5" aria-hidden="true" /> View passage
      </summary>
      <div className="mt-2 flex flex-col gap-2">
        {sources.map((s) => (
          <div key={s.chunk_id} className="rounded bg-secondary-container/20 border border-outline-variant p-3 max-h-48 overflow-y-auto">
            <p className="font-label text-label-sm text-on-surface">{s.document}{s.page ? `, page ${s.page}` : ''}</p>
            <p className="text-on-surface-variant whitespace-pre-wrap mt-1">{s.content}</p>
          </div>
        ))}
      </div>
    </details>
  );
}
