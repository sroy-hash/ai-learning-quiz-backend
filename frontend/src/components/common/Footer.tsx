import { Link } from 'react-router-dom';
import { Icon } from './Icon';

export function Footer() {
  return (
    <footer className="w-full border-t border-outline-variant bg-surface-container-lowest px-gutter-md lg:px-gutter-xl py-4 mt-auto">
      <div className="w-full flex flex-wrap items-center justify-between gap-3 text-body-sm text-on-surface-variant">
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center justify-center w-6 h-6 rounded bg-primary text-on-primary">
            <Icon name="school" className="text-[14px]" />
          </span>
          <span className="font-label text-label-md text-on-surface">Meridian Learn</span>
        </div>
        <div className="flex items-center gap-4 font-label text-label-sm">
          <Link to="/courses" className="hover:text-primary">Courses</Link>
          <Link to="/help" className="hover:text-primary">Help</Link>
          <Link to="/welcome" className="hover:text-primary">About</Link>
        </div>
      </div>
    </footer>
  );
}
