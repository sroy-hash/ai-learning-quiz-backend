import { LIVE } from '@/config';
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import { Icon } from '@/components/common/Icon';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';

export function CourseList() {
  const { orgCourses, addCourse, isReadOnly } = useAppData();
  const { effectiveRole, currentUser } = useAuth();
  const role = effectiveRole ?? 'learner';
  const isStaff = role === 'admin' || role === 'trainer';

  const [query, setQuery] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState('');
  const [desc, setDesc] = useState('');

  const filtered = orgCourses.filter(
    (c) =>
      c.title.toLowerCase().includes(query.toLowerCase()) ||
      c.code.toLowerCase().includes(query.toLowerCase()) ||
      c.description.toLowerCase().includes(query.toLowerCase())
  );

  const handleCreate = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    addCourse({
      title,
      description: desc,
      accent: 'primary',
      icon: 'menu_book',
      creator: currentUser?.name ?? 'Rohan Mehta',
    });
    setTitle('');
    setDesc('');
    setShowCreate(false);
  };

  return (
    <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <section className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">
            {role === 'learner' ? 'My Courses' : 'Courses'}
          </h1>
          <p className="font-body text-body-md text-on-surface-variant">
            {role === 'learner'
              ? LIVE ? 'Open any course to take its quizzes, hand in assignments, or ask the AI Tutor.' : 'Open any course to check off lessons, track progress, take quizzes, or ask the AI Tutor.'
              : 'Browse, create, and manage AI-enabled courses across your workspace.'}
          </p>
        </div>
        {isStaff && !isReadOnly && (
          <button
            type="button"
            onClick={() => setShowCreate((s) => !s)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            {showCreate ? 'Close' : 'New Course'}
          </button>
        )}
      </section>

      {showCreate && isStaff && (
        <form
          onSubmit={handleCreate}
          className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 grid grid-cols-1 md:grid-cols-12 gap-3 items-end shadow-sm"
        >
          <div className="md:col-span-4 flex flex-col gap-1">
            <label htmlFor="nc-title" className="font-label text-label-sm text-on-surface-variant">Course title</label>
            <input
              id="nc-title"
              name="courseTitle"
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Agentic Systems Design"
              className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
            />
          </div>
          <div className="md:col-span-6 flex flex-col gap-1">
            <label htmlFor="nc-desc" className="font-label text-label-sm text-on-surface-variant">Description</label>
            <input
              id="nc-desc"
              name="courseDescription"
              type="text"
              value={desc}
              onChange={(e) => setDesc(e.target.value)}
              placeholder="Brief curriculum summary"
              className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
            />
          </div>
          <div className="md:col-span-2">
            <button
              type="submit"
              className="w-full px-4 py-2.5 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
            >
              Create
            </button>
          </div>
        </form>
      )}

      <div className="relative max-w-md">
        <Search className="w-4 h-4 text-on-surface-variant absolute left-3 top-1/2 -translate-y-1/2" />
        <input
          id="course-search"
          name="courseSearch"
          type="search"
          aria-label="Search courses"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search courses by title, code, or topic..."
          className="w-full rounded border border-outline-variant bg-surface-container-lowest pl-9 pr-3.5 py-2 font-body text-body-md focus:border-primary focus:outline-none"
        />
      </div>

      <section className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {filtered.map((course) => {
          const totalLessons = course.modules.reduce((s, m) => s + m.lessons.length, 0);
          const doneLessons = course.modules.reduce((s, m) => s + m.lessons.filter((l) => l.completed).length, 0);
          return (
            <Link
              key={course.id}
              to={`/courses/${course.id}`}
              className="ml-card-hover bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3"
            >
              <div className="flex items-start justify-between gap-2">
                <span
                  className={`w-10 h-10 rounded flex items-center justify-center shrink-0 ${
                    course.accent === 'secondary'
                      ? 'bg-secondary-container text-on-secondary-container'
                      : 'bg-primary-container text-on-primary-container'
                  }`}
                >
                  <Icon name={course.icon} className="text-[22px]" />
                </span>
                <span className="px-2 py-0.5 rounded-full bg-surface-container-low font-mono text-[11px] text-on-surface-variant">
                  {course.code}
                </span>
              </div>
              <div>
                <h2 className="font-title text-title-md text-on-surface">{course.title}</h2>
                <p className="font-body text-body-sm text-on-surface-variant mt-1 line-clamp-2">
                  {course.description}
                </p>
              </div>
              {role === 'learner' && (
                <div className="flex flex-col gap-1 pt-1">
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="text-on-surface-variant tabular-nums">{LIVE ? 'Quizzes done' : `${doneLessons}/${totalLessons} lessons`}</span>
                    <span className="font-label text-primary tabular-nums">{course.progress}%</span>
                  </div>
                  <div className="h-2 rounded-full bg-surface-container overflow-hidden">
                    <div className="h-full bg-primary rounded-full ml-progress-fill" style={{ width: `${course.progress}%` }} />
                  </div>
                </div>
              )}
              <div className="pt-3 mt-auto border-t border-outline-variant flex items-center justify-between text-body-sm text-on-surface-variant">
                <span>{course.creator}</span>
                <span className="tabular-nums">
                  {isStaff ? `${course.enrolledCount} learners · ${course.avgScore}% avg` : `Next: ${course.lastModuleLabel.split('·')[0].trim()}`}
                </span>
              </div>
            </Link>
          );
        })}
      </section>
    </div>
  );
}
