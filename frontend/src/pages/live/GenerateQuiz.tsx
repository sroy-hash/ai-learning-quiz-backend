import { useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { Sparkles } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { JobProgress } from '@/components/common/JobProgress';
import { Alert } from '@/components/common/States';
import { useAppData } from '@/context/AppDataContext';
import { useLive } from '@/context/LiveContext';
import { useToast } from '@/context/ToastContext';
import { useJob } from '@/hooks/useJob';
import { api, errorText } from '@/services/apiClient';
import { TopicPicker } from './TopicPicker';
import { CARD, HEADING, INPUT, LABEL, PRIMARY, SECONDARY, SUBTLE } from './ui';

export function LiveGenerateQuiz() {
  const { id = '' } = useParams();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { orgCourses, orgMaterials, orgTopics } = useAppData();
  const { reload } = useLive();
  const { showToast } = useToast();
  const topics = orgTopics.filter((t) => t.courseId === id);
  const ready = orgCourses.find((c) => c.id === id)?.readyDocuments ?? 0;

  const materials = orgMaterials.filter((m) => m.courseId === id && m.status === 'Ready');

  const [files, setFiles] = useState<string[]>([]);
  const [aiTitle, setAiTitle] = useState('');
  const [picked, setPicked] = useState<string[]>(params.get('topic') ? [params.get('topic')!] : []);
  const [difficulty, setDifficulty] = useState('medium');
  const [mcq, setMcq] = useState(4);
  const [blank, setBlank] = useState(1);
  const [title, setTitle] = useState('');
  const [error, setError] = useState('');

  const job = useJob(`quiz_${id}`, async (result) => {
    await reload();
    const warnings = Array.isArray(result.warnings) ? (result.warnings as string[]) : [];
    showToast(warnings[0] ?? 'The quiz draft is ready. Please review it before you publish.', warnings.length ? 'warning' : 'success');
    navigate(`/quizzes/${String(result.quiz_id)}/edit`);
  });
  const total = mcq + blank;

  const generate = (e: React.FormEvent) => {
    e.preventDefault();
    if (total < 1 || total > 50) return setError('Ask for 1 to 50 questions in total.');
    setError('');
    void job.start(async () => {
      const body = { title: aiTitle.trim(), topic_ids: picked, document_ids: files, difficulty, question_counts: { mcq, fill_blank: blank } };
      return (await api.post<{ id: string }>(`/courses/${id}/quizzes/generate`, body)).id;
    });
  };

  const createEmpty = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const quiz = await api.post<{ id: string }>(`/courses/${id}/quizzes`, { title: title.trim() });
      await reload();
      navigate(`/quizzes/${quiz.id}/edit`);
    } catch (err) {
      setError(errorText(err));
    }
  };

  return (
    <CourseLayout>
      <div className="meridian-enter max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-5">
        {error && <Alert>{error}</Alert>}
        <form onSubmit={generate} className={`${CARD} !p-6 flex flex-col gap-5`}>
          <header>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-secondary-container text-on-secondary-container font-label text-label-sm">
              <Sparkles className="w-3.5 h-3.5" aria-hidden="true" /> AI Quiz Studio
            </span>
            <h2 className={`${HEADING} mt-2`}>Generate New Quiz</h2>
            <p className={SUBTLE}>
              Questions come only from the {ready} document(s) the AI has read. You review every question before learners see it.
            </p>
          </header>
          {ready === 0 && (
            <Alert>
              No document is ready yet. <Link className="underline" to={`/courses/${id}/material`}>Upload material first.</Link>
            </Alert>
          )}
          <TopicPicker courseId={id} topics={topics} picked={picked} onChange={setPicked} />
          {materials.length > 1 && (
            <details>
              <summary className="font-label text-label-md text-primary hover:underline cursor-pointer">Use only some files{files.length ? ` (${files.length} chosen)` : ''}</summary>
              <div className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-2">
                {materials.map((m) => (
                  <label key={m.id} className="flex items-center gap-2.5 rounded border border-outline-variant px-3 py-2 font-body text-body-sm text-on-surface cursor-pointer hover:border-primary/60">
                    <input type="checkbox" className="accent-primary" checked={files.includes(m.id)}
                      onChange={(e) => setFiles(e.target.checked ? [...files, m.id] : files.filter((x) => x !== m.id))} />
                    <span className="truncate">{m.title}</span>
                  </label>
                ))}
              </div>
            </details>
          )}
          <div className="flex flex-col gap-1">
            <label htmlFor="ai-title" className={LABEL}>Quiz title (optional)</label>
            <input id="ai-title" className={INPUT} maxLength={200} value={aiTitle} onChange={(e) => setAiTitle(e.target.value)} />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="flex flex-col gap-1">
              <label htmlFor="quiz-mcq" className={LABEL}>Multiple-choice questions</label>
              <input id="quiz-mcq" type="number" min={0} max={50} className={INPUT} value={mcq} onChange={(e) => setMcq(Number(e.target.value))} />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="quiz-blank" className={LABEL}>Fill-in-the-blank questions</label>
              <input id="quiz-blank" type="number" min={0} max={50} className={INPUT} value={blank} onChange={(e) => setBlank(Number(e.target.value))} />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="quiz-difficulty" className={LABEL}>Difficulty</label>
              <select id="quiz-difficulty" className={INPUT} value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
                <option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option>
              </select>
            </div>
          </div>
          <JobProgress job={job} label={`Writing and checking ${total} questions…`} />
          <div className="flex justify-end">
            <button type="submit" disabled={job.running || ready === 0} className={PRIMARY}>
              <Sparkles className="w-4 h-4" /> Generate Quiz Draft
            </button>
          </div>
        </form>

        <form onSubmit={createEmpty} className={`${CARD} flex flex-wrap items-end gap-3`}>
          <div className="flex-1 min-w-[220px] flex flex-col gap-1">
            <label htmlFor="own-quiz" className={LABEL}>Or write a quiz yourself: title</label>
            <input id="own-quiz" className={INPUT} required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <button type="submit" className={SECONDARY}>Create empty quiz</button>
        </form>
      </div>
    </CourseLayout>
  );
}
