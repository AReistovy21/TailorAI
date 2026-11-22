# Brief 2 for agy: P1b.4 and P1c, second pass

Same rules as `docs/steps/P1b.4-brief.md` (read it again): `frontend/` only, tests first, no commit, report in `docs/steps/P1b.4.md` (update it, keep the sections). Your first pass is in the working tree and passed its checks. The lead answered your questions; this pass applies the answers.

## 1. Language switch (answers your question 1)

The UI has **two languages, Italian and English, with a switch built as radio buttons** (`role="radiogroup"`, two `role="radio"` options "IT" and "EN", arrow keys move the choice, visible focus). Italian is the default.

- One typed dictionary per language, for example `frontend/src/lib/i18n/it.ts` and `en.ts`, with the same keys (a test checks that both have exactly the same keys, and that no value is empty).
- A small context and a `useT()` hook; **no new dependency**.
- Every user-visible string goes through the dictionary: auth, setup, model page, downloads, machines, first answer, the banners, aria labels, `<title>`, and the backend error `code` to text mapping. Texts that come from the server (`message`) are never shown; show the dictionary text for the `code`, and a generic one for an unknown code.
- The choice is saved in `localStorage` (wrap every read and write in `try/catch`; the app must work without storage) and sets `<html lang>`.
- Where the switch lives: top right of the auth screens (inside the glass layer, not inside the card) and the footer of the sidebar.
- The existing Italian strings (Machines, first answer) become the Italian dictionary as they are, so the current tests keep passing. English text for those screens: write it plainly, same meaning.
- Numbers, dates and sizes follow the chosen language (`Intl`).
- Tests: switching changes the visible text without a reload; the choice survives a remount; both dictionaries have the same keys; an unknown error code shows the generic text in both languages.

## 2. Fit: no invented percentage (answers your question 5)

Remove `computeMatchPercent` and every "NN% match". Show the **verdict of the fit estimate** that the backend already returns (P1.7 contract): all on GPU, hybrid (with the GPU layers as "N of M layers on GPU" when both numbers exist), too big, unknown. Always with the word "estimated" (and its Italian twin from the dictionary). A blocked option still shows its `blockedReason`. Keep the thin bar only if it is filled from real data (`gpuLayers / totalLayers` for hybrid, full for all on GPU, empty for too big, hidden for unknown) and has no number or "match" label. Update the frame deviation list in the report.

## 3. Auth: use the new backend fields (answers your questions 2 and 3)

The backend changed (contract `contracts/P01.0.openapi.json`, read it again):

- `POST /api/auth/verify-email` answers `422 invalid_code` with `detail.attemptsRemaining` (an integer). Show "Wrong code. N attempts left." (and its Italian twin). When it is `0`, the next guess gets `429 too_many_attempts`: show that banner and disable the boxes until the `Retry-After` seconds pass.
- **There is no `code_expired` code, on purpose** (it would tell a caller that an unverified account exists for an email). The server says "wrong or expired" in one answer. The page itself knows when it sent the code: keep the send time in component state (set on arrival from signup, on a successful resend), and after 10 minutes show the "This code has expired" banner and a prominent "Send a new code" action. After a reload the time is unknown: then show only the generic wrong-or-expired text with the resend link. Never claim "expired" from a server answer.
- The OAuth failure redirect is `/login?error=<code>&provider=<google|github>`. Use `provider` to name the provider in the banner ("Google could not confirm your email", "Sign-in with GitHub did not complete"). Accept only `google` or `github`; any other value shows the same text without a provider name. Remove the query from the URL after reading it (`replace: true`).
- Tests: `attemptsRemaining` text for 4, 1 and 0; 429 disables the boxes; the 10 minute expiry with fake timers; the redirect with a good, a missing and a hostile `provider` value.

## 4. Not in this pass

Forgot password, "keep me signed in", real download speed and ETA, live machine telemetry, the model tree: all stay out (the lead decided that earlier). Do not add them.

## Checks and report

From `frontend/`: `pnpm test`, `pnpm lint`, `pnpm exec tsc --noEmit`, `pnpm build`, with the output tails in the report. Update the "Deviations from the frames" and "Questions for the lead" sections. If you leave a screen with inline strings, list it in the report.
