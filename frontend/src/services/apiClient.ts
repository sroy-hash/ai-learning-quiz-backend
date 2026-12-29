import { API_BASE } from '@/config';

/**
 * The one place that talks to the backend: tokens, refresh, errors, streaming.
 * The access token stays in memory. The refresh token is in sessionStorage, so a page reload keeps the
 * session and closing the tab ends it.
 */

const REFRESH_KEY = 'meridian_refresh_token';

export interface ApiUser {
  id: string;
  name: string;
  email: string;
  role: 'super_admin' | 'admin' | 'trainer' | 'learner';
}

interface AuthResponse {
  access_token: string;
  refresh_token: string;
  user: ApiUser;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string
  ) {
    super(message);
  }
}

/** The connection or the server failed, so the same request may work a moment later. */
export function isTemporary(err: unknown): boolean {
  return !(err instanceof ApiError) || err.status === 0 || err.status === 408 || err.status === 429 || err.status >= 500;
}

export function errorText(err: unknown): string {
  return err instanceof Error && err.message ? err.message : 'Something went wrong. Please try again.';
}

let accessToken: string | null = null;
let refreshing: Promise<ApiUser | null> | null = null;
/** Goes up at every sign-in and sign-out, so a slow refresh cannot bring an ended session back. */
let sessionNo = 0;
let onSessionLost: () => void = () => {};

export function setSessionLostHandler(handler: () => void) {
  onSessionLost = handler;
}

function keep(auth: AuthResponse): ApiUser {
  accessToken = auth.access_token;
  sessionStorage.setItem(REFRESH_KEY, auth.refresh_token);
  return auth.user;
}

function forget() {
  sessionNo += 1;
  accessToken = null;
  sessionStorage.removeItem(REFRESH_KEY);
}

async function readError(res: Response): Promise<ApiError> {
  const body = await res.json().catch(() => null);
  const error = body?.error ?? {};
  let message: string = error.message ?? `The server answered with an error (${res.status}).`;
  const detail = Array.isArray(error.details) ? error.details[0] : null;
  if (error.code === 'validation_error' && detail?.message) {
    const field = String(detail.field ?? '').split('.').pop();
    // Without a field these are the problems of a whole quiz, one per question.
    message = field
      ? `${field.replace(/_/g, ' ')}: ${detail.message}`
      : error.details.map((d: { message: string }) => d.message).join(' ');
  }
  return new ApiError(res.status, error.code ?? 'unknown', message);
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers);
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`);
  try {
    return await fetch(`${API_BASE}${path}`, { ...init, headers });
  } catch (err) {
    if (init.signal?.aborted) throw err;
    throw new ApiError(0, 'network', 'The server cannot be reached. Check your connection and try again.');
  }
}

/**
 * Swap the refresh token for a new pair. A refresh token works once and using it twice ends the session,
 * so everyone who needs one at the same time shares a single request.
 */
export function refreshSession(): Promise<ApiUser | null> {
  refreshing ??= (async () => {
    const token = sessionStorage.getItem(REFRESH_KEY);
    if (!token) return null;
    const startedIn = sessionNo;
    const res = await send('/auth/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: token }),
    });
    if (startedIn !== sessionNo) return null;
    if (res.ok) return keep((await res.json()) as AuthResponse);
    if (res.status === 401 || res.status === 403) {
      forget();
      return null;
    }
    throw await readError(res); // the server is busy or down: the session may still be good
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const usedToken = accessToken;
  let res = await send(path, init);
  if (res.status === 401 && usedToken) {
    // Another request may have refreshed already; then just try again with the new token.
    const user = accessToken !== usedToken ? true : await refreshSession();
    if (user && accessToken) res = await send(path, init);
    else onSessionLost();
  }
  if (!res.ok) throw await readError(res);
  return res;
}

async function json<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const res = await request(path, {
    method,
    signal,
    ...(body === undefined
      ? {}
      : { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  });
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export interface Page<T> {
  items: T[];
  total: number;
}

export const api = {
  get: <T>(path: string, signal?: AbortSignal) => json<T>('GET', path, undefined, signal),
  post: <T>(path: string, body?: unknown) => json<T>('POST', path, body),
  put: <T>(path: string, body: unknown) => json<T>('PUT', path, body),
  patch: <T>(path: string, body: unknown) => json<T>('PATCH', path, body),
  delete: (path: string) => json<void>('DELETE', path),

  async upload<T>(path: string, file: File, fields: Record<string, string> = {}): Promise<T> {
    const form = new FormData();
    form.append('file', file);
    for (const [key, value] of Object.entries(fields)) form.append(key, value);
    return (await request(path, { method: 'POST', body: form })).json() as Promise<T>;
  },

  /** Every page of a list. */
  async all<T>(path: string): Promise<T[]> {
    const items: T[] = [];
    for (let page = 1; ; page += 1) {
      const next = await json<Page<T>>('GET', `${path}${path.includes('?') ? '&' : '?'}page=${page}&page_size=100`);
      items.push(...next.items);
      if (items.length >= next.total || next.items.length === 0) return items;
    }
  },

  /** Save a file the server sends to the user's computer. */
  async download(path: string, filename: string): Promise<void> {
    const url = URL.createObjectURL(await (await request(path)).blob());
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 10_000);
  },
};

// ---------- Session ----------

async function signIn(path: string, body: unknown): Promise<ApiUser> {
  const user = await json<AuthResponse>('POST', path, body);
  sessionNo += 1;
  return keep(user);
}

export const auth = {
  login(email: string, password: string) {
    forget();
    return signIn('/auth/login', { email, password });
  },
  acceptInvite(token: string, name: string, password: string) {
    forget();
    return signIn('/auth/accept-invite', { token, name, password });
  },
  changePassword: (current_password: string, new_password: string) =>
    signIn('/auth/change-password', { current_password, new_password }),
  forgotPassword: (email: string) => api.post<void>('/auth/forgot-password', { email }),
  resetPassword: (token: string, password: string) => api.post<void>('/auth/reset-password', { token, password }),
  /** The browser forgets the session at once; the server is told so the refresh token stops working too. */
  logout() {
    const token = sessionStorage.getItem(REFRESH_KEY);
    if (token) {
      void send('/auth/logout', {
        method: 'POST',
        keepalive: true,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: token }),
      }).catch(() => undefined);
    }
    forget();
  },
};

// ---------- AI jobs ----------

export interface Job {
  id: string;
  status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled';
  attempts: number;
  max_attempts: number;
  result: Record<string, unknown> | null;
  error: string | null;
}

export function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(resolve, ms);
    signal?.addEventListener('abort', () => {
      window.clearTimeout(timer);
      reject(signal.reason);
    });
  });
}

const JOB_FAILED = 'The AI could not finish this after several tries. Nothing was saved. Try again, or change your choices, for example other topics or fewer questions.';

/** The server explains refusals the trainer can act on. Anything else is only an internal error name, which helps nobody. */
function jobFailure(job: Job): string {
  return job.error && !job.error.startsWith('Job failed') ? `The AI could not finish this. ${job.error}` : JOB_FAILED;
}

/** Ask every 2 seconds until the job ends. A dropped connection or a busy server only delays the next question. */
export async function waitForJob(id: string, onUpdate: (job: Job) => void, signal: AbortSignal): Promise<Job> {
  for (let failures = 0; ; ) {
    let pause = 2000;
    try {
      const job = await api.get<Job>(`/jobs/${id}`, signal);
      failures = 0;
      onUpdate(job);
      if (job.status === 'succeeded') return job;
      if (job.status === 'failed' || job.status === 'cancelled') throw new ApiError(200, 'job_failed', jobFailure(job));
    } catch (err) {
      const temporary = err instanceof ApiError && isTemporary(err);
      failures += 1;
      if (!temporary || failures > 10) throw err;
      pause = Math.min(2000 * failures, 15_000);
    }
    await sleep(pause, signal);
  }
}

// ---------- Tutor stream ----------

export interface TutorCitation {
  chunk_id: string;
  document: string;
  page: number | null;
  snippet: string;
}

/** An answer from the material, "it is not in the material", or a question the tutor may not answer. */
export type ReplyKind = 'answer' | 'not_found' | 'refused';

/** Send one question; `onText` gets the answer so far. */
export async function askTutor(
  conversationId: string,
  content: string,
  onText: (text: string) => void,
  signal: AbortSignal
): Promise<{ text: string; citations: TutorCitation[]; grounded: boolean; kind: ReplyKind }> {
  const res = await request(`/tutor/conversations/${conversationId}/messages`, {
    method: 'POST',
    signal,
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify({ content }),
  });
  const reader = res.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  let text = '';
  let citations: TutorCitation[] = [];
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += value;
    const events = buffer.split('\n\n');
    buffer = events.pop() ?? '';
    for (const raw of events) {
      const name = /^event: (.*)$/m.exec(raw)?.[1];
      const data = /^data: (.*)$/m.exec(raw)?.[1];
      if (!name || !data) continue; // a keep-alive comment
      const body = JSON.parse(data);
      if (name === 'token') onText((text += body.text));
      else if (name === 'citations') citations = body.citations;
      else if (name === 'error') throw new ApiError(502, body.code, body.message);
      else if (name === 'done') return { text, citations, grounded: body.grounded, kind: body.kind };
    }
  }
  throw new ApiError(0, 'network', 'The connection closed before the answer was complete. Please ask again.');
}
