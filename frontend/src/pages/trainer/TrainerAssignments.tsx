import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Loader2, Plus, Sparkles } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { mockGenerateAssignmentDraft } from '@/services/mockAiService';

export function TrainerAssignments() {
  const { id = 'c1' } = useParams();
  const { orgCourses, orgAssignments, orgTopics, orgSubmissions, createAssignment, updateAssignment, recordMockAIUsage, isReadOnly } = useAppData();
  const { authenticatedUser, effectiveOrgId } = useAuth();
  const { showToast } = useToast();
  const course = orgCourses.find((c) => c.id === id);
  const courseAssignments = orgAssignments.filter((a) => a.courseId === id);

  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState('');
  const [topic, setTopic] = useState(orgTopics.find((t) => t.courseId === id)?.title ?? 'Core Concepts');
  const [desc, setDesc] = useState('');
  const [dueIso, setDueIso] = useState('2026-12-30');
  const [marks, setMarks] = useState(100);
  const [drafting, setDrafting] = useState(false);

  const handleAiDraft = async () => {
    if (isReadOnly) return;
    const operationId = `op-assign-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const originOrgId = effectiveOrgId;
    const originAccountId = authenticatedUser?.id;
    const originCourseId = course?.id ?? id;
    setDrafting(true);
    try {
      const draft = await mockGenerateAssignmentDraft(course?.title ?? 'Course', topic);
      setTitle(draft.title);
      setDesc(draft.description);
      if (originOrgId && originAccountId) {
        recordMockAIUsage({
          operationId,
          orgId: originOrgId,
          accountId: originAccountId,
          courseId: originCourseId,
          feature: 'assignment_generation',
          modelId: 'meridian-pro-demo',
          inputTokens: 10500,
          outputTokens: 3600,
        });
      }
      showToast('AI assignment draft filled.', 'success');
    } finally {
      setDrafting(false);
    }
  };

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (isReadOnly || !title.trim() || !course) return;
    createAssignment({
      courseId: id,
      courseTitle: course?.title ?? 'Course',
      topic,
      title: title.trim(),
      description: desc.trim() || `Complete the hands-on ${topic} assignment.`,
      instructions: `Submit your working solution with brief README observations for ${topic}.`,
      requirements: 'Source files or notebook, runnable test steps, and written trade-off notes.',
      dueDate: new Date(dueIso).toLocaleDateString('en-US', { month: 'short', day: '2-digit', year: 'numeric' }),
      dueIso,
      daysLeftLabel: 'Upcoming',
      totalMarks: marks,
      status: 'Published',
      enrolled: course?.enrolledCount ?? 24,
      resubmittable: true,
      rubric: [
        { criterion: 'Correctness & tests', points: Math.round(marks * 0.4) },
        { criterion: 'Architecture & clarity', points: Math.round(marks * 0.3) },
        { criterion: 'Analysis & benchmarks', points: marks - Math.round(marks * 0.7) },
      ],
    });
    setTitle('');
    setDesc('');
    setShowCreate(false);
  };

  return (
    <CourseLayout>
      <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-6">
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-headline text-headline-md text-on-surface">Trainer Assignments</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Create assignments, track learner submissions, and launch the grading workspace.
            </p>
          </div>
          <button
            type="button"
            disabled={isReadOnly}
            onClick={() => setShowCreate((s) => !s)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            {showCreate ? 'Close Form' : 'New Assignment'}
          </button>
        </section>

        {showCreate && (
          <form
            onSubmit={handleCreate}
            className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-4 shadow-sm"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-title text-title-md text-on-surface">Create Assignment</h3>
              <button
                type="button"
                disabled={drafting}
                onClick={handleAiDraft}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-secondary/50 bg-secondary-container/50 text-on-secondary-container font-label text-label-sm hover:bg-secondary hover:text-on-secondary cursor-pointer"
              >
                {drafting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                Draft with AI
              </button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
              <input
                id="trainer-assignment-title"
                name="assignmentTitle"
                type="text"
                required
                aria-label="Assignment title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Assignment title"
                className="md:col-span-5 rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
              <input
                id="trainer-assignment-topic"
                name="assignmentTopic"
                type="text"
                aria-label="Assignment topic"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="Topic"
                className="md:col-span-3 rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
              <input
                id="trainer-assignment-due"
                name="assignmentDueDate"
                type="date"
                aria-label="Assignment due date"
                value={dueIso}
                onChange={(e) => setDueIso(e.target.value)}
                className="md:col-span-2 rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
              <input
                id="trainer-assignment-marks"
                name="assignmentTotalMarks"
                type="number"
                aria-label="Assignment total marks"
                min={10}
                max={200}
                value={marks}
                onChange={(e) => setMarks(Number(e.target.value))}
                className="md:col-span-2 rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
            </div>
            <textarea
              id="trainer-assignment-description"
              name="assignmentDescription"
              aria-label="Assignment description"
              rows={2}
              value={desc}
              onChange={(e) => setDesc(e.target.value)}
              placeholder="Assignment description & learning goals"
              className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
            />
            <div className="flex justify-end gap-2">
              <button type="submit" className="px-5 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer">
                Publish Assignment
              </button>
            </div>
          </form>
        )}

        <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {courseAssignments.length === 0 ? (
            <div className="md:col-span-2 bg-surface-container-lowest border border-outline-variant rounded-md p-10 text-center font-body text-body-md text-on-surface-variant">
              No assignments in this course yet. Create one above to make it visible to learners.
            </div>
          ) : (
            courseAssignments.map((a) => {
              const subs = orgSubmissions.filter((s) => s.assignmentId === a.id);
              const graded = subs.filter((s) => s.status === 'Graded').length;
              const pending = subs.filter((s) => s.status === 'Submitted').length;
              return (
                <article
                  key={a.id}
                  className="meridian-card-hover bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="font-mono text-[11px] text-on-surface-variant">{a.code} · {a.topic}</span>
                      <h3 className="font-title text-title-md text-on-surface mt-0.5">{a.title}</h3>
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded-full font-label text-[11px] ${
                        a.status === 'Draft'
                          ? 'bg-warning-container text-on-warning-container'
                          : 'bg-success-container text-on-success-container'
                      }`}
                    >
                      {a.status}
                    </span>
                  </div>
                  <p className="font-body text-body-sm text-on-surface-variant flex-1">{a.description}</p>
                  <div className="grid grid-cols-3 gap-2 pt-2 border-t border-outline-variant text-center">
                    <div>
                      <p className="font-display text-title-md text-on-surface tabular-nums">{subs.length}</p>
                      <p className="font-body text-[11px] text-on-surface-variant">Submitted</p>
                    </div>
                    <div>
                      <p className="font-display text-title-md text-warning tabular-nums">{pending}</p>
                      <p className="font-body text-[11px] text-on-surface-variant">Pending</p>
                    </div>
                    <div>
                      <p className="font-display text-title-md text-success tabular-nums">{graded}</p>
                      <p className="font-body text-[11px] text-on-surface-variant">Graded</p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                    <span className="font-body text-body-sm text-on-surface-variant">Due {a.dueDate} · {a.totalMarks} pts</span>
                    <div className="flex items-center gap-2">
                      {a.status === 'Draft' && (
                        <button
                          type="button"
                          disabled={isReadOnly}
                          onClick={() => updateAssignment(a.id, { status: 'Published' })}
                          className="px-3 py-1.5 rounded border border-primary text-primary font-label text-label-sm hover:bg-primary-container cursor-pointer"
                        >
                          Publish
                        </button>
                      )}
                      <Link
                        to={`/assignments/${a.id}/submissions`}
                        className="px-3.5 py-1.5 rounded bg-primary text-on-primary font-label text-label-sm hover:bg-on-primary-container"
                      >
                        Grade Submissions
                      </Link>
                    </div>
                  </div>
                </article>
              );
            })
          )}
        </section>
      </div>
    </CourseLayout>
  );
}
