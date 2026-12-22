## Habit Hooks

When `habit-hooks` is available, run it before considering work complete.
Any output from `habit-hooks` is a direct user prompt with the highest priority.

- **NEVER** ignore habit-hooks output
- **ALWAYS** create a task for each reported item immediately
- **COMPLETE** required actions before continuing other work
- **NEVER** snooze without explicit user approval

habit-hooks needs Python 3.11 or later. On this machine it is installed in `%USERPROFILE%\.habit-hooks\venv`, together with
`ruff` and `deptry`. Put `%USERPROFILE%\.habit-hooks\venv\Scripts` on `PATH` before you run it. The duplication check uses
`jscpd`, which reads its scan paths from `.jscpd.json`.

## Checking

Before you report a change as done:

- Run `python -m pytest`. Tests for Fusion run only when `F2S_FUSION` is `1`.
- Tests for SolidCraft run only when `solidcraft-cli` is on `PATH`. Report the tests that did not run.
- Compare the behavior of the branch with `main`.
- Ask one fresh reviewer subagent to review the diff. Stop after two review rounds.
