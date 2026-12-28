import { Sidebar } from './Sidebar';

export function MobileNavigation({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  if (!open) return null;

  return (
    <div className="lg:hidden fixed inset-0 z-50 flex">
      <div
        className="ml-modal-backdrop fixed inset-0 bg-graphite/40 backdrop-blur-[1px]"
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className="ml-drawer-left relative z-10 w-72 max-w-[85vw] h-full bg-surface-container-lowest border-r border-outline-variant p-gutter-md shadow-2xl">
        <Sidebar collapsed={false} onToggleCollapse={() => {}} mobile onCloseMobile={onClose} />
      </aside>
    </div>
  );
}
