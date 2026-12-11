# Plan: fix the habit-hooks findings

Branch `feature/habit-hooks` (from `feature/v1`). The first full run (`habit-hooks --all`) reports 120 findings. The goal
is a run that exits 0, with no behaviour change. The test suite must stay at 741 passed, 3 skipped.

## Rules for every task

- Read the coaching text that habit-hooks prints for each smell, and follow it. Do not game the metric: a split that
  only moves branches or lines to another place is not a fix.
- If a file or function has no real seam, leave it and report it with one sentence on why. Do not snooze.
- Keep public import paths of the converter and the add-in working, or update every caller in the same task.
- Run habit-hooks with `$env:PATH = "$env:USERPROFILE\.habit-hooks\venv\Scripts;$env:PATH"`, then
  `habit-hooks --file <path>` for each file that you changed.
- Run `python -m pytest -q` in PowerShell (Python 3.9). Commit with the trailer
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Comments only explain what the code does or why. Lines stay under 140 characters.

## Tasks

| Task | Area | Findings | Model | Depends on | Status |
| --- | --- | --- | --- | --- | --- |
| A | `converter/` | 4 complexity, 2 parameters, 7 swallowed exceptions, 7 oversized files, 1 duplicate | opus | none | Not Started |
| B | `addin/` | 1 complexity, 1 parameters, 14 swallowed exceptions, 2 oversized files | sonnet | none | Not Started |
| C | `spike/` | 2 complexity, 3 oversized functions, 8 swallowed exceptions, 4 duplicates | sonnet | none | Not Started |
| D | `tests/` | 1 complexity, 19 parameters, 6 unused imports, 1 unused variable, 13 oversized files, about 25 duplicates | sonnet | A, B | Not Started |

A, B and C touch disjoint folders and run in parallel worktrees. D runs after A and B are merged, because their module
splits change the imports that the tests use. A and B may change import lines in `tests/` only where a moved name needs it.

The full finding list is in the run output of `habit-hooks --all` on this branch.
