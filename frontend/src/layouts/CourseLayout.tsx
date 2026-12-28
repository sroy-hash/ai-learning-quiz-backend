import { LIVE } from '@/config';
import React from 'react';
import { useParams } from 'react-router-dom';
import { CourseTabs } from '@/components/navigation/CourseTabs';
import { useAppData } from '@/context/AppDataContext';
import { Icon } from '@/components/common/Icon';

export function CourseLayout({ children }: { children: React.ReactNode }) {
  const { id } = useParams();
  const { orgCourses } = useAppData();
  const course = orgCourses.find((c) => c.id === id);

  if (!course) {
    return (
      <div className="max-w-xl mx-auto py-16 px-4 text-center flex flex-col gap-3">
        <h2 className="font-headline text-headline-md text-on-surface">{LIVE ? 'Course not found' : 'Course not found in this organisation'}</h2>
        <p className="font-body text-body-sm text-on-surface-variant">
          This course does not exist or belongs to a different organisation.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col min-w-0">
      <div className="bg-surface-container-lowest border-b border-outline-variant px-gutter-md lg:px-gutter-xl py-4">
        <div className="max-w-[1400px] mx-auto flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <span
              className={`w-10 h-10 rounded flex items-center justify-center shrink-0 ${
                course.accent === 'secondary'
                  ? 'bg-secondary-container text-on-secondary-container'
                  : 'bg-primary-container text-on-primary-container'
              }`}
            >
              <Icon name={course.icon} className="text-[22px]" />
            </span>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-mono text-mono-sm text-on-surface-variant">{course.code}</span>
                <span className="px-2 py-0.5 rounded-full bg-success-container text-on-success-container font-label text-[11px]">
                  {course.status}
                </span>
              </div>
              <h1 className="font-headline text-headline-sm text-on-surface truncate">
                {course.title}
              </h1>
            </div>
          </div>
          <p className="font-body text-body-sm text-on-surface-variant">
            {course.enrolledCount} learners · Instructor: {course.creator}
          </p>
        </div>
      </div>
      <CourseTabs courseId={course.id} />
      <div className="flex-1 min-w-0">{children}</div>
    </div>
  );
}
