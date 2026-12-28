import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CourseLayout } from '@/layouts/CourseLayout';
import { Icon } from '@/components/common/Icon';
import { useAppData } from '@/context/AppDataContext';

export function Topics() {
  const { id = 'c1' } = useParams();
  const { orgTopics, addTopic, deleteTopic, isReadOnly } = useAppData();
  const courseTopics = orgTopics.filter((t) => t.courseId === id);

  const [title, setTitle] = useState('');
  const [summary, setSummary] = useState('');

  const handleAdd = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    addTopic({
      courseId: id,
      title: title.trim(),
      summary: summary.trim() || 'Key concepts extracted from course documents.',
      docsCount: 1,
      questionsCount: 0,
    });
    setTitle('');
    setSummary('');
  };

  return (
    <CourseLayout>
      <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-6">
        <section className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 shadow-sm">
          <h2 className="font-headline text-headline-sm text-on-surface mb-3">Add Course Topic</h2>
          <form onSubmit={handleAdd} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
            <div className="md:col-span-4 flex flex-col gap-1">
              <label htmlFor="topic-title" className="font-label text-label-sm text-on-surface-variant">Topic name</label>
              <input
                id="topic-title"
                name="topicTitle"
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Reranking & Cross-Encoders"
                className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
            </div>
            <div className="md:col-span-6 flex flex-col gap-1">
              <label htmlFor="topic-summary" className="font-label text-label-sm text-on-surface-variant">Description</label>
              <input
                id="topic-summary"
                name="topicSummary"
                type="text"
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                placeholder="Brief summary of learning outcomes"
                className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
            </div>
            <div className="md:col-span-2">
              <button
                type="submit"
                disabled={isReadOnly}
                className="w-full inline-flex items-center justify-center gap-1 rounded bg-primary text-on-primary px-4 py-2.5 font-label text-label-md hover:bg-on-primary-container cursor-pointer"
              >
                <Icon name="add" className="text-[18px]" />
                Add
              </button>
            </div>
          </form>
        </section>

        <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {courseTopics.map((topic) => (
            <article
              key={topic.id}
              className="meridian-card-hover bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="px-2 py-0.5 rounded bg-primary-container text-on-primary-container font-mono text-[11px]">
                  Topic {topic.order}
                </span>
                <button
                  type="button"
                  disabled={isReadOnly}
                  onClick={() => deleteTopic(topic.id)}
                  className="font-label text-[11px] text-error hover:underline cursor-pointer"
                >
                  Remove
                </button>
              </div>
              <h3 className="font-title text-title-md text-on-surface">{topic.title}</h3>
              <p className="font-body text-body-sm text-on-surface-variant flex-1">{topic.summary}</p>
              <div className="pt-3 border-t border-outline-variant flex items-center justify-between text-body-sm">
                <span className="text-on-surface-variant tabular-nums">
                  {topic.docsCount} docs · {topic.questionsCount} questions
                </span>
                <Link
                  to={`/courses/${id}/quizzes/new`}
                  className="font-label text-label-sm text-primary hover:underline"
                >
                  Generate Quiz
                </Link>
              </div>
            </article>
          ))}
        </section>
      </div>
    </CourseLayout>
  );
}
