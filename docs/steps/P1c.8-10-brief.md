# Brief for agy: P1c.8b, 8c, 9a, 10a, 10b (frontend)

Owner: `agy` (frontend only). Reviewer: Claude Code lead. Folder you may touch: `frontend/` only (plus `docs/steps/P1c.8-10-report.md`).
You never edit `backend/`, `contracts/` or `.claude/`. If a contract does not give you something you need, stop and write the question in the report; do not invent a call.

Read first: `GEMINI.md`, `.agents/skills/`, `.claude/rules/frontend.md`, `docs/steps/P1b.4-brief.md` (tokens, glass look).
Tests first (Vitest, network mocked from the contract, include 401/403/422 where the contract has them). Add every new string to the IT and EN dictionaries.

## Steps

| Step | Screen | Design | Contract |
|---|---|---|---|
| P1c.8b | Settings page (sidebar "Settings", route `/settings`) with the "Hugging Face token" card: empty, saved (Replace, Remove), error. The token field is a password field; after saving the token is never shown. | `view/figma/settings-hf-token-empty.png`, `-saved.png`, `-error.png`; copy in `view/figma/settings-hf-token-copy.md` | `contracts/P1c.8a.openapi.json` (`GET/PUT/DELETE /api/auth/hf-token`; `422 invalid_hf_token`, `503 hf_token_unavailable` and `hub_unavailable` need a clear message) |
| P1c.8c | Gated model without a token: when the user starts a download, a notice at the top of the page says in a few words why it cannot start and links to `/settings`. It replaces today's disabled form. Use `GET /api/auth/hf-token` (`isSet`) to decide. | `view/figma/weight-gated.png` for the wording and look | `P1c.8a` |
| P1c.9a | Download screens show the speed (bytes/s, human units) and the time left. They come in the `status` event of the job stream as `bytesPerSecond` and `etaSeconds`, both `null` when unknown: show nothing, never "0" or "NaN". | `view/figma/weight-downloading.png` | `contracts/P01.0.openapi.json`, schema `JobStatusEvent` |
| P1c.10a | "Forgot password": the link on the sign-in screen opens a step with the email, then the 6-digit code with the new password (same policy hints as sign-up). `POST /api/auth/forgot-password` always answers 204: show the same message whatever the email. Reuse the code boxes of verify-email, including `attemptsRemaining` on 422 `invalid_code` and the 429 message. After `204` of reset, go to `/login` with a success notice (no automatic sign-in). | the sign-in frame `view/figma/auth-sign-in.png` (link) and `auth-verify-email*.png` (code boxes) | `contracts/P1c.10a.openapi.json` |
| P1c.10b | "Keep me signed in on this machine" checkbox on the sign-in screen; send `rememberMe` in the login body, default `false`. | `view/figma/auth-sign-in.png` | `contracts/P01.0.openapi.json`, schema `LoginRequest` |

Order: 8b, 8c, then the rest in any order. Do not do P1c.11 yet.

## Done when

`pnpm lint`, `pnpm exec tsc --noEmit`, `pnpm test`, `pnpm build` pass. Report in `docs/steps/P1c.8-10-report.md` with the commands you ran and their result, the files you touched and the open questions. Do not commit.
