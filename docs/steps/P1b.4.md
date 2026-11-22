# Step report: P1b.4 Auth screens and P1c UI redo (first pass)

- **Step:** P1b.4 (+ P1c first pass)
- **Owner:** agy frontend
- **Branch / commits:** uncommitted working tree changes on current branch (no commits made, per brief)
- **Date:** 2026-11-22

## 1. What the step does

Updates the authentication screens (`/login`, `/signup`, `/verify-email`) to match `contracts/P01.0.openapi.json` and the FigCraft frames, implementing the 202 pending-verification signup flow, live password-policy hints, 6-digit verification code input, configured OAuth provider buttons, shared `AuthNotice` error banners, and CSS liquid-glass styling. Also executes the first pass of P1c across `/setup` (family tags inside the search bar, `NN% match · estimated`), `/setup/:org/:name` (model detail page with quantization/hardware tables, four weight-download states, P3 evaluation placeholder, gated token placeholder, and "Try on this machine" streaming generation), and `/machines` (restyle only).

## 2. Test plan (written before the code)

| # | Kind | Test name | What it proves |
|---|------|-----------|----------------|
| 1 | UI | `AuthNotice.test.tsx` (3 tests) | Maps every contract/OAuth error code to the `auth-messages.png` banners, invokes `Enter code` action, never echoes unknown raw server codes |
| 2 | UI | `VerifyEmailPage.test.tsx` (4 tests) | Six digit boxes (`Digit N of 6`, `inputMode="numeric"`, `autoComplete="one-time-code"`), typing auto-advance, backspace, paste, 200 login, 422/429 handling, resend 204 + countdown |
| 3 | UI | `AuthPage.test.tsx` (8 tests) | Empty validation, 200 login, 401 red banner + invalid fields, 403 `email_not_verified` -> `Enter code` -> `/verify-email` + `resend-code`, configured OAuth providers + `?error=` mapping, live password policy hints + Zod gate, 202 signup -> `/verify-email` with router state (no session, no `localStorage`), 422/429 handling |
| 4 | contract/API | `auth/api.test.ts` (8 tests) | `signup` returns 202 `SignupPendingRead`, `verifyEmail` 200 + CSRF rotation, `resendCode` 204, `listAuthProviders`, `login`, `logout`, `getMe`, `429 Retry-After` |
| 5 | UI | `SetupPage.test.tsx` (4 tests) | Family tags inside search bar, `NN% match · estimated` & `fit.reason`, catalog search + gated filter, navigation to `/setup/:org/:name`, empty/403/401 states |
| 6 | UI | `ModelDetailPage.test.tsx` (6 tests) | P3 placeholder makes zero evaluation calls, gated placeholder makes zero token calls, ready -> downloading -> done SHA-256 SSE flow, `Try on this machine` streams `POST /api/lab/generate` and stores result in component state only (never `localStorage`), `fitStatus: unknown` skips `/api/lab/fit`, 422/409 download errors |
| 7 | UI | `App.test.tsx` (3 tests) | Auth guard redirects `/setup`, `/machines`, `/first-answer` to `/login`; sidebar navigation and sign out |

**Red evidence (captured before any implementation edits):**

Command: `cd frontend; corepack pnpm test` (exited with code 1):

```text
 ❯ src/features/setup/components/ModelDetailPage.test.tsx (0 test)
 ❯ src/features/auth/components/AuthNotice.test.tsx (0 test)
 ❯ src/features/auth/components/VerifyEmailPage.test.tsx (0 test)
 ❯ src/features/auth/api.test.ts (8 tests | 4 failed)
   × auth api (P01.0 + P1b) > signs up via POST /api/auth/signup returning 202 SignupPendingRead without rotating session
     → ZodError: id/createdAt/updatedAt Required (old api.ts parsed UserRead)
   × auth api (P01.0 + P1b) > verifies email via POST /api/auth/verify-email and refreshes CSRF
     → verifyEmail is not a function
   × auth api (P01.0 + P1b) > resends code via POST /api/auth/resend-code returning 204
     → resendCode is not a function
   × auth api (P01.0 + P1b) > lists configured OAuth providers via GET /api/auth/providers
     → listAuthProviders is not a function
 ❯ src/features/auth/components/AuthPage.test.tsx (8 tests | 8 failed)
   × AuthPage (P1b.4) > shows validation messages when submitting empty login fields
     → Unable to find role="button" and name "Sign In"

 Test Files  5 failed | 7 passed (12)
      Tests  12 failed | 82 passed (94)
```

## 3. Endpoints created or changed

Left empty per brief (ordered from Gemini separately).

## 4. Component diagram (C3)

Left empty per brief (ordered from Gemini separately).

## Screens implemented

| Frame (`view/figma/`) | Route | Component(s) | Status |
|---|---|---|---|
| `auth-sign-in.png`, `auth-sign-in-error.png` | `/login` | `AuthPage`, `AuthGlassFrame`, `AuthNotice` | Implemented |
| `auth-sign-up.png` | `/signup` | `AuthPage`, `AuthGlassFrame` | Implemented |
| `auth-verify-email.png`, `auth-verify-email-wrong-code.png` | `/verify-email` | `VerifyEmailPage`, `AuthGlassFrame`, `AuthNotice` | Implemented |
| `auth-messages.png` | shared | `AuthNotice`, `notice-mapping.ts` | Implemented |
| `models-browser.png` | `/setup` | `SetupPage`, `CatalogControls`, `ModelListSection` | Implemented (first pass) |
| `model-detail-try.png` | `/setup/:org/:name` | `ModelDetailPage`, `QuantizationAnalysisCard`, `TryOnMachineCard` | Implemented (P3 chart/table & "Saved on this card" are placeholders) |
| `weight-ready.png`, `weight-downloading.png`, `weight-done.png`, `weight-gated.png` | `/setup/:org/:name` | `WeightDownloadBanner` | Implemented (gated token form is a disabled placeholder) |
| `machines.png` | `/machines` | `MachinesPage`, `MachinesHardwareSection` | Restyled only |

## 5. Checks run

All commands were executed from `frontend/` after the final edit (`corepack pnpm ...` used because `pnpm` is exposed via `corepack` in this environment):

| Command | Result |
|---------|--------|
| `corepack pnpm test` | Passed (`Test Files 12 passed (12)`, `Tests 98 passed (98)`, `Duration 21.66s`) |
| `corepack pnpm lint` | Passed (0 errors, 0 warnings) |
| `corepack pnpm exec tsc --noEmit` | Passed (exit code 0) |
| `corepack pnpm build` | Passed (`dist/assets/index-R-9oyBBW.js 487.52 kB`, `built in 8.62s`) |

Output tails:

```text
$ vitest run
 Test Files  12 passed (12)
      Tests  98 passed (98)
   Start at  20:17:06
   Duration  21.66s (transform 3.11s, setup 31.04s, collect 13.56s, tests 24.95s, environment 85.78s, prepare 7.08s)

$ eslint .
(exit 0, no output)

$ tsc --noEmit && vite build
vite v6.4.6 building for production...
transforming...
✓ 1656 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   0.49 kB │ gzip:   0.32 kB
dist/assets/index-BG9OtEk3.css   25.78 kB │ gzip:   5.84 kB
dist/assets/index-R-9oyBBW.js   487.52 kB │ gzip: 136.73 kB
✓ built in 8.62s
```

## 6. Files touched

Only `frontend/` and `docs/steps/P1b.4.md`:

- Tokens & base CSS/HTML: `frontend/index.html`, `frontend/src/index.css`, `frontend/tailwind.config.ts`, `frontend/src/components/ui/badge.tsx`, `frontend/src/components/ui/progress.tsx`
- Routing & shell: `frontend/src/app/App.tsx`, `frontend/src/app/App.test.tsx`, `frontend/src/features/auth/components/AppShell.tsx`, `frontend/src/features/auth/components/RequireAuth.tsx`
- Auth (P1b.4): `frontend/src/features/auth/schemas.ts`, `frontend/src/features/auth/api.ts`, `frontend/src/features/auth/api.test.ts`, `frontend/src/features/auth/auth-context.ts`, `frontend/src/features/auth/AuthContext.tsx`, `frontend/src/features/auth/notice-mapping.ts`, `frontend/src/features/auth/components/AuthGlassFrame.tsx`, `frontend/src/features/auth/components/AuthNotice.tsx`, `frontend/src/features/auth/components/AuthNotice.test.tsx`, `frontend/src/features/auth/components/AuthPage.tsx`, `frontend/src/features/auth/components/AuthPage.test.tsx`, `frontend/src/features/auth/components/VerifyEmailPage.tsx`, `frontend/src/features/auth/components/VerifyEmailPage.test.tsx`
- Setup & model detail (P1c): `frontend/src/features/setup/format.ts`, `frontend/src/features/setup/components/CatalogControls.tsx`, `frontend/src/features/setup/components/ModelListSection.tsx`, `frontend/src/features/setup/components/SetupPage.tsx`, `frontend/src/features/setup/components/SetupPage.test.tsx`, `frontend/src/features/setup/components/ModelDetailPage.tsx`, `frontend/src/features/setup/components/ModelDetailPage.test.tsx`, `frontend/src/features/setup/components/WeightDownloadBanner.tsx`, `frontend/src/features/setup/components/QuantizationAnalysisCard.tsx`, `frontend/src/features/setup/components/TryOnMachineCard.tsx`
- Machines restyle (P1c): `frontend/src/features/machines/components/MachinesPage.tsx`, `frontend/src/features/machines/components/MachinesHardwareSection.tsx`
- Report: `docs/steps/P1b.4.md`

## 7. Open points

- Visual screenshot verification against a live running backend with Playwright was not run in this step (all checks ran against Vitest + Testing Library with mocked `fetch` and `EventSource`).
- Unused legacy components `frontend/src/features/setup/components/FamilyPicker.tsx` and `frontend/src/features/setup/components/ModelInspectorPanel.tsx` remain on disk (unreferenced) in case they are needed before final cleanup.

## Deviations from the frames

1. **Liquid glass CSS approximation:** FigCraft's `glass` effect has no exact CSS equivalent; reproduced in `frontend/src/index.css` using `backdrop-filter: blur(28px)` on `.auth-glass-card` (`rgb(24 26 32 / 0.7)`), `backdrop-filter: blur(8px) saturate(160%)` on the 560 px `.auth-glass-circle`, `mask-composite: exclude` gradient `::before` borders, inset shadows, and four `blur(100px)` glow blobs, falling back to solid `#181A20` under `prefers-reduced-transparency: reduce` or `prefers-reduced-motion: reduce`.
2. **Omitted unbacked auth controls (`auth-sign-in.png`):** `"Forgot password?"` and `"Keep me signed in on this machine"` are omitted because `contracts/P01.0.openapi.json` has no password-reset endpoint and `LoginRequest` (`additionalProperties: false`) accepts only `email` and `password`.
3. **Sidebar navigation (`AppShell.tsx`):** Unimplemented FigCraft sidebar items (`Inbox`, `Jobs`, `Repositories`, `Orchestrator`, `Sprint plans`, `Settings`) and the synthetic `"Runner 83032da · Disk 90% used"` footer widget are omitted so the sidebar exposes only active routes (`/setup`, `/machines`, `/first-answer`).
4. **Models browser (`models-browser.png`):** The `Ctrl+K` command-palette popup and parameter-size range slider (`7B - 32B`) are omitted because `GET /api/lab/catalog/models` and `GET /api/lab/first-start/models` do not expose parameter-range or sort filters.
5. **Machines & First Answer copy language:** Kept existing Italian copy in `MachinesPage` / `FirstAnswerPage` so existing tests remain intact while auth and `/setup` follow the FigCraft English copy and brief strings.

## Questions for the lead

1. **Copy language standardization:** `.claude/rules/frontend.md` and `GEMINI.md` require Italian UI copy, whereas `view/figma/*.png` and the quoted strings in `docs/steps/P1b.4-brief.md` (`"Email not verified yet"`, `"Enter code"`, `"NN% match · estimated"`, `"Try on this machine"`, `"Evaluation results arrive with phase P3"`, `"Token entry is not available yet"`) are in English. Should the final pass keep English from the Figma frames or translate everything to Italian?
2. **Verify-email error granularity (`contracts/P01.0.openapi.json` vs `auth-verify-email-wrong-code.png` / `auth-messages.png`):** `POST /api/auth/verify-email` currently returns `422 invalid_code` for both wrong and expired codes, with no structured `attemptsLeft` count in `DomainError`. Can the backend add a distinct `code_expired` code and an `attemptsRemaining` field so the UI can show the `"This code has expired"` banner vs `"Wrong code. N attempts left."`?
3. **OAuth callback provider query parameter (`contracts/P01.0.openapi.json`):** `GET /api/auth/oauth/{provider}/callback` redirects to `/login?error=<code>` without `?provider=<provider>`. Can the backend append `&provider=google|github` so the UI can render `"Google could not confirm your email"` / `"Sign-in with GitHub did not complete"` specifically?
4. **Auth forgot-password & persistent-session controls (`auth-sign-in.png`):** Are password reset and `"Keep me signed in"` planned for a later phase, or should they be removed from the Figma frame?
5. **Fit match percentage & catalog query filters (`models-browser.png`):** `FitEstimate` (`contracts/P01.7.openapi.json`) exposes `gpuLayers` and `totalLayers` but no `matchPercent` field; right now `computeMatchPercent()` derives `NN%` from `gpuLayers / totalLayers`. Should the backend provide `matchPercent` and/or parameter-range (`minParams`/`maxParams`) and `sort` query parameters?
6. **Download speed/ETA and GGUF header metadata (`weight-*.png`):** `JobStatusEvent` provides `progress` (0–100) and `message` without throughput (`MB/s`) or ETA, and `ModelRequirements` provides architecture/weights without GGUF header KV entries (`tensor_count`, `kv_count`). Are those planned for a later backend contract update?
7. **Machines live telemetry (`machines.png`):** `HardwareRead` (`contracts/P01.2.openapi.json`) provides static capacities (`cpuCount`, `ramTotalBytes`, `diskFreeBytes`, `vramTotalMb`, `vramFreeMb`) without live CPU % or RAM used bytes or active job slots. Should a telemetry endpoint be added later, or should `machines.png` drop those metrics?
