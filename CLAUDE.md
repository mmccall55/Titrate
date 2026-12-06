@README.md

## Working on this repo with Claude Code

Read these before changing anything; they are the project's memory:

- @docs-internal/WORKFLOW.md — how to write a patch, build, test, deploy
- `docs-internal/GOTCHAS.md` — read before writing a new patch
- `docs-internal/ARCHITECTURE.md` — schema, level model, minified identifiers
- `docs-internal/DECISIONS.md` — append an entry for any decision that would
  otherwise be re-litigated
- `docs-internal/OPEN-ITEMS.md` — update when an item is fixed or found

Files under `docs-internal/archive/` are frozen history, never current truth.

### Commands

Use the venv interpreter: `.venv/Scripts/python` (Windows). `python3` on
Windows is the Microsoft Store stub and does not run.

- Build: `.venv/Scripts/python build/build_fork.py` — must end with `[4]` ok
  and `[5] mirrored`; `git status` is clean afterwards if nothing changed
- Generated docs: `.venv/Scripts/python build/make_docs.py` (`--check` to verify)
- Tests: `.venv/Scripts/python tests/test_<name>.py`, read the
  `N/N checks passed` line

### Rules Claude Code must keep

- Never edit files under `docs/` by hand; they are build output.
- Never edit `docs-internal/CHAIN.md` or `docs-internal/INDEX.md`, or the
  identifier table in `ARCHITECTURE.md`, by hand; run `make_docs.py`.
- Every bundle change is a new `build/glpal_patchNN_<name>.py`, with the
  docstring format and assertions WORKFLOW.md lists.
- Take anchors from `build/.artifacts/`, never from `docs/` (post-recolour).
- Commit messages: one line, the user-visible effect.
- Never push without Marc's go-ahead in this conversation. Settings make
  `git push` prompt; do not route around that.
- Never read, copy or commit health data or token files.
