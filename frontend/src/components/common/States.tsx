import React from 'react';
import { AlertCircle, Loader2, RefreshCw } from 'lucide-react';

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div
      role="status"
      className="py-16 px-4 flex items-center justify-center gap-2.5 font-body text-body-md text-on-surface-variant"
    >
      <Loader2 className="w-5 h-5 animate-spin text-primary" aria-hidden="true" />
      {label}
    </div>
  );
}

export function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="max-w-xl mx-auto py-16 px-4 text-center flex flex-col items-center gap-3">
      <AlertCircle className="w-8 h-8 text-error" aria-hidden="true" />
      <h2 className="font-headline text-headline-sm text-on-surface">This could not be loaded</h2>
      <p className="font-body text-body-md text-on-surface-variant">{message}</p>
      <button
        type="button"
        onClick={onRetry}
        className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
      >
        <RefreshCw className="w-4 h-4" aria-hidden="true" />
        Try again
      </button>
    </div>
  );
}

export function FullPageLoading() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-surface">
      <Loading />
    </div>
  );
}

/** A problem with something the user just did, shown next to it. */
export function Alert({ children }: { children: React.ReactNode }) {
  return (
    <div role="alert" className="rounded bg-error-container text-on-error-container p-3.5 flex items-start gap-2">
      <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" />
      <div className="font-body text-body-sm">{children}</div>
    </div>
  );
}
