# Meridian Learn — AI Learning & Quiz Platform (Unified Frontend)

Unified React + TypeScript frontend integrating the Super Admin Platform Console together with the Admin, Trainer, and Learner modules into one cohesive single-page application.

> **Important:** This is a **frontend-only demonstration app** using simulated authentication, client-side permission checks, mock AI services, and browser-local storage (`localStorage`). Client-side guards are for UX demonstration only and do **not** provide production security. No backend server, database, or API key is required.

---

## Technology Stack

- **React 19** + **TypeScript 7**
- **Vite 8** (single SPA entry point: `index.html`)
- **React Router DOM v7** (centralized role & permission routing)
- **Tailwind CSS v4** (`@tailwindcss/vite`) with preserved Google Stitch `@theme` design tokens
- **Icons:** `lucide-react` + Google `Material Symbols Outlined`
- **Fonts:** `Instrument Sans`, `Red Hat Text`, `Source Code Pro`

---

## Getting Started

```bash
npm install      # Install dependencies (Node.js 20+ recommended)
npm run dev      # Start local dev server (http://localhost:5173)
npm run typecheck # Run tsc --noEmit
npm run build    # Build production SPA bundle to dist/
npm run preview  # Preview production build locally
```

---

## Demo Login Accounts

All demo accounts share password: `password123`

| Experience | Name | Email | Permission / Role | Default Landing |
| :--- | :--- | :--- | :--- | :--- |
| **Super Admin** | Platform Super Admin | `superadmin@meridian.io` | `is_superadmin: true` (no org membership) | `/platform` |
| **Admin** | Sana Tiwari | `sana@meridian.io` | `admin` (Nisum Consulting Pvt Ltd) | `/` |
| **Trainer** | Rohan Mehta | `rohan@nisum.com` | `trainer` (Nisum), `admin` (Meridian AI Academy) | `/` |
| **Learner** | Asha Kulkarni | `asha@nisum.com` | `learner` (Nisum), `trainer` (Meridian AI Academy) | `/` |
| **Inactive Demo** | Kabir Sen | `kabir@nisum.com` | `learner` (Inactive — blocked from login) | — |

Quick demo sign-in buttons are provided on `/login`. Unknown emails, wrong passwords, and deactivated accounts are rejected cleanly.

---

## Super Admin Platform Console (`/platform`)

### Account-Level Permission Model
- Organisation membership roles remain strictly: `admin`, `trainer`, `learner`.
- `is_superadmin: boolean` is a **platform-level account permission** (never an organisation role) resolved from the authoritative mock account record — never from email comparisons, signup, invitations, profile edits, or tampered session flags.
- Super Admin accounts require **no organisation membership** to access `/platform`.

### Capabilities
- **Platform Overview (`#overview`):** Exactly 4 dynamic KPI cards — *Total Organisations*, *Total Accounts* (distinct across multi-org memberships), *Total Courses*, and *Total Quizzes*.
- **Organisations (`#organizations`):** Search, pagination, **New Organisation** modal (required/whitespace/duplicate validation; starts empty with zero inherited data), 4-column table (*Organisation Name*, *Members Count*, *Courses Count*, *Actions* → **Open**).
- **Platform Accounts (`#accounts`):** Search by name/email, multi-organisation membership & role display, separate **Super Admin** badge, **Deactivate / Reactivate Account** with confirmation dialogs (Super Admin and self cannot be deactivated; data and memberships are preserved), and **View As**.
- **Organisation Context Switching:** Enter any organisation via the header **Organisation Switcher** or table **Open** action to act as its Admin using the existing Admin Dashboard, with a persistent info banner and **Leave** button.
- **View As (Read-Only Support Mode):** Inspect eligible active non-Super-Admin accounts (with a membership picker modal for multi-org accounts) using existing dashboards under a persistent amber warning banner and **Leave View As** button. Mutations are enforced as read-only at **both** UI level and centralized service/context level.
- **AI Usage & Cost (`/platform/usage`):** Exclusively accessible to Super Admin in platform-level context (`is_superadmin === true`, `selectedOrgId === null`, `!isReadOnly`). Displays 4 dynamic KPI cards (*Total AI Requests*, *Total Input Tokens*, *Total Output Tokens*, *Estimated AI Cost*), date range & independent organisation filters, responsive accessible inline SVG trend charts, sortable/searchable organisation-wise usage table, feature-wise breakdown, and model-wise breakdown using illustrative USD mock rates (`meridian-flash-demo`: `$0.30`/`$1.20`, `meridian-pro-demo`: `$1.25`/`$5.00`, `meridian-eval-demo`: `$0.60`/`$2.40` per 1M tokens). All estimates are simulated for demonstration purposes only.

### Demo Organisations Seeded
1. **Nisum Consulting Pvt Ltd (`nisum`)** — primary existing dataset (6 courses, quizzes, attempts, assignments, submissions, members).
2. **Meridian AI Academy (`meridian`)** — separate courses (`MAA-201`, `MAA-202`), quiz, attempt, and multi-org memberships.
3. **Nova Learning Labs (`nova`)** — intentionally empty organisation (0 courses, 0 members, 0 AI usage) for verifying empty states and data isolation.

> **Admin-Level Note:** The former Admin-level `/settings/usage` route (`src/pages/admin/UsageCost.tsx`) remains **permanently removed**. The Admin Dashboard retains **Average Quiz Score** (normalized across attempts in the active organisation, linking to `/analytics`). Normal Admin, Trainer, and Learner users never see token counts, AI costs, or platform analytics.

---

## Project Structure

```text
src/
├── main.tsx
├── App.tsx
├── index.css
├── styles/animations.css
├── components/
│   ├── common/          # Footer, Icon, RichText, ToastHost
│   ├── navigation/      # Breadcrumbs, CourseTabs, Header, MobileNavigation,
│   │                    # NotificationCenter, ProfileDropdown, Sidebar
│   └── platform/        # AccountStatusDialog, CreateOrganizationModal,
│                        # MembershipSelectionModal, OrganizationContextBanner,
│                        # OrganizationsTable, OrganizationSwitcher,
│                        # PlatformAccountsTable, PlatformOverviewCards, ViewAsBanner
├── constants/navigation.ts
├── context/             # AppDataContext, AuthContext, ToastContext
├── data/mock/           # assignments, courses, extras, index, materials,
│                        # memberships, organizations, quizzes, users
├── layouts/             # AppLayout, AuthLayout, CourseLayout
├── pages/
│   ├── auth/            # AcceptInvitation, Landing, Login, Signup
│   ├── platform/        # PlatformConsole (/platform), AIUsageCost (/platform/usage)
│   ├── admin/           # AdminDashboard, AdminQuizzesHub, Analytics, OrgSettings, TeamInvitations
│   ├── trainer/         # AIQualityReport, GenerateQuiz, GradeSubmissions, Learners,
│   │                    # MaterialUpload, QuizList, QuizResults, QuizReviewEdit,
│   │                    # Topics, TrainerAssignments, TrainerDashboard, TrainerProfile
│   ├── learner/         # HelpCenter, LearnerAssignments, LearnerDashboard, LearnerQuizzes,
│   │                    # LearnerSettings, Progress, QuizResult, TakeQuiz, TutorChat
│   ├── shared/          # CourseDetail, CourseList, RoleViews
│   └── errors/          # NotFound, Unauthorized
├── routes/              # AppRoutes, ProtectedRoute, RoleBasedRoute, SuperAdminRoute
├── services/            # authService, mockAiService, platformService, storageService
└── types/index.ts
```

---

## Local Storage & Data Migration

- **Business data:** `localStorage['meridian_app_data_v1']` (`schemaVersion: 3`)
- **Auth session:** `localStorage['meridian_auth_session_v1']`

On load, `migrateAppData()` in `src/services/storageService.ts` performs an **idempotent v1/v2 → v3 migration**:
- Preserves all existing user-created courses, quizzes, attempts, assignments, submissions, grades, progress, custom profiles, and deactivated states.
- Adds `u-superadmin`, `u-inactive`, `meridian` & `nova` demo organisations, and normalized `memberships[]` without duplicating records across refreshes or recreating intentionally removed memberships.
- Initializes deterministic 60-day historical `aiUsageRecords` relative to the browser clock once (with zero records for Nova Learning Labs and zero future timestamps); never regenerates or duplicates on refresh.
- Strips deprecated AI token/cost counters and retired `/settings/usage` notifications.
- Revalidates stored session, `selectedOrgId`, and `viewAs` on refresh; clears stale or invalid contexts safely.

Logout clears **only** the auth session key (including `selectedOrgId` and `viewAs`) while keeping shared demo data intact.

---

## Future Backend Integration (Reference Only)

This frontend makes **zero live HTTP requests** to backend services. Future backend endpoints to replace `src/services/platformService.ts` mocks:

- `GET /platform/overview`
- `GET /platform/organizations?q=`
- `POST /platform/organizations`
- `GET /platform/users?q=`
- `PATCH /platform/users/{id}`
- Context headers: `X-Organization-Id`, `X-View-As`

The backend must independently enforce authentication, `is_superadmin`, account active status, organisation isolation, membership validity, View As eligibility, and read-only mutation blocking.

---

## Routing Summary

- **Public:** `/welcome`, `/login`, `/signup`, `/invite/:token`
- **Super Admin (`SuperAdminRoute requirePlatformContext`):** `/platform` (`#overview`, `#organizations`, `#accounts`), `/platform/usage` (AI Usage & Cost — platform context only)
- **Shared Authenticated:** `/` (role-based dashboard; Super Admin without org redirects to `/platform`), `/courses`, `/courses/:id`, `/courses/:id/assignments`, `/quizzes`, `/settings`, `/help`
- **Admin:** `/settings/team` (`?tab=invitations`), `/analytics`
- **Trainer:** `/courses/:id/material`, `/courses/:id/topics`, `/courses/:id/learners`, `/courses/:id/quizzes/new`, `/quizzes/:id/edit`, `/courses/:id/quizzes`, `/quizzes/:id/results`, `/assignments/:id/submissions`, `/courses/:id/evaluation`, `/profile`
- **Learner:** `/quizzes/:id/take`, `/attempts/:id`, `/courses/:id/tutor`, `/progress`
- **Error Handling:** `/unauthorized`, `*`
