---
name: call-agy
description: How to hand a frontend (A-fe) or backend task to the agy Antigravity CLI from the lead session. Use before running agy.
---

# Calling agy

`agy` (Antigravity CLI) is installed on this machine. To hand a frontend task to it, run from the repo root:

```bash
agy --mode accept-edits -p "<task: phase id, the contract path, what screen to build>"
```

- Always name the phase id and the contract file in the prompt; it reads `GEMINI.md` and `.agents/skills/`.
- Use `--mode plan` first when the screen is not obvious. Never pass `--dangerously-skip-permissions`.
- Review its diff and its report yourself. It must report the frontend checks it ran.
- Backend hand-off: a tiny trial step (2026-11-18) passed: tests first and committed alone, only its folder touched, checks run, report filled. Not yet run on a real step (pilot P1.7) or on a frontend phase.
