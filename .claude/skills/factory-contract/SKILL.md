---
name: factory-contract
description: The rules an unattended factory coding run must respect, including what makes the factory hand a pull request to the owner instead of merging it. Use at the start of every factory run on a `factory/<KEY>` branch, before choosing how to change a file, and again before opening or updating the pull request.
---

# Factory contract

The factory playbook named at the end of your first message is authoritative. This skill does not
replace it: it adds what the factory checks on your pull request and how your harness reports. Where
the two differ, the playbook wins.

## Nobody answers in the thread

- Never ask the user in the thread. A skill that tells you to ask the user (for example
  `diagnosing-bugs`, or its human-in-the-loop script template) means, in a factory run: report
  `waiting` with one concrete question and two or three options, then end the turn.
- Never merge, never arm auto-merge, never push to `main`. The owner merges.

## What makes the pull request a handover

The factory evaluates every pull request in `lib/merge-decision.ts`. Any of these makes it a handover
to the owner. Do not work around them; if the issue really needs one, do the work and say so in your
merge assessment.

**Hard limits** (`hardLimits()`):

- The issue carries the `review` label.
- A check failed on the latest commit, or the pull request conflicts with its base branch.
- Bugbot did not complete its review, or has unresolved medium or high findings (when the repo uses Bugbot).
- The pull request touches a sensitive path. Renames count: the old name is checked too.
  `drizzle/**`, `**/migrations/**`, `lib/auth/**`, `**/auth/**`, `.env*`, `**/.env*`,
  `**/security/**`, `**/.security*`, `**/*security*`, `Dockerfile*`, `**/Dockerfile*`.
  A repo may add paths of its own; these always apply.
- The pull request adds lines to a lockfile:
  `package-lock.json`, `**/package-lock.json`, `bun.lock`, `**/bun.lock`, `bun.lockb`, `**/bun.lockb`,
  `pnpm-lock.yaml`, `**/pnpm-lock.yaml`, `yarn.lock`, `**/yarn.lock`.
- A C4 boundary is crossed (`lib/c4-boundary.ts`): a file under `app/`, `components/`, `frontend/`,
  `src/ui/`, `src/frontend/` or `pages/` touches a database path (`db/`, `database/`,
  `DirectDbBypass`, `relationalDb`, `redisStore`, `quantizationWorker`, `hardwareNode`) or imports a
  database driver (`drizzle-orm`, `@neon/serverless`, `pg`, `mysql`, `mysql2`, `redis`, `ioredis`,
  `@prisma/client`, `typeorm`, `sqlalchemy`, `psycopg2`, `asyncpg`, `pymongo`).

**Other reasons:**

- Your merge assessment is missing, or does not recommend `merge`.
- You changed UI files and attached no screenshots, when you had a browser to take them.
- You changed the repo's trusted checks (the scripts its setup recipe runs).
- You added dependencies the job's C4 component does not list as its technologies.
- Nothing proves the checks passed at the pull request's head: run `factory-verify` on the pushed commit.

## Which skill when

- A bug: `diagnosing-bugs` to build a loop that reproduces it, then `tdd` for the failing test.
  The playbook's order still holds: the failing test in its own commit, then the fix.
- New behaviour: `tdd`.
- Many files to search and you only need the answer: the `esploratore` subagent (read-only).
- Tests, lint or typecheck to run and you only need what fails: the `test-runner` subagent.

Under Antigravity these two subagents are not installed yet: search and run the checks yourself.
A subagent runs on your own model. It never counts as a review of your work: the factory reviews
with a different model after you report the pull request.

## Harness differences

| | Claude Code | Antigravity |
|---|---|---|
| Report a stage | `report_stage` tool of the `factory-report` server | `report_stage` if you have it; otherwise no stage calls (see below) |
| Read and search | `Read`, `Grep`, `Glob` | `read_file` and its search tools |
| Run a command | `Bash` | `run_command` |
| Start a subagent | `Agent` | `invoke_subagent` |

Without a `report_stage` tool the factory follows you from what you leave: a pull request on your
branch moves the job to `pr`, and a turn that ends without one moves it to `waiting` with your last
message as the question. So when you are blocked, make your last message the question, and put your
merge assessment (interpretation, assumptions, confidence) in the pull request body.
