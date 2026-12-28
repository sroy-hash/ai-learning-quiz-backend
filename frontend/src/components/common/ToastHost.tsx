import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';
import { useToast } from '@/context/ToastContext';

export function ToastHost() {
  const { toasts, dismissToast } = useToast();
  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="fixed bottom-5 right-5 z-[60] flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0"
    >
      {toasts.map((t) => {
        const tone =
          t.variant === 'error'
            ? 'border-error bg-error-container text-on-error-container'
            : t.variant === 'warning'
            ? 'border-warning bg-warning-container text-on-warning-container'
            : t.variant === 'success'
            ? 'border-success bg-success-container text-on-success-container'
            : 'border-primary/40 bg-surface-container-lowest text-on-surface';
        const IconComp =
          t.variant === 'error' || t.variant === 'warning'
            ? AlertCircle
            : t.variant === 'success'
            ? CheckCircle2
            : Info;

        return (
          <div
            key={t.id}
            role="status"
            className={`meridian-surface-in pointer-events-auto rounded-md border px-4 py-3 shadow-lg flex items-center gap-2.5 ${tone}`}
          >
            <IconComp className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span className="font-label text-label-md flex-1">{t.text}</span>
            <button
              type="button"
              onClick={() => dismissToast(t.id)}
              aria-label="Dismiss notification"
              className="opacity-70 hover:opacity-100 cursor-pointer"
            >
              <X className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
