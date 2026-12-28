/** The class names the existing pages use, so the live pages look the same. */
export const PAGE = 'meridian-enter max-w-[1400px] mx-auto w-full px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-6';
export const CARD = 'bg-surface-container-lowest border border-outline-variant rounded-md p-5 shadow-sm';
export const EMPTY =
  'bg-surface-container-lowest border border-outline-variant rounded-md p-10 text-center font-body text-body-md text-on-surface-variant';
export const INPUT =
  'w-full rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md text-on-surface focus:border-primary focus:outline-none disabled:opacity-60';
export const LABEL = 'font-label text-label-sm text-on-surface-variant';
const BUTTON =
  'inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded font-label text-label-md cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed';
export const PRIMARY = `${BUTTON} bg-primary text-on-primary hover:bg-on-primary-container`;
export const SECONDARY = `${BUTTON} border border-outline-variant text-on-surface hover:border-primary`;
export const DANGER = `${BUTTON} border border-error/40 text-error hover:bg-error-container`;
export const CHIP = 'px-2 py-0.5 rounded-full font-label text-[11px]';
export const GOOD = `${CHIP} bg-success-container text-on-success-container`;
export const WAIT = `${CHIP} bg-warning-container text-on-warning-container`;
export const BAD = `${CHIP} bg-error-container text-on-error-container`;
export const HEADING = 'font-headline text-headline-md text-on-surface';
export const SUBTLE = 'font-body text-body-sm text-on-surface-variant';
