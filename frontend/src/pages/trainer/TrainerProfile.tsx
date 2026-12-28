import React, { useState } from 'react';
import { useAuth } from '@/context/AuthContext';

export function TrainerProfile() {
  const { currentUser, updateCurrentUser, isReadOnly } = useAuth();
  const [name, setName] = useState(currentUser?.name ?? 'Rohan Mehta');
  const [designation, setDesignation] = useState(currentUser?.designation ?? 'Lead AI Curriculum Trainer');
  const [phone, setPhone] = useState(currentUser?.phone ?? '+91 98204 11420');
  const [prefs, setPrefs] = useState(
    currentUser?.preferences ?? {
      docProcessing: true,
      quizCompletions: true,
      assignmentSubmissions: true,
      aiQualityReports: true,
      emailReminders: true,
      autosaveQuizzes: true,
    }
  );

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    if (isReadOnly) return;
    updateCurrentUser({ name, designation, phone, preferences: prefs });
  };

  return (
    <div className="meridian-enter max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <header className="flex items-center gap-4">
        <span className="w-14 h-14 rounded-full bg-primary text-on-primary font-headline text-headline-md flex items-center justify-center shrink-0">
          {currentUser?.initials ?? 'RM'}
        </span>
        <div>
          <h1 className="font-headline text-headline-md text-on-surface">{currentUser?.name}</h1>
          <p className="font-body text-body-md text-on-surface-variant">{currentUser?.email}</p>
        </div>
      </header>

      <form onSubmit={handleSave} className="bg-surface-container-lowest border border-outline-variant rounded-md p-6 flex flex-col gap-5 shadow-sm">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="flex flex-col gap-1">
            <label htmlFor="tp-name" className="font-label text-label-sm text-on-surface-variant">Full Name</label>
            <input
              id="tp-name"
              name="fullName"
              type="text"
              autoComplete="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="tp-desig" className="font-label text-label-sm text-on-surface-variant">Designation</label>
            <input
              id="tp-desig"
              name="designation"
              type="text"
              autoComplete="organization-title"
              value={designation}
              onChange={(e) => setDesignation(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1 sm:col-span-2">
            <label htmlFor="tp-phone" className="font-label text-label-sm text-on-surface-variant">Phone</label>
            <input
              id="tp-phone"
              name="phone"
              type="tel"
              autoComplete="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
            />
          </div>
        </div>

        <div className="pt-3 border-t border-outline-variant flex flex-col gap-2.5">
          <h2 className="font-title text-title-md text-on-surface">Notification Preferences</h2>
          {(
            [
              ['docProcessing', 'Material indexing completion & timeout alerts'],
              ['quizCompletions', 'Learner quiz completions'],
              ['assignmentSubmissions', 'New assignment submissions ready to grade'],
              ['aiQualityReports', 'AI Quality evaluation summaries'],
            ] as const
          ).map(([key, label]) => (
            <label key={key} htmlFor={`tp-pref-${key}`} className="flex items-center gap-2.5 font-body text-body-md text-on-surface cursor-pointer">
              <input
                id={`tp-pref-${key}`}
                name={`pref-${key}`}
                type="checkbox"
                checked={prefs[key]}
                onChange={(e) => setPrefs((p) => ({ ...p, [key]: e.target.checked }))}
                className="accent-primary"
              />
              {label}
            </label>
          ))}
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isReadOnly}
            className="px-5 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
          >
            Save profile &amp; preferences
          </button>
        </div>
      </form>
    </div>
  );
}
