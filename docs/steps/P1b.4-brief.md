# Brief for agy: P1b.4 (auth screens) and P1c (UI redo, first pass)

Owner: `agy` (frontend only). Reviewer: Claude Code lead. Folder you may touch: `frontend/` only.
You never edit `backend/`, `contracts/` or `.claude/`. If the contract does not give you something you need, stop and write the question in your report; do not invent a call.

Read first: `GEMINI.md`, `.agents/skills/` (`frontend-design`, `react-best-practices`, `web-design-guidelines`, `tdd`), `.claude/rules/frontend.md`.

## Design source

The owner designed every screen in FigCraft (file `view/TailorAI.figcraft`). The frames are exported as PNG in `view/figma/` (1920 px wide, 1 px = 1 unit). Look at each image before you write the screen. Older Hugging Face reference shots are in `view/*.png`: they are inspiration, not the target.

| PNG in `view/figma/` | Screen | Route |
|---|---|---|
| `auth-sign-in.png` | Sign in with glass card and glass circle | `/login` |
| `auth-sign-up.png` | Sign up with the three password hints | `/signup` |
| `auth-sign-in-error.png` | Sign in with the red error banner and red fields | `/login` |
| `auth-verify-email.png` | Enter the 6-digit code | `/verify-email` (new) |
| `auth-verify-email-wrong-code.png` | Wrong code: red boxes and "attempts left" | `/verify-email` |
| `auth-messages.png` | Six banners (red = failed, amber = user must act first) | shared `AuthNotice` component |
| `machines.png` | Machines (this machine, hardware, engines) | `/machines` |
| `models-browser.png` | Model search with family tags and "estimated" fit | `/setup` |
| `model-detail-try.png` | One model: quantization table, hardware list, "Try on this machine" | model page under `/setup` |
| `weight-ready.png` | Weight file ready to download | model page |
| `weight-downloading.png` | Download in progress (progress bar, speed, cancel) | model page |
| `weight-done.png` | Downloaded and SHA-256 verified | model page |
| `weight-gated.png` | Gated model: needs a Hugging Face token | model page |

## Tokens (from the Figma file; put them in `tailwind.config.ts` or CSS variables once, never repeat the hex)

| Token | Value | Use |
|---|---|---|
| page | `#0E0F12` | page background and input fields |
| surface | `#181A20` | cards and panels |
| raised | `#1E2028` | secondary buttons, selected tab |
| border | `#262932` | all 1 px borders; `#2F3340` on raised buttons |
| text | `#F4F4F5` | primary text |
| muted | `#8A8F9E` | secondary text |
| faint | `#5C6170` | footnotes, disabled text |
| accent | `#38BDF8` | primary button, links, focus, active box |
| brand | `#3B82F6` | logo tile |
| ok / warn / error | `#34D399` / `#FBBF24` / `#F87171` | states; banner fills `#2A1517` (error) and `#2A2210` (warn), borders `#7F1D1D` and `#78350F`, title colours `#FCA5A5` and `#FCD34D` |
| glow | `#38BDF8`, `#818CF8`, `#34D399`, `#FB7185` | blurred blobs behind the auth circle |

Radii: auth card 20, panels 16, fields 12, selects and small buttons 10. Font: Inter; mono for file names, code boxes and metadata (`ui-monospace`). Sizes follow the frames (13 px body in forms, 11.5 to 12.5 px secondary).

## Liquid glass (auth screens only in this pass)

FigCraft's `glass` effect has no exact CSS twin. Reproduce it with CSS and say so in your report:

- Circle behind the card (560 px, centred on the card): `background: rgb(255 255 255 / 0.05)`, `backdrop-filter: blur(8px) saturate(160%)`, a 1.5 px border drawn with a gradient (white 67% at the top, 6% in the middle, 40% at the bottom, via a masked `::before`), an inset highlight from the top left (`box-shadow: inset 2px 2px 6px rgb(255 255 255 / 0.35), inset -2px -2px 8px rgb(255 255 255 / 0.08)`).
- Four blurred blobs behind the circle (`filter: blur(100px)`, opacity 0.5 to 0.75): sky top left, rose top right, indigo right, emerald bottom left.
- Card: `background: rgb(24 26 32 / 0.70)`, `backdrop-filter: blur(28px)`, gradient 1 px border (white 50% top, 8% middle, 25% bottom), shadow `0 24px 48px rgb(0 0 0 / 0.4)`.
- Respect `prefers-reduced-transparency` and `prefers-reduced-motion`: fall back to the solid `#181A20` card and no circle blobs. Keep text contrast at least 4.5:1 on the glass.

## P1b.4: auth screens

Contract: `contracts/P01.0.openapi.json` (the auth contract, edited by P1b). The base path is `/api/auth/...`. Endpoints you use: `GET /csrf`, `POST /signup` (202, then the code screen), `POST /login`, `POST /verify-email` (200 signs in), `POST /resend-code` (always 204), `GET /providers` (show only the buttons for configured providers), `GET /oauth/{provider}/start` (browser navigation with `window.location`, not `fetch`), `GET /me`, `POST /logout`.

Rules the UI must follow:

- Signup does **not** sign in any more: it answers 202 and you go to `/verify-email`, keeping the email in router state (never in the URL, never in `localStorage`). The current signup screen assumes 201 plus a session and is broken: fix it.
- Password policy, same in the Zod form and in the hints: at least 8 characters, one uppercase letter, one special character. The three hints flip from grey to green as the user types. The server rule wins: show its 422 message.
- Code screen: six one-digit boxes, paste of a whole code fills them, auto-advance, backspace goes back, `inputMode="numeric"`, `autoComplete="one-time-code"`. The resend link is disabled with a visible countdown after use. Texts like "10 minutes" and "5 attempts" come from the frames; if the API answers with a different limit, trust the API.
- Errors: map every code in the contract's error responses of these endpoints to a banner from `auth-messages.png` (expired, too many wrong codes, not verified yet with an "Enter code" action, provider email not verified, provider sign-in cancelled, rate limited). Domain errors use `{"detail": {"code", "message"}}`; use the `code` to choose the banner and never show raw server text for unknown codes.
- Login of an unverified user: show the amber "Email not verified yet" banner with the action that goes to `/verify-email` and calls `resend-code`.
- Accessibility: labels tied to inputs, `aria-live="polite"` on banners, focus moves to the first invalid field or to the banner, visible focus ring in the accent colour, the code boxes announce "digit N of 6".
- No new dependency for the glass or the code boxes.

## P1c (first pass): the other screens, from the frames

Restyle and restructure the existing screens to match the frames. Reuse the existing features (`setup`, `machines`, `downloads`, `chat`, `engines`, `jobs`) and their API clients; do not add a second client for something that exists.

- **`/setup` models browser** (`models-browser.png`): family tags are the family picker (LLM, BERT, embedding, MDL) inside the search bar. Every fit percentage is labelled **"estimated"** (`NN% match · estimated`); a blocked option shows its `blockedReason`.
- **Model page** (`model-detail-try.png`): quantization table and hardware list use the data the setup features already load. The **Try on this machine** card reuses the first-answer flow of the `chat` feature (`POST /api/lab/generate` stream, measured tokens/s next to the estimated one).
- **Weight download** (`weight-*.png`): four states driven by the existing downloads job and SSE stream (ready, downloading with progress and cancel, done with SHA-256 verified, gated).
- **Machines** (`machines.png`): restyle only.

### Placeholders (draw them, do not wire them)

These parts have **no backend yet**. Build the visual component with static data, mark it clearly, and make no network call:

1. The KLD and Top-1 chart and table in the model page: label it "Evaluation results arrive with phase P3" and keep it visually as in the frame. It is a placeholder, not data.
2. "Saved on this card · date": there is no endpoint that stores a run on a model. Show the measured result in the page and keep it in component state only. Do not write it to `localStorage` as if it were saved.
3. "Add HF token" and "Save and download" in the gated state: the token screen is a disabled-looking form with a note "Token entry is not available yet". Do not send the token anywhere.
4. The Model Tree block of the Hugging Face reference is not part of the product: leave it out.

If a screen needs data the contracts do not give, put the question in your report instead of guessing.

## Tests and checks (tests first)

Write failing Vitest tests first and commit nothing yourself (the lead commits): password policy and hint states, the code boxes (typing, paste, backspace), signup 202 leading to the code screen, the error-code to banner mapping, the "estimated" label, and the placeholder components making no request. Then implement.

Run from `frontend/` and report the output tail of each: `pnpm test`, `pnpm lint`, `pnpm exec tsc --noEmit`, `pnpm build`.

## Report

Fill `docs/steps/P1b.4.md` from `docs/templates/step-report.template.md` (test plan, red evidence, screens table, checks, files touched). Add a section "Deviations from the frames" and a section "Questions for the lead". Do not fill sections 3 and 4 (endpoints table and C3 diagram): the lead orders those from Gemini separately.
