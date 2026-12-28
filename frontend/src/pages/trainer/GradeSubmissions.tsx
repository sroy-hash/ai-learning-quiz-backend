import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, FileCode2, Save, Sparkles } from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';

export function GradeSubmissions() {
  const { id } = useParams();
  const { orgAssignments, orgSubmissions, saveSubmissionDraft, publishSubmissionGrade, isReadOnly } = useAppData();

  const assignment = orgAssignments.find((a) => a.id === id);
  const subs = orgSubmissions.filter((s) => s.assignmentId === id);

  const [selectedSubId, setSelectedSubId] = useState<string>(subs[0]?.id ?? '');
  const activeSub = subs.find((s) => s.id === selectedSubId) ?? subs[0];

  const [marks, setMarks] = useState<number>(activeSub?.marks ?? activeSub?.draftMarks ?? activeSub?.aiMarks ?? 0);
  const [feedback, setFeedback] = useState<string>(activeSub?.trainerFeedback || activeSub?.aiFeedback || '');

  useEffect(() => {
    if (!activeSub) return;
    setMarks(activeSub.marks ?? activeSub.draftMarks ?? activeSub.aiMarks ?? 0);
    setFeedback(activeSub.trainerFeedback || activeSub.aiFeedback || '');
  }, [activeSub?.id]);

  if (!assignment) {
    return (
      <div className="max-w-xl mx-auto py-16 px-4 text-center flex flex-col gap-3">
        <h1 className="font-headline text-headline-md text-on-surface">Assignment not found</h1>
        <Link to="/courses/c1/assignments" className="font-label text-primary hover:underline">Back to Assignments</Link>
      </div>
    );
  }

  return (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-5">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="font-mono text-mono-sm text-secondary">{assignment.code} · {assignment.courseTitle}</span>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">{assignment.title}</h1>
          <p className="font-body text-body-sm text-on-surface-variant">
            {subs.length} submission(s) · Max marks: {assignment.totalMarks} · Due {assignment.dueDate}
          </p>
        </div>
        <Link
          to={`/courses/${assignment.courseId}/assignments`}
          className="px-4 py-2 rounded border border-outline-variant font-label text-label-md text-on-surface hover:border-primary"
        >
          Back to Assignments
        </Link>
      </header>

      {subs.length === 0 ? (
        <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-12 text-center font-body text-body-md text-on-surface-variant">
          No learner submissions yet. Once a learner submits from their Assignments page, it appears here for grading.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <aside className="lg:col-span-4 bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden self-start">
            <div className="px-4 py-3 border-b border-outline-variant bg-surface-container-low/60 font-title text-title-md text-on-surface">
              Submission Queue ({subs.length})
            </div>
            <ul className="divide-y divide-outline-variant">
              {subs.map((s) => {
                const selected = s.id === activeSub?.id;
                return (
                  <li key={s.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedSubId(s.id)}
                      className={`w-full text-left px-4 py-3.5 flex items-center justify-between gap-2 cursor-pointer ${
                        selected ? 'bg-primary-container/50 border-l-4 border-primary' : 'hover:bg-surface-container-low/40'
                      }`}
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span className="w-8 h-8 rounded-full bg-primary text-on-primary font-label text-label-sm flex items-center justify-center shrink-0">
                          {s.initials}
                        </span>
                        <div className="min-w-0">
                          <p className="font-label text-label-md text-on-surface truncate">{s.learnerName}</p>
                          <p className="font-body text-[11px] text-on-surface-variant">{s.submittedAt}</p>
                        </div>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded-full font-label text-[11px] shrink-0 ${
                          s.status === 'Graded'
                            ? 'bg-success-container text-on-success-container'
                            : 'bg-warning-container text-on-warning-container'
                        }`}
                      >
                        {s.status === 'Graded' ? `${s.marks}/${assignment.totalMarks}` : 'Pending'}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </aside>

          {activeSub && (
            <section className="lg:col-span-8 flex flex-col gap-5">
              <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-outline-variant">
                  <div className="flex items-center gap-2">
                    <FileCode2 className="w-5 h-5 text-primary" />
                    <div>
                      <p className="font-label text-label-md text-on-surface">{activeSub.fileName}</p>
                      <p className="font-body text-[11px] text-on-surface-variant">{activeSub.fileMeta}</p>
                    </div>
                  </div>
                  <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-secondary-container text-on-secondary-container font-label text-label-sm">
                    <Sparkles className="w-3.5 h-3.5" />
                    AI Suggested: {activeSub.aiMarks ?? '—'} / {assignment.totalMarks}
                  </span>
                </div>

                <p className="font-body text-body-md text-on-surface">{activeSub.summaryNotes}</p>

                <pre className="rounded-md bg-graphite text-pure-white p-4 font-mono text-mono-sm overflow-x-auto leading-relaxed">
                  {activeSub.fileContent}
                </pre>

                <div className="rounded bg-surface-container-low p-3 font-mono text-mono-sm text-secondary">
                  Benchmark: {activeSub.benchmarkOutput}
                </div>
              </div>

              <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4">
                <h2 className="font-title text-title-md text-on-surface">Trainer Evaluation</h2>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
                  <div className="flex flex-col gap-1">
                    <label htmlFor="grade-marks" className="font-label text-label-sm text-on-surface-variant">
                      Final Marks (out of {assignment.totalMarks})
                    </label>
                    <input
                      id="grade-marks"
                      name="finalMarks"
                      type="number"
                      min={0}
                      max={assignment.totalMarks}
                      value={marks}
                      onChange={(e) => setMarks(Number(e.target.value))}
                      className="rounded border border-outline-variant bg-surface px-3 py-2 font-display text-headline-sm text-primary tabular-nums focus:border-primary focus:outline-none"
                    />
                  </div>
                  <div className="sm:col-span-2 flex flex-wrap gap-2">
                    {activeSub.rubric.map((r) => (
                      <div key={r.criterion} className="rounded border border-outline-variant bg-surface-container-low/50 px-3 py-2 text-[12px]">
                        <span className="font-label text-on-surface">{r.criterion}:</span>{' '}
                        <span className="font-mono text-primary">{r.score ?? '—'}/{r.points}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="grade-feedback" className="font-label text-label-sm text-on-surface-variant">
                    Trainer Feedback (visible to learner once published)
                  </label>
                  <textarea
                    id="grade-feedback"
                    name="trainerFeedback"
                    rows={4}
                    value={feedback}
                    onChange={(e) => setFeedback(e.target.value)}
                    className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
                  />
                </div>

                <div className="flex flex-wrap items-center justify-end gap-2.5 pt-2">
                  <button
                    type="button"
                    disabled={isReadOnly}
                    onClick={() => saveSubmissionDraft(activeSub.id, marks, feedback)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded border border-outline-variant font-label text-label-md text-on-surface hover:border-primary cursor-pointer"
                  >
                    <Save className="w-4 h-4" />
                    Save Draft
                  </button>
                  <button
                    type="button"
                    disabled={isReadOnly}
                    onClick={() => publishSubmissionGrade(activeSub.id, marks, feedback)}
                    className="inline-flex items-center gap-1.5 px-5 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
                  >
                    <CheckCircle2 className="w-4 h-4" />
                    {activeSub.status === 'Graded' ? 'Update Published Grade' : 'Publish Grade'}
                  </button>
                </div>
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
