---
paths:
  - "frontend/**"
---

# Frontend Rules

## Structure

- One folder per feature in `src/features/<feature>/`: components, hooks, `api.ts`, tests.
- Shared UI comes from `src/components/ui/` (shadcn/ui). Use an existing component before writing a new one.
- Routing in `src/app/` with React Router; one route per screen of the C4 component.

## Data

- All HTTP calls of a feature live in its `api.ts`; components never call `fetch` directly.
- Request and response types match the phase's `contracts/<phase-id>.openapi.json`.
- Validate forms with React Hook Form + Zod; the Zod schema mirrors the contract's request schema.
- Global state in Zustand only when more than one screen needs it; otherwise local state.
- Send cookies with requests (`credentials: 'include'`) and the CSRF header on every mutating call. Never store tokens in `localStorage`.

## UI

- Tailwind utility classes; no inline `style` except for dynamic values.
- Every screen handles loading, empty and error states.
- Accessibility: semantic elements, labels on every input, keyboard navigation, visible focus, sufficient contrast.
- Charts with Recharts, graphs/DAG canvas with ReactFlow — no other chart or canvas libraries.
- Texts shown to the user come from one dictionary per language (Italian and English), picked with a language switch built as radio buttons (owner, 2026-11-22). Italian is the default; the choice is kept in `localStorage` as a per-viewer preference. No string is written inline in a component, and no i18n dependency is added for this.
- Visual quality (from `cook` & `DESIGN.md`): follow `DESIGN.md` for palette, typography (`IBM Plex Sans` / `JetBrains Mono`), and shapes (`rounded-2xl` cards, `rounded-xl` sub-cards, `rounded-full` pills, Fit Sky `#0EA5E9` / Suite Cobalt `#2563EB`); treat reference mockups as the minimum bar; follow the slop ban list in `GEMINI.md`; visually verify every changed page/state at a fixed viewport with Playwright before PR.

- Screen workflow (owner, 2026-11-28): every new screen is designed first in Figcraft (`view/TailorAI-providers.figcraft`) and the frontend agent waits for the owner's approval before writing any `frontend/` code. Every screen follows the Quantization page template (form card, job panel, collapsible history, `GlassPanel` surfaces); details in `GEMINI.md`.

## Anti-patterns

- NEVER put business rules in the frontend that the backend does not also enforce.
- NEVER call an endpoint that is not in a merged contract or the phase's contract.
- NEVER add a UI library when shadcn/ui or Tailwind can do it.
