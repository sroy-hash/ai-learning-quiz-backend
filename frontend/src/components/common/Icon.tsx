export function Icon({
  name,
  className = '',
  ariaHidden = true,
}: {
  name: string;
  className?: string;
  ariaHidden?: boolean;
}) {
  return (
    <span
      className={`material-symbols-outlined ${className}`.trim()}
      aria-hidden={ariaHidden}
    >
      {name}
    </span>
  );
}
