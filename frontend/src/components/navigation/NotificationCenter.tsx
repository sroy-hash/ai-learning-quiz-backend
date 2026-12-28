import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, CheckCheck } from 'lucide-react';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';

export function NotificationCenter() {
  const { orgNotifications, markNotificationRead, markAllNotificationsRead, isReadOnly } = useAppData();
  const { effectiveRole } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [filter, setFilter] = useState<'all' | 'unread'>('all');
  const ref = useRef<HTMLDivElement>(null);

  const role = effectiveRole ?? 'learner';
  const roleNotifs = orgNotifications.filter(
    (n) => !n.role || n.role === 'all' || n.role === role
  );
  const unreadCount = roleNotifs.filter((n) => !n.read).length;
  const visible = filter === 'unread' ? roleNotifs.filter((n) => !n.read) : roleNotifs;

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('click', onDocClick);
    return () => document.removeEventListener('click', onDocClick);
  }, []);

  if (isReadOnly) return null;

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-label={`Notifications (${unreadCount} unread)`}
        aria-expanded={open}
        className="relative inline-flex items-center justify-center w-9 h-9 rounded-full border border-outline-variant bg-surface-container-lowest text-on-surface-variant hover:text-primary hover:border-outline cursor-pointer"
      >
        <Bell className="w-4 h-4" aria-hidden="true" />
        {unreadCount > 0 && (
          <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-error text-on-error font-label text-[10px] flex items-center justify-center tabular-nums">
            {unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="meridian-surface-in absolute right-0 mt-2 w-80 sm:w-96 rounded-md border border-outline-variant bg-surface-container-lowest shadow-xl z-40 overflow-hidden">
          <div className="px-4 py-3 border-b border-outline-variant flex items-center justify-between gap-2">
            <div>
              <h3 className="font-title text-title-md text-on-surface">Notifications</h3>
              <p className="font-body text-body-sm text-on-surface-variant">
                {unreadCount} unread
              </p>
            </div>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={markAllNotificationsRead}
                className="inline-flex items-center gap-1 font-label text-label-sm text-primary hover:underline cursor-pointer"
              >
                <CheckCheck className="w-3.5 h-3.5" aria-hidden="true" />
                Mark all read
              </button>
            )}
          </div>

          <div className="px-4 py-2 border-b border-outline-variant flex items-center gap-2 bg-surface-container-low/50">
            {(['all', 'unread'] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setFilter(tab)}
                className={`px-2.5 py-1 rounded font-label text-label-sm cursor-pointer ${
                  filter === tab
                    ? 'bg-primary text-on-primary'
                    : 'text-on-surface-variant hover:bg-surface-container'
                }`}
              >
                {tab === 'all' ? 'All' : 'Unread'}
              </button>
            ))}
          </div>

          <div className="max-h-80 overflow-y-auto divide-y divide-outline-variant">
            {visible.length === 0 ? (
              <div className="px-4 py-8 text-center font-body text-body-sm text-on-surface-variant">
                You are all caught up.
              </div>
            ) : (
              visible.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => {
                    markNotificationRead(n.id);
                    setOpen(false);
                    navigate(n.targetPath);
                  }}
                  className={`w-full text-left px-4 py-3 hover:bg-surface-container-low/60 flex items-start gap-3 cursor-pointer ${
                    !n.read ? 'bg-primary-container/25' : ''
                  }`}
                >
                  <span
                    className={`mt-1 w-2 h-2 rounded-full shrink-0 ${
                      !n.read
                        ? n.tone === 'error'
                          ? 'bg-error'
                          : n.tone === 'warning'
                          ? 'bg-warning'
                          : n.tone === 'success'
                          ? 'bg-success'
                          : 'bg-primary'
                        : 'bg-transparent border border-outline-variant'
                    }`}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="font-label text-label-md text-on-surface">{n.title}</p>
                    <p className="font-body text-body-sm text-on-surface-variant mt-0.5 line-clamp-2">
                      {n.description}
                    </p>
                    <div className="flex items-center justify-between gap-2 mt-1.5">
                      <span className="font-label text-label-sm text-primary">{n.actionLabel}</span>
                      <span className="font-body text-[11px] text-on-surface-variant">{n.time}</span>
                    </div>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
