import React, { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Loader2, Sparkles } from 'lucide-react';
import { CourseLayout } from '@/layouts/CourseLayout';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { mockGenerateQuizQuestions } from '@/services/mockAiService';

export function GenerateQuiz() {
  const { id = 'c1' } = useParams();
  const navigate = useNavigate();
  const { orgCourses, orgTopics, orgMaterials, createQuiz, recordMockAIUsage, isReadOnly } = useAppData();
  const { authenticatedUser, effectiveOrgId } = useAuth();
  const { showToast } = useToast();

  const course = orgCourses.find((c) => c.id === id);
  const topics = orgTopics.filter((t) => t.courseId === id);
  const materials = orgMaterials.filter((m) => m.courseId === id && m.status === 'Ready');

  const [title, setTitle] = useState(`${course?.shortTitle ?? 'Course'} Practice Quiz`);
  const [topic, setTopic] = useState(topics[0]?.title ?? 'Core Concepts');
  const [difficulty, setDifficulty] = useState<'Easy' | 'Medium' | 'Hard'>('Medium');
  const [count, setCount] = useState(4);
  const [timeLimit, setTimeLimit] = useState(20);
  const [dueIso, setDueIso] = useState('2026-12-30');
  const [generating, setGenerating] = useState(false);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isReadOnly || !course) return;
    const operationId = `op-quizgen-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const originOrgId = effectiveOrgId;
    const originAccountId = authenticatedUser?.id;
    const originCourseId = course.id;
    setGenerating(true);
    try {
      const questions = await mockGenerateQuizQuestions({
        courseTitle: course?.title ?? 'Course',
        topic,
        difficulty,
        count,
        materials,
      });
      const created = createQuiz({
        courseId: id,
        title: title.trim() || `${topic} Quiz`,
        description: `AI-generated ${difficulty.toLowerCase()} assessment grounded in ${materials[0]?.title ?? 'course materials'}.`,
        topic,
        difficulty,
        timeLimitMin: timeLimit,
        dueDate: new Date(dueIso).toLocaleDateString('en-US', { month: 'short', day: '2-digit', year: 'numeric' }),
        dueIso,
        status: 'Draft',
        sourceDocs: materials.slice(0, 2).map((m) => m.title),
        questions,
      });
      if (created && originOrgId && originAccountId) {
        recordMockAIUsage({
          operationId,
          orgId: originOrgId,
          accountId: originAccountId,
          courseId: originCourseId,
          feature: 'quiz_generation',
          modelId: 'meridian-pro-demo',
          inputTokens: 8000 + materials.length * 2400 + count * 600,
          outputTokens: 1200 + count * 780,
        });
      }
      showToast(`Generated ${questions.length} draft questions! Review before publishing.`, 'success');
      if (created) navigate(`/quizzes/${created.id}/edit`);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <CourseLayout>
      <div className="meridian-enter max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <form
          onSubmit={handleGenerate}
          className="bg-surface-container-lowest border border-outline-variant rounded-md p-6 flex flex-col gap-5 shadow-sm"
        >
          <header>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-secondary-container text-on-secondary-container font-label text-label-sm">
              <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
              AI Quiz Studio (Mock Generation)
            </span>
            <h2 className="font-headline text-headline-md text-on-surface mt-2">Generate New Quiz</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Draft questions grounded in {materials.length} indexed material(s). You can edit every question before publishing to learners.
            </p>
          </header>

          <div className="flex flex-col gap-1">
            <label htmlFor="quiz-title" className="font-label text-label-md text-on-surface">Quiz title</label>
            <input
              id="quiz-title"
              name="quizTitle"
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="flex flex-col gap-1">
              <label htmlFor="quiz-topic" className="font-label text-label-md text-on-surface">Focus topic</label>
              <input
                id="quiz-topic"
                name="quizTopic"
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                list="course-topics-list"
                className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
              <datalist id="course-topics-list">
                {topics.map((t) => (
                  <option key={t.id} value={t.title} />
                ))}
              </datalist>
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor="quiz-diff" className="font-label text-label-md text-on-surface">Difficulty</label>
              <select
                id="quiz-diff"
                name="quizDifficulty"
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value as 'Easy' | 'Medium' | 'Hard')}
                className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              >
                <option value="Easy">Easy</option>
                <option value="Medium">Medium</option>
                <option value="Hard">Hard</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="flex flex-col gap-1">
              <label htmlFor="quiz-count" className="font-label text-label-md text-on-surface">Questions</label>
              <input
                id="quiz-count"
                name="questionCount"
                type="number"
                min={2}
                max={10}
                value={count}
                onChange={(e) => setCount(Number(e.target.value))}
                className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="quiz-limit" className="font-label text-label-md text-on-surface">Time limit (min)</label>
              <input
                id="quiz-limit"
                name="timeLimitMin"
                type="number"
                min={5}
                max={90}
                value={timeLimit}
                onChange={(e) => setTimeLimit(Number(e.target.value))}
                className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label htmlFor="quiz-due" className="font-label text-label-md text-on-surface">Due date</label>
              <input
                id="quiz-due"
                name="dueDate"
                type="date"
                value={dueIso}
                onChange={(e) => setDueIso(e.target.value)}
                className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
            </div>
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => navigate(`/courses/${id}/quizzes`)}
              className="px-4 py-2 rounded border border-outline-variant font-label text-label-md text-on-surface hover:border-primary cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={generating || isReadOnly}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
            >
              {generating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              {generating ? 'Generating Draft...' : 'Generate Quiz Draft'}
            </button>
          </div>
        </form>
      </div>
    </CourseLayout>
  );
}
