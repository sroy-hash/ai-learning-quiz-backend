import React, { useState } from 'react';
import { useAuth } from '@/context/AuthContext';

export function LearnerSettings() {
  const { currentUser, updateCurrentUser, isReadOnly } = useAuth();
  const [name, setName] = useState(currentUser?.name ?? 'Asha Kulkarni');
  const [weeklyGoal, setWeeklyGoal] = useState(currentUser?.weeklyGoalSessions ?? 5);
  const [emailReminders, setEmailReminders] = useState(currentUser?.preferences?.emailReminders ?? true);
  const [autosaveQuizzes, setAutosaveQuizzes] = useState(currentUser?.preferences?.autosaveQuizzes ?? true);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    if (isReadOnly) return;
    updateCurrentUser({
      name,
      weeklyGoalSessions: weeklyGoal,
      preferences: {
        docProcessing: false,
        quizCompletions: true,
        assignmentSubmissions: true,
        aiQualityReports: false,
        emailReminders,
        autosaveQuizzes,
      },
    });
  };

  return (
    <div className="ml-enter max-w-2xl mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <header>
        <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">Learner Settings</h1>
        <p className="font-body text-body-md text-on-surface-variant">
          Manage your study preferences, reminders, and weekly goals.
        </p>
      </header>

      <form onSubmit={handleSave} className="bg-surface-container-lowest border border-outline-variant rounded-md p-6 flex flex-col gap-5 shadow-sm">
        <div className="flex flex-col gap-1">
          <label htmlFor="ls-name" className="font-label text-label-md text-on-surface">Full Name</label>
          <input
            id="ls-name"
            name="fullName"
            type="text"
            autoComplete="name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
          />
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor="ls-goal" className="font-label text-label-md text-on-surface">
            Weekly Study Sessions Goal ({weeklyGoal})
          </label>
          <input
            id="ls-goal"
            name="weeklyGoalSessions"
            type="range"
            min={1}
            max={10}
            value={weeklyGoal}
            onChange={(e) => setWeeklyGoal(Number(e.target.value))}
            className="accent-primary"
          />
        </div>

        <div className="flex flex-col gap-2.5 pt-2 border-t border-outline-variant">
          <label htmlFor="ls-email-reminders" className="flex items-center gap-2.5 font-body text-body-md cursor-pointer">
            <input id="ls-email-reminders" name="emailReminders" type="checkbox" checked={emailReminders} onChange={(e) => setEmailReminders(e.target.checked)} className="accent-primary" />
            Assignment &amp; quiz deadline reminders
          </label>
          <label htmlFor="ls-autosave-quizzes" className="flex items-center gap-2.5 font-body text-body-md cursor-pointer">
            <input id="ls-autosave-quizzes" name="autosaveQuizzes" type="checkbox" checked={autosaveQuizzes} onChange={(e) => setAutosaveQuizzes(e.target.checked)} className="accent-primary" />
            Autosave quiz answers locally while attempting
          </label>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isReadOnly}
            className="px-5 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
          >
            Save preferences
          </button>
        </div>
      </form>
    </div>
  );
}
