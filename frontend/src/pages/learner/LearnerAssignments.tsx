import React, { useState } from 'react';
import { useParams } from 'react-router-dom';
import { CheckCircle2, Clock, Send } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';

export function LearnerAssignments() {
  const { id = 'c1' } = useParams();
  const { orgAssignments, orgSubmissions, submitLearnerAssignment, isReadOnly } = useAppData();
  const { currentUser } = useAuth();

  const list = orgAssignments.filter((a) => a.status !== 'Draft' && a.courseId === id);

  const [activeId, setActiveId] = useState<string | null>(null);
  const [fileName, setFileName] = useState('');
  const [notes, setNotes] = useState('');
  const [content, setContent] = useState('');

  const handleSubmit = (e: React.FormEvent, assignmentId: string) => {
    e.preventDefault();
    if (!currentUser) return;
    submitLearnerAssignment({
      assignmentId,
      learner: currentUser,
      fileName: fileName.trim() || `submission_${currentUser.initials.toLowerCase()}.py`,
      summaryNotes: notes.trim() || 'Completed solution matching assignment rubric.',
      fileContent: content.trim() || '# Solution submitted via Meridian Learn Learner Portal',
    });
    setActiveId(null);
    setFileName('');
    setNotes('');
    setContent('');
  };

  return (
    <CourseLayout>
      <div className="ml-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-5">
        <header>
          <h2 className="font-headline text-headline-md text-on-surface">Learner Assignments</h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            View open assignments, submit your work, and inspect published trainer grades and feedback.
          </p>
        </header>

        <div className="grid grid-cols-1 gap-4">
          {list.length === 0 ? (
            <div className="bg-surface-container-lowest border border-outline-variant rounded-md p-10 text-center font-body text-body-md text-on-surface-variant">
              No published assignments available right now.
            </div>
          ) : (
            list.map((a) => {
              const mySub = orgSubmissions.find(
                (s) => s.assignmentId === a.id && s.learnerId === currentUser?.id
              );
              const isExpanded = activeId === a.id;

              return (
                <article
                  key={a.id}
                  className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4 shadow-sm"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <span className="font-mono text-[11px] text-secondary">{a.code} · {a.courseTitle}</span>
                      <h3 className="font-headline text-headline-sm text-on-surface mt-0.5">{a.title}</h3>
                      <p className="font-body text-body-sm text-on-surface-variant mt-1 max-w-2xl">
                        {a.description}
                      </p>
                    </div>
                    <div className="flex flex-col items-end gap-1.5">
                      <span
                        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full font-label text-[11px] ${
                          mySub?.status === 'Graded'
                            ? 'bg-success-container text-on-success-container'
                            : mySub?.status === 'Submitted'
                            ? 'bg-primary-container text-on-primary-container'
                            : 'bg-warning-container text-on-warning-container'
                        }`}
                      >
                        {mySub?.status === 'Graded' ? (
                          <><CheckCircle2 className="w-3.5 h-3.5" /> Graded: {mySub.marks}/{a.totalMarks}</>
                        ) : mySub?.status === 'Submitted' ? (
                          <><Clock className="w-3.5 h-3.5" /> Submitted (Awaiting Grade)</>
                        ) : (
                          'Not Submitted'
                        )}
                      </span>
                      <span className="font-body text-[12px] text-on-surface-variant">
                        Due {a.dueDate} · {a.totalMarks} pts
                      </span>
                    </div>
                  </div>

                  {mySub?.status === 'Graded' && mySub.trainerFeedback && (
                    <div className="rounded-md bg-success-container/35 border border-success/40 p-4">
                      <p className="font-label text-label-sm text-on-success-container">
                        Published Trainer Feedback ({mySub.marks}/{a.totalMarks})
                      </p>
                      <p className="font-body text-body-sm text-on-surface mt-1">{mySub.trainerFeedback}</p>
                    </div>
                  )}

                  {mySub?.status !== 'Graded' && (
                    <div className="flex items-center justify-end">
                      <button
                        type="button"
                        disabled={isReadOnly}
                        onClick={() => setActiveId(isExpanded ? null : a.id)}
                        className="px-4 py-2 rounded bg-primary text-on-primary font-label text-label-sm hover:bg-on-primary-container cursor-pointer"
                      >
                        {isExpanded ? 'Close Submission Form' : mySub ? 'Update Submission' : 'Submit Assignment'}
                      </button>
                    </div>
                  )}

                  {isExpanded && (
                    <form
                      onSubmit={(e) => handleSubmit(e, a.id)}
                      className="pt-4 border-t border-outline-variant flex flex-col gap-3"
                    >
                      <input
                        id={`assignment-file-${a.id}`}
                        name={`assignmentFile-${a.id}`}
                        type="text"
                        aria-label={`Artifact file name for ${a.title}`}
                        value={fileName}
                        onChange={(e) => setFileName(e.target.value)}
                        placeholder="Artifact file name (e.g., async_fetcher_solution.py)"
                        className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
                      />
                      <input
                        id={`assignment-notes-${a.id}`}
                        name={`assignmentNotes-${a.id}`}
                        type="text"
                        aria-label={`Summary notes for ${a.title}`}
                        value={notes}
                        onChange={(e) => setNotes(e.target.value)}
                        placeholder="Brief summary of your approach & benchmark results"
                        className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
                      />
                      <textarea
                        id={`assignment-content-${a.id}`}
                        name={`assignmentContent-${a.id}`}
                        rows={3}
                        aria-label={`Submission content for ${a.title}`}
                        value={content}
                        onChange={(e) => setContent(e.target.value)}
                        placeholder="Paste code snippet, benchmark output, or repository URL..."
                        className="rounded border border-outline-variant bg-surface px-3 py-2 font-mono text-mono-sm focus:border-primary focus:outline-none"
                      />
                      <div className="flex justify-end">
                        <button
                          type="submit"
                          className="inline-flex items-center gap-1.5 px-5 py-2 rounded bg-success text-on-success font-label text-label-md hover:opacity-90 cursor-pointer"
                        >
                          <Send className="w-4 h-4" />
                          Submit for Grading
                        </button>
                      </div>
                    </form>
                  )}
                </article>
              );
            })
          )}
        </div>
      </div>
    </CourseLayout>
  );
}
