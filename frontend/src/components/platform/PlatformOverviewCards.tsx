import { Building2, BookOpen, HelpCircle, Users, RefreshCw } from 'lucide-react';
import type { PlatformOverviewStats } from '@/services/platformService';

interface PlatformOverviewCardsProps {
  stats: PlatformOverviewStats | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

export function PlatformOverviewCards({
  stats,
  loading,
  error,
  onRetry,
}: PlatformOverviewCardsProps) {
  if (error) {
    return (
      <div
        role="alert"
        className="rounded-md border border-error/40 bg-error-container/50 p-5 flex flex-wrap items-center justify-between gap-3"
      >
        <p className="font-body text-body-md text-on-error-container">{error}</p>
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded border border-error text-error font-label text-label-sm hover:bg-error-container cursor-pointer"
        >
          <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
          Retry
        </button>
      </div>
    );
  }

  const cards = [
    {
      label: 'Total Organisations',
      value: stats?.totalOrganizations ?? 0,
      icon: Building2,
      tone: 'bg-primary-container text-on-primary-container',
    },
    {
      label: 'Total Accounts',
      value: stats?.totalAccounts ?? 0,
      icon: Users,
      tone: 'bg-secondary-container text-on-secondary-container',
    },
    {
      label: 'Total Courses',
      value: stats?.totalCourses ?? 0,
      icon: BookOpen,
      tone: 'bg-success-container text-on-success-container',
    },
    {
      label: 'Total Quizzes',
      value: stats?.totalQuizzes ?? 0,
      icon: HelpCircle,
      tone: 'bg-warning-container text-on-warning-container',
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {cards.map((card) => {
        const IconComp = card.icon;
        return (
          <article
            key={card.label}
            className="bg-surface-container-lowest border border-outline-variant rounded-md p-5 flex flex-col gap-3 shadow-sm"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-label text-label-md text-on-surface-variant">{card.label}</span>
              <span className={`w-9 h-9 rounded flex items-center justify-center shrink-0 ${card.tone}`}>
                <IconComp className="w-4 h-4" aria-hidden="true" />
              </span>
            </div>
            {loading || !stats ? (
              <div className="h-9 w-20 rounded bg-surface-container animate-pulse" aria-hidden="true" />
            ) : (
              <p className="font-display text-headline-lg text-on-surface tabular-nums">
                {card.value.toLocaleString()}
              </p>
            )}
          </article>
        );
      })}
    </div>
  );
}
