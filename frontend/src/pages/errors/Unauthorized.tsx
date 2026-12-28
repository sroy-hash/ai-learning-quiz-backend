import { Link } from 'react-router-dom';
import { Icon } from '@/components/common/Icon';
import { useAuth } from '@/context/AuthContext';

export function Unauthorized() {
  const { currentUser } = useAuth();
  return (
    <div className="min-h-[70vh] flex flex-col items-center justify-center px-6 py-16 text-center gap-4">
      <span className="w-14 h-14 rounded-full bg-warning-container text-on-warning-container flex items-center justify-center">
        <Icon name="lock" className="text-[28px]" />
      </span>
      <h1 className="font-headline text-headline-lg text-on-surface">Access restricted</h1>
      <p className="font-body text-body-md text-on-surface-variant max-w-md">
        Your current role ({currentUser?.role ?? 'guest'}) does not have permission to view this page.
      </p>
      <Link
        to="/"
        className="mt-2 px-5 py-2.5 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container"
      >
        Go to My Dashboard
      </Link>
    </div>
  );
}
