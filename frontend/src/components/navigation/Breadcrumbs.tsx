import { Link } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';

export interface BreadcrumbItem {
  label: string;
  to?: string;
}

export function Breadcrumbs({ items }: { items: BreadcrumbItem[] }) {
  return (
    <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 min-w-0 overflow-hidden">
      {items.map((item, idx) => {
        const isLast = idx === items.length - 1;
        return (
          <div key={`${item.label}-${idx}`} className="flex items-center gap-1.5 min-w-0">
            {idx > 0 && <ChevronRight className="w-3.5 h-3.5 text-outline shrink-0" aria-hidden="true" />}
            {item.to && !isLast ? (
              <Link
                to={item.to}
                className="font-label text-label-md text-on-surface-variant hover:text-primary truncate whitespace-nowrap"
              >
                {item.label}
              </Link>
            ) : (
              <span
                className={`font-label text-label-md truncate whitespace-nowrap ${
                  isLast ? 'text-on-surface' : 'text-on-surface-variant'
                }`}
              >
                {item.label}
              </span>
            )}
          </div>
        );
      })}
    </nav>
  );
}
