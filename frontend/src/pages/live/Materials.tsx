import { Fragment, useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Loader2, UploadCloud } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { Alert, Loading, LoadError } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { useLoad } from '@/hooks/useLoad';
import { api, errorText } from '@/services/apiClient';
import { BAD, CARD, GOOD, INPUT, LABEL, PAGE, PRIMARY, SUBTLE, WAIT } from './ui';

const MAX_MB = 25;

/** What the AI read from a file, so a trainer can check that nothing got lost. */
function FilePassages({ id }: { id: string }) {
  const { data, error, reload } = useLoad(id, () => api.all<{ id: string; page_number: number | null; content: string }>(`/documents/${id}/chunks`));
  if (error && !data) return <LoadError message={error} onRetry={() => void reload()} />;
  if (!data) return <Loading />;
  return (
    <ol className="max-h-96 overflow-y-auto flex flex-col gap-2">
      {data.map((c, i) => (
        <li key={c.id} className="rounded border border-outline-variant p-3 font-body text-body-sm">
          <span className={LABEL}>Passage {i + 1}{c.page_number ? `, page ${c.page_number}` : ''}</span>
          <p className="text-on-surface whitespace-pre-wrap mt-1">{c.content}</p>
        </li>
      ))}
    </ol>
  );
}

export function LiveMaterials() {
  const { id = '' } = useParams();
  const { orgMaterials, orgTopics } = useAppData();
  const { reload } = useLive();
  const { showToast } = useToast();
  const materials = orgMaterials.filter((m) => m.courseId === id);
  const working = materials.some((m) => m.status === 'Uploading' || m.status === 'Processing');

  const input = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [topicId, setTopicId] = useState('');
  const [busy, setBusy] = useState(false);
  const [sending, setSending] = useState(0);
  const [openId, setOpenId] = useState<string | null>(null);
  const [errors, setErrors] = useState<string[]>([]);

  // While a document is being read, look every 5 seconds.
  useEffect(() => {
    if (!working) return;
    const timer = window.setInterval(() => void reload(), 5000);
    return () => window.clearInterval(timer);
  }, [reload, working]);

  const upload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy || files.length === 0) return;
    setBusy(true);
    const problems: string[] = [];
    for (const [i, file] of files.entries()) {
      setSending(i + 1);
      try {
        if (file.size > MAX_MB * 1024 * 1024) throw new Error(`The file is over ${MAX_MB} MB.`);
        await api.upload(`/courses/${id}/documents`, file, topicId ? { topic_id: topicId } : {});
      } catch (err) {
        problems.push(`${file.name}: ${errorText(err)}`);
      }
    }
    await reload();
    setErrors(problems);
    setFiles([]);
    if (input.current) input.current.value = '';
    setBusy(false);
    const sent = files.length - problems.length;
    if (sent > 0) showToast(`${sent} file(s) uploaded. The AI is reading them now.`, 'success');
  };

  const act = async (action: () => Promise<unknown>, done: string) => {
    try {
      await action();
      showToast(done, 'success');
    } catch (err) {
      showToast(errorText(err), 'error');
    }
    await reload();
  };

  return (
    <CourseLayout>
      <div className={PAGE}>
        <section className="bg-surface-container-lowest border border-dashed border-primary/50 rounded-md p-6 flex flex-col gap-4">
          <div>
            <h2 className="font-headline text-headline-sm text-on-surface">Upload Course Material</h2>
            <p className={SUBTLE}>
              PDF, DOCX, TXT or MD, up to {MAX_MB} MB each. The AI Tutor and the Quiz Studio use only what you upload here.
            </p>
          </div>
          <form onSubmit={upload} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
            <div className="md:col-span-6 flex flex-col gap-1">
              <label htmlFor="mat-file" className={LABEL}>Files</label>
              <input
                id="mat-file" ref={input} type="file" multiple required accept=".pdf,.docx,.txt,.md" className={INPUT}
                onChange={(e) => setFiles([...(e.target.files ?? [])])}
              />
            </div>
            <div className="md:col-span-3 flex flex-col gap-1">
              <label htmlFor="mat-topic" className={LABEL}>Topic (optional)</label>
              <select id="mat-topic" className={INPUT} value={topicId} onChange={(e) => setTopicId(e.target.value)}>
                <option value="">Whole course</option>
                {orgTopics.filter((t) => t.courseId === id).map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
              </select>
            </div>
            <button type="submit" disabled={busy || files.length === 0} className={`${PRIMARY} md:col-span-3 h-[42px]`}>
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <UploadCloud className="w-4 h-4" />}
              {busy ? (files.length > 1 ? `Uploading ${sending} of ${files.length}…` : 'Uploading…') : 'Upload'}
            </button>
          </form>
          {errors.length > 0 && <Alert>{errors.map((e) => <p key={e}>{e}</p>)}</Alert>}
        </section>

        <section className={`${CARD} !p-0 overflow-hidden`}>
          <h3 className="px-5 py-4 border-b border-outline-variant font-title text-title-md text-on-surface">
            Documents ({materials.length})
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                  {['Document', 'Type', 'Size', 'Passages', 'Status'].map((h) => <th key={h} className="px-5 py-3">{h}</th>)}
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant">
                {materials.length === 0 && (
                  <tr><td colSpan={6} className={`px-5 py-10 text-center ${SUBTLE}`}>No materials uploaded for this course yet.</td></tr>
                )}
                {materials.map((m) => (
                  <Fragment key={m.id}>
                  <tr className="hover:bg-surface-container-low/40">
                    <td className="px-5 py-3.5">
                      <p className="font-label text-label-md text-on-surface">{m.title}</p>
                      <p className="font-body text-[11px] text-on-surface-variant">Uploaded by {m.uploadedBy} · {m.uploadedAt}</p>
                      {m.error && (
                        <p className={`font-body text-[12px] mt-1 ${m.status === 'Failed' ? 'text-error' : 'text-warning'}`}>{m.error}</p>
                      )}
                    </td>
                    <td className="px-5 py-3.5 font-mono text-mono-sm text-on-surface-variant">{m.fileType}</td>
                    <td className="px-5 py-3.5 font-mono text-mono-sm text-on-surface-variant">{m.sizeLabel}</td>
                    <td className="px-5 py-3.5 font-body text-body-sm tabular-nums">{m.chunks}</td>
                    <td className="px-5 py-3.5">
                      <span className={m.status === 'Ready' ? GOOD : m.status === 'Failed' ? BAD : `${WAIT} inline-flex items-center gap-1`}>
                        {(m.status === 'Processing' || m.status === 'Uploading') && <Loader2 className="w-3 h-3 animate-spin" />}
                        {m.status === 'Uploading' ? 'Waiting' : m.status}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap">
                      {m.status === 'Ready' && (
                        <button type="button" aria-expanded={openId === m.id} className="font-label text-label-sm text-primary hover:underline cursor-pointer mr-3" onClick={() => setOpenId(openId === m.id ? null : m.id)}>
                          {openId === m.id ? 'Hide passages' : 'View passages'}
                        </button>
                      )}
                      {m.status === 'Failed' && (
                        <button type="button" className="font-label text-label-sm text-primary hover:underline cursor-pointer mr-3"
                          onClick={() => void act(() => api.post(`/documents/${m.id}/retry`), 'Trying again.')}>
                          Retry
                        </button>
                      )}
                      <button type="button" className="font-label text-label-sm text-error hover:underline cursor-pointer"
                        onClick={() => {
                          if (window.confirm(`Delete "${m.title}"? The AI can no longer use it.`))
                            void act(() => api.delete(`/documents/${m.id}`), 'Document deleted.');
                        }}>
                        Delete
                      </button>
                    </td>
                  </tr>
                  {openId === m.id && <tr><td colSpan={6} className="px-5 py-4 bg-surface-container-low/40"><FilePassages id={m.id} /></td></tr>}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </CourseLayout>
  );
}
