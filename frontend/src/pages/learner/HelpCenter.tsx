import { Link } from 'react-router-dom';
import { HelpCircle, Sparkles } from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';

const FAQS = [
  {
    q: 'How do quiz attempts and trainer results stay in sync?',
    a: 'All demo data is stored locally in your browser via localStorage under meridian_app_data_v1. Logging out only clears your active session, so switching from Trainer to Learner lets you test the full end-to-end quiz and assignment workflows.',
  },
  {
    q: 'Do I need a Gemini API key to use the AI Tutor or Quiz Studio?',
    a: 'No. This unified frontend runs completely offline with deterministic mock AI services so every screen, streaming tutor reply, and quiz generator works out of the box.',
  },
  {
    q: 'How do I test all four access experiences?',
    a: 'Log out from the profile menu and click Admin (Sana Tiwari), Trainer (Rohan Mehta), Learner (Asha Kulkarni), or Super Admin on the Login screen.',
  },
];

export function HelpCenter() {
  const { orgCourses } = useAppData();
  const tutorPath = orgCourses[0] ? `/courses/${orgCourses[0].id}/tutor` : '/courses';
  return (
    <div className="ml-enter max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 flex flex-col gap-6">
      <header className="flex items-center gap-3">
        <span className="w-11 h-11 rounded bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
          <HelpCircle className="w-6 h-6" />
        </span>
        <div>
          <h1 className="font-headline text-headline-md md:text-headline-lg text-on-surface">Help Center</h1>
          <p className="font-body text-body-md text-on-surface-variant">Quick answers for navigating Meridian Learn.</p>
        </div>
      </header>

      <div className="flex flex-col gap-3">
        {FAQS.map((f) => (
          <article key={f.q} className="bg-surface-container-lowest border border-outline-variant rounded-md p-5">
            <h2 className="font-title text-title-md text-on-surface">{f.q}</h2>
            <p className="font-body text-body-sm text-on-surface-variant mt-1.5 leading-relaxed">{f.a}</p>
          </article>
        ))}
      </div>

      <div className="rounded-md border border-secondary/40 bg-secondary-container/40 p-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <Sparkles className="w-5 h-5 text-secondary" />
          <p className="font-body text-body-md text-on-surface">Need help with course content? Ask your AI Tutor directly.</p>
        </div>
        <Link
          to={tutorPath}
          className="px-4 py-2 rounded bg-secondary text-on-secondary font-label text-label-sm"
        >
          Open AI Tutor
        </Link>
      </div>
    </div>
  );
}
