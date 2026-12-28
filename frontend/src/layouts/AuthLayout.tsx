import React from 'react';
import { Link } from 'react-router-dom';
import { Icon } from '@/components/common/Icon';
import { LIVE } from '@/config';

interface AuthLayoutProps {
  children: React.ReactNode;
  backLabel?: string;
  backTo?: string;
  watermark?: boolean;
}

export function AuthLayout({
  children,
  backLabel = 'Back to Main page',
  backTo = '/welcome',
  watermark = false,
}: AuthLayoutProps) {
  return (
    <div className="min-h-screen flex flex-col signup-bg-design relative overflow-x-hidden">
      {watermark && (
        <div
          aria-hidden="true"
          className="pointer-events-none select-none fixed inset-0 flex items-center justify-center opacity-[0.03] overflow-hidden"
        >
          <span className="font-display text-[140px] md:text-[220px] font-bold tracking-tighter text-primary whitespace-nowrap">
            Meridian
          </span>
        </div>
      )}

      <header className="relative z-10 w-full max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        <Link to="/welcome" className="flex items-center gap-2.5">
          <span className="w-9 h-9 rounded bg-primary text-on-primary flex items-center justify-center">
            <Icon name="school" className="text-[20px]" />
          </span>
          <span className="font-headline text-headline-sm text-on-surface">Meridian Learn</span>
        </Link>
        {backLabel && (
          <Link
            to={backTo}
            className="inline-flex items-center gap-1.5 font-label text-label-md text-on-surface-variant hover:text-primary"
          >
            <Icon name="arrow_back" className="text-[18px]" />
            <span>{backLabel}</span>
          </Link>
        )}
      </header>

      <main className="relative z-10 flex-1 flex items-center justify-center px-4 py-8">
        <div className="w-full max-w-md">{children}</div>
      </main>

      <footer className="relative z-10 py-4 text-center font-body text-body-sm text-on-surface-variant">
        {LIVE
          ? 'Meridian Learn · AI Learning & Quiz Platform'
          : 'Meridian Learn · Frontend Demo Platform (Simulated Auth & Mock Data)'}
      </footer>
    </div>
  );
}
