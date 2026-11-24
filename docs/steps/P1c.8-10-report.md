# Step report: P1c.8b, P1c.8c, P1c.9a, P1c.10a, P1c.10b (frontend)

- **Step:** P1c.8b, P1c.8c, P1c.9a, P1c.10a, P1c.10b
- **Owner:** agy frontend
- **Branch / commits:** uncommitted working tree changes on current branch (no commits made, per brief)
- **Date:** 2026-11-23

## 1. What the step does

Implements five frontend increments across Settings, Setup/Downloads, Jobs, and Authentication against the merged backend contracts and FigCraft designs:

1. **P1c.8b (`/settings`):** Adds the Settings sidebar link and `/settings` route with the Hugging Face token card (`GET`/`PUT`/`DELETE /api/auth/hf-token`) covering loading, error, empty, saved (with Replace and Remove), and Hub rejection/unavailable states using a password field that clears after save and never displays the saved token.
2. **P1c.8c (Gated model without token):** Removes the old disabled token-entry placeholder in `WeightDownloadBanner`; when starting a download on a gated model, checks `GET /api/auth/hf-token` (`isSet`) and, when unset, renders an alert notice at the top of the model detail page explaining why the download cannot start and linking to `/settings`.
3. **P1c.9a (Download speed & ETA):** Parses optional/nullable `bytesPerSecond` and `etaSeconds` from `JobStatusEvent` SSE updates and displays human-formatted speed and remaining time in `WeightDownloadBanner` and `JobProgressCard`, rendering nothing (never `"0"` or `"NaN"`) when values are `null` or non-positive.
4. **P1c.10a (Forgot & reset password):** Adds the `Forgot password?` link on `/login` and the `/forgot-password` flow (email step calling `POST /api/auth/forgot-password` with a neutral message regardless of email, followed by the reused 6-digit `OtpCodeInput` + new password with live `PasswordPolicyHints` calling `POST /api/auth/reset-password`, handling `attemptsRemaining` on 422 `invalid_code` and `Retry-After` on 429, then navigating to `/login` with a success notice and no automatic sign-in).
5. **P1c.10b (Keep me signed in):** Adds the `"Keep me signed in on this machine"` checkbox on the sign-in form and sends `rememberMe` (default `false`) in `POST /api/auth/login`.

## 2. Test plan (written before the code)

| # | Kind | Test name | What it proves |
|---|---|---|---|
| 1 | UI | `SettingsPage.test.tsx` (5 tests) | Empty/saved/replace/remove/error states in IT and EN, password input, Zod non-empty/non-whitespace validation, token never shown after save, `422 invalid_hf_token` Hub banner, `503 hf_token_unavailable` & `hub_unavailable`, `403` error, `401` redirect to `/login` |
| 2 | UI | `ModelDetailPage.test.tsx` (P1c.8c, P1c.9a) | Gated model checks `GET /api/auth/hf-token` (`isSet`): blocks `POST /api/lab/models/downloads` and links to `/settings` when `false`, downloads when `true`; streaming `status` events display formatted speed (`MB/s`) and ETA (`left`) and omit them when `null` |
| 3 | hook / UI | `useJobStream.test.ts`, `JobProgressTracker.test.tsx` (P1c.9a) | `useJobStream` exposes `bytesPerSecond`/`etaSeconds` (`null` when unknown); `JobProgressCard` renders speed/ETA when positive and omits them when `null` or `0` |
| 4 | contract / API | `auth/api.test.ts` (2 new tests) | `getHfTokenStatus`, `putHfToken`, `deleteHfToken`, `forgotPassword`, `resetPassword`, and `login` with `rememberMe: true` send contract requests with credentials and `X-CSRF-Token` |
| 5 | UI | `ForgotPasswordPage.test.tsx` (3 tests) | `POST /api/auth/forgot-password` 204 neutral confirmation, reused 6-digit boxes + live password policy hints, `422 invalid_code` `attemptsRemaining`, `422` field validation, `429` `Retry-After` lockout, `204` reset redirects to `/login` with success banner without signing in |
| 6 | UI | `AuthPage.test.tsx` (updated + 1 new test) | Login sends `rememberMe: false` by default and `rememberMe: true` when checkbox is checked; renders `Forgot password?` link to `/forgot-password` |
| 7 | UI | `App.test.tsx` (updated + 1 new test) | Redirects unauthenticated `/settings` to `/login`; authenticated sidebar navigates to `/settings` |

**Red evidence (captured before any implementation edits):**

Command: `cd frontend; corepack pnpm test` (exited with code 1):

```text
 ❯ src/features/settings/components/SettingsPage.test.tsx (0 test)
 ❯ src/features/auth/components/ForgotPasswordPage.test.tsx (0 test)
 ❯ src/features/auth/api.test.ts (10 tests | 2 failed) 78ms
   × auth api (P01.0 + P1b) > reads, saves, and deletes Hugging Face token via /api/auth/hf-token (P1c.8a)
     → getHfTokenStatus is not a function
   × auth api (P01.0 + P1b) > calls forgot-password and reset-password with CSRF and parses rememberMe in login (P1c.10a/10b)
     → forgotPassword is not a function
 ❯ src/features/jobs/hooks/useJobStream.test.ts (10 tests | 1 failed) 136ms
   × useJobStream > tracks bytesPerSecond and etaSeconds from status events and keeps null when unknown (P1c.9a)
     → expected undefined to be 15000000 // Object.is equality
 ❯ src/features/jobs/components/JobProgressTracker.test.tsx (7 tests | 1 failed) 392ms
   × JobProgressTracker > renders speed and ETA when provided and omits them when null or zero (P1c.9a)
     → Unable to find an element with the text: /38/.
 ❯ src/app/App.test.tsx (4 tests | 1 failed) 1052ms
   × App routing & i18n (P1b.4 + P1c pass 2) > renders /setup in Italian by default, switches language via sidebar footer without reload, navigates, and signs out
     → Unable to find an accessible element with the role "link" and name "Settings"
 ❯ src/features/setup/components/ModelDetailPage.test.tsx (failed on P1c.8c & P1c.9a)
   × expected "38.0 MB/s|38 MB/s" not found in DOM

 Test Files  8 failed | 8 passed (16)
      Tests  9 failed | 104 passed (113)
```

## 3. Endpoints created or changed

No backend endpoints were created or changed in this frontend step. Endpoints consumed from merged contracts:

| Method | Path | Auth | Request body / query | Response (status: schema) | Error codes | Contract file |
|---|---|---|---|---|---|---|
| GET | `/api/auth/hf-token` | session cookie | none | `200: HfTokenStatus` | `401 not_authenticated` | `contracts/P1c.8a.openapi.json` |
| PUT | `/api/auth/hf-token` | session cookie + CSRF | `HfTokenWrite` (`{ token }`) | `200: HfTokenStatus` | `401`, `403`, `422 invalid_hf_token` / list, `503 hf_token_unavailable` / `hub_unavailable` | `contracts/P1c.8a.openapi.json` |
| DELETE | `/api/auth/hf-token` | session cookie + CSRF | none | `204` | `401`, `403` | `contracts/P1c.8a.openapi.json` |
| POST | `/api/auth/forgot-password` | CSRF | `ForgotPasswordRequest` (`{ email }`) | `204` | `403`, `422` (list) | `contracts/P1c.10a.openapi.json` |
| POST | `/api/auth/reset-password` | CSRF | `ResetPasswordRequest` (`{ email, code, newPassword }`) | `204` | `403`, `422 invalid_code` (`attemptsRemaining`) / list, `429 too_many_attempts` | `contracts/P1c.10a.openapi.json` |
| POST | `/api/auth/login` | CSRF | `LoginRequest` (`{ email, password, rememberMe }`) | `200: UserRead` | `401`, `403`, `422`, `429` | `contracts/P01.0.openapi.json` |

Streams (SSE): `GET /api/lab/jobs/{jobId}/stream` (`contracts/P01.0.openapi.json`), `status` event (`JobStatusEvent`) with optional `bytesPerSecond: integer | null` and `etaSeconds: integer | null`, e.g. `{"status":"running","progress":44,"message":"Downloading","bytesPerSecond":38000000,"etaSeconds":112}`.

## 4. Component diagram (C3)

```mermaid
C4Component
  title P1c.8b-10b Frontend components

  Container_Boundary(frontend, "Frontend: React SPA") {
    Component(router, "AppRoutes / AppShell", "React Router", "Routes /settings and /forgot-password; Settings sidebar link")
    Component(settings, "SettingsPage / HfTokenCard / useHfToken", "React + RHF + Zod", "Manages Hugging Face token status, save, replace, and remove")
    Component(auth, "AuthPage / ForgotPasswordPage / VerifyEmailPage", "React + RHF + Zod", "Remember-me login, password reset flow, shared OtpCodeInput and PasswordPolicyHints")
    Component(authApi, "auth/api.ts + auth/schemas.ts", "TypeScript + Zod", "Typed HTTP calls for hf-token, forgot/reset-password, and login rememberMe")
    Component(setup, "ModelDetailPage / WeightDownloadBanner / useModelDownload", "React + EventSource", "Checks HF token on gated downloads; renders download speed and ETA")
    Component(jobs, "useJobStream / JobProgressCard", "React + EventSource", "Parses bytesPerSecond/etaSeconds from SSE status events and formats them")
  }
  System_Ext(backend, "Backend API", "/api/auth/* and /api/lab/*")

  Rel(router, settings, "renders /settings")
  Rel(router, auth, "renders /login, /forgot-password, /verify-email")
  Rel(settings, authApi, "calls")
  Rel(auth, authApi, "calls")
  Rel(setup, authApi, "calls getHfTokenStatus")
  Rel(authApi, backend, "HTTP JSON + CSRF")
  Rel(setup, backend, "SSE job stream")
  Rel(jobs, backend, "SSE job stream")
```

- `frontend/src/app/App.tsx`: Registers `/forgot-password` and `/settings` routes.
- `frontend/src/features/auth/components/AppShell.tsx`: Adds the `Settings` (`Impostazioni`) item to the sidebar navigation.
- `frontend/src/features/settings/components/SettingsPage.tsx`, `HfTokenCard.tsx`, `useHfToken.ts`: Settings page and Hugging Face token management card.
- `frontend/src/features/auth/components/AuthPage.tsx`, `ForgotPasswordPage.tsx`, `VerifyEmailPage.tsx`, `OtpCodeInput.tsx`, `PasswordPolicyHints.tsx`, `AuthNotice.tsx`: Sign-in `rememberMe` and `Forgot password?` link, two-step password reset flow, shared 6-digit box input, shared password hints, and success notice variant.
- `frontend/src/features/auth/api.ts`, `schemas.ts`, `notice-mapping.ts`: Contracts and HTTP calls for `/api/auth/hf-token`, `/api/auth/forgot-password`, `/api/auth/reset-password`, and `LoginRequest.rememberMe`.
- `frontend/src/features/setup/components/ModelDetailPage.tsx`, `WeightDownloadBanner.tsx`, `useModelDownload.ts`: Gated model token check and download speed/ETA rendering.
- `frontend/src/features/jobs/api.ts`, `useJobStream.ts`, `JobProgressCard.tsx`, `JobProgressTracker.tsx`, `frontend/src/lib/format.ts`: `JobStatusEvent` speed/ETA parsing and human-unit formatting.

## 5. Checks run

All commands were executed from `frontend/` after the final edit:

| Command | Result |
|---|---|
| `corepack pnpm lint` | Passed (exit code 0, 0 errors/warnings) |
| `corepack pnpm exec tsc --noEmit` | Passed (exit code 0) |
| `corepack pnpm test` | Passed (`Test Files 16 passed (16)`, `Tests 121 passed (121)`, `Duration 31.49s`) |
| `corepack pnpm build` | Passed (`dist/assets/index-CQxnH0Zo.js 572.60 kB`, `built in 13.17s`) |

Output tails:

```text
$ eslint .
(exit 0, no output)

$ vitest run
 Test Files  16 passed (16)
      Tests  121 passed (121)
   Start at  21:50:56
   Duration  31.49s (transform 6.91s, setup 58.26s, collect 29.62s, tests 40.64s, environment 185.23s, prepare 11.65s)

$ tsc --noEmit && vite build
✓ 1670 modules transformed.
dist/index.html                   0.57 kB │ gzip:   0.35 kB
dist/assets/index-Bco35Rfc.css   26.93 kB │ gzip:   6.00 kB
dist/assets/index-CQxnH0Zo.js   572.60 kB │ gzip: 156.29 kB
✓ built in 13.17s
```

## 6. Files touched

Only `frontend/` and `docs/steps/P1c.8-10-report.md`:

- Shared formatting & i18n: `frontend/src/lib/format.ts`, `frontend/src/lib/i18n/it.ts`, `frontend/src/lib/i18n/en.ts`
- Routing & shell: `frontend/src/app/App.tsx`, `frontend/src/app/App.test.tsx`, `frontend/src/features/auth/components/AppShell.tsx`
- Settings (P1c.8b): `frontend/src/features/settings/hooks/useHfToken.ts`, `frontend/src/features/settings/components/HfTokenCard.tsx`, `frontend/src/features/settings/components/SettingsPage.tsx`, `frontend/src/features/settings/components/SettingsPage.test.tsx`
- Auth (P1c.10a, P1c.10b, P1c.8a client): `frontend/src/features/auth/schemas.ts`, `frontend/src/features/auth/api.ts`, `frontend/src/features/auth/api.test.ts`, `frontend/src/features/auth/notice-mapping.ts`, `frontend/src/features/auth/components/AuthNotice.tsx`, `frontend/src/features/auth/components/OtpCodeInput.tsx`, `frontend/src/features/auth/components/PasswordPolicyHints.tsx`, `frontend/src/features/auth/components/VerifyEmailPage.tsx`, `frontend/src/features/auth/components/ForgotPasswordPage.tsx`, `frontend/src/features/auth/components/ForgotPasswordPage.test.tsx`, `frontend/src/features/auth/components/AuthPage.tsx`, `frontend/src/features/auth/components/AuthPage.test.tsx`
- Gated download check & download speed/ETA (P1c.8c, P1c.9a): `frontend/src/features/setup/hooks/useModelDownload.ts`, `frontend/src/features/setup/components/ModelDetailPage.tsx`, `frontend/src/features/setup/components/ModelDetailPage.test.tsx`, `frontend/src/features/setup/components/WeightDownloadBanner.tsx`, `frontend/src/features/jobs/api.ts`, `frontend/src/features/jobs/hooks/useJobStream.ts`, `frontend/src/features/jobs/hooks/useJobStream.test.ts`, `frontend/src/features/jobs/components/JobProgressCard.tsx`, `frontend/src/features/jobs/components/JobProgressTracker.tsx`, `frontend/src/features/jobs/components/JobProgressTracker.test.tsx`
- Report: `docs/steps/P1c.8-10-report.md`

## 7. Open points

- **Visual verification with Playwright:** Live-browser screenshot verification against a running backend with Playwright was not run in this session; all tests ran under Vitest + Testing Library with mocked `fetch` and `EventSource`.
- **Forgot-password rate limiting:** `contracts/P1c.10a.openapi.json` documents `3 sends per 15 min` in the summary of `POST /api/auth/forgot-password` while listing `204`, `403`, and `422` in responses (no `429` response on `/forgot-password`, unlike `/reset-password` which specifies `429 too_many_attempts`). If `/forgot-password` can ever return `429`, adding it to the contract response map will allow explicit rate-limit handling on the email step as well.
- **No commits made:** Per brief, all changes remain uncommitted in the working tree for lead review.
