/**
 * `live` (default): every screen uses the real API; an API failure is shown, never replaced by sample data.
 * `demo`: sample data in the browser, only when VITE_DATA_MODE=demo is set explicitly.
 */
export const LIVE = import.meta.env.VITE_DATA_MODE !== 'demo';

export const API_BASE: string = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
).replace(/\/+$/, '');

export const MIN_PASSWORD = LIVE ? 10 : 8;
