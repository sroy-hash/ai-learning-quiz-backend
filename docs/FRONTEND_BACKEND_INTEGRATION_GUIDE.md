# Frontend–Backend Integration Guide

## 1. Base URLs & Interactive Docs
Configured in `app/core/config.py` / `.env` (`HOST=0.0.0.0`, `PORT=8000`):

- **Local Base URL:** `http://localhost:8000`
- **API Prefix:** `/api/v1`
- **Health Check:** `GET http://localhost:8000/health` → `{"status": "healthy", "database": "connected"}`
- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`
- **Live OpenAPI JSON:** `http://localhost:8000/openapi.json` (static snapshot: [openapi.json](openapi.json))

### Importing into Postman
No pre-built Postman collection exists in the repo. To create one with 100% accurate routes and schemas:
1. Open Postman → **Import** → select `docs/openapi.json` (or paste `http://localhost:8000/openapi.json`).
2. Postman generates all **75** requests grouped by module tags.
3. Add a collection variable `baseUrl = http://localhost:8000` and `token = <access_token>`.

---

## 2. CORS Configuration
- `CORS_ORIGINS=http://localhost:5173,http://localhost:3000` (Vite + Next.js/CRA dev servers).
- `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]` (no wildcard `*` origin).
- Preflight requests from `http://localhost:5173` and `http://localhost:3000` return `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials: true`.

---

## 3. Conventions
- **IDs:** UUID v4 strings.
- **Timestamps:** ISO 8601 UTC strings (e.g., `2026-12-22T07:50:00Z`).
- **Pagination:** `?page=1&page_size=20` (`page_size` max `100`):
  ```json
  { "items": [], "total": 0, "page": 1, "page_size": 20 }
  ```
- **Standard Error Shape (all endpoints, including `/api/v1/documents/*`):**
  ```json
  {
    "error": {
      "code": "not_found",
      "message": "Resource not found.",
      "details": []
    }
  }
  ```
- **Common Error Codes:** `400 bad_request`, `401 unauthorized`, `403 forbidden`, `404 not_found`, `409 conflict`, `413 file_too_large`, `415 unsupported_file_type`, `422 validation_error`, `502 llm_unavailable`.

---

## 4. Copy-Paste Fetch Helper

```ts
const API_BASE = "http://localhost:8000/api/v1";

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string
): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 204) return undefined as T;

  const data = await res.json();
  if (!res.ok) {
    throw new Error(data?.error?.message || `HTTP ${res.status}`);
  }
  return data as T;
}
```

---

## 5. Key Integration Examples

### Login
```ts
const auth = await apiFetch("/auth/login", {
  method: "POST",
  body: JSON.stringify({ email: "user@example.com", password: "your-password" }),
});
// { access_token: "...", token_type: "bearer", user: { id, full_name, email, role } }
```

### Upload Document (Course-Scoped, Preferred)
```ts
const form = new FormData();
form.append("file", selectedFile); // PDF, DOCX, TXT, MD (max 25 MB)
if (topicId) form.append("topic_id", topicId);

const { document, job_id } = await apiFetch(
  `/courses/${courseId}/documents`,
  { method: "POST", body: form },
  token
);
// Poll GET /jobs/{job_id} until status === "succeeded" | "failed"
```

### Quiz Attempt Workflow (Learner)
```ts
// 1. Start attempt (questions shuffled, answers hidden)
const attempt = await apiFetch(`/quizzes/${quizId}/attempts`, { method: "POST" }, token);

// 2. Save answers
await apiFetch(`/attempts/${attempt.id}/answers`, {
  method: "PUT",
  body: JSON.stringify({
    answers: [{ question_id: qId, answer: 1 }], // int index for mcq, string for fill_blank
  }),
}, token);

// 3. Submit for server-side auto-marking
const result = await apiFetch(`/attempts/${attempt.id}/submit`, { method: "POST" }, token);
```

### Tutor Streaming (SSE)
`POST /api/v1/tutor/conversations/{conversation_id}/messages` returns `text/event-stream` with three event types:
- `event: token` → `{"token": " word"}`
- `event: citations` → `{"citations": [{"rank": 1, "chunk_id": "...", "snippet": "..."}]}`
- `event: done` → `{"message_id": "...", "grounded": true, "input_tokens": 120, "output_tokens": 35}`

```ts
const res = await fetch(`${API_BASE}/tutor/conversations/${convId}/messages`, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({ content: "What is RAG?" }),
});
const reader = res.body!.getReader();
const decoder = new TextDecoder();
while (true) {
  const { value, done } = await reader.read();
  if (done) break;
  console.log(decoder.decode(value, { stream: true }));
}
```
