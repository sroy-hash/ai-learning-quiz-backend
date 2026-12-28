import { Link } from 'react-router-dom';
import { Icon } from '@/components/common/Icon';

export function NotFound() {
  return (
    <div className="min-h-[70vh] flex flex-col items-center justify-center px-6 py-16 text-center gap-4">
      <span className="w-14 h-14 rounded-full bg-surface-container-low text-on-surface-variant flex items-center justify-center">
        <Icon name="search_off" className="text-[28px]" />
      </span>
      <h1 className="font-headline text-headline-lg text-on-surface">Page not found</h1>
      <p className="font-body text-body-md text-on-surface-variant max-w-md">
        The route you tried to open does not exist or may have moved.
      </p>
      <Link
        to="/"
        className="mt-2 px-5 py-2.5 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
      >
        Return to Dashboard
      </Link>
    </div>
  );
}
