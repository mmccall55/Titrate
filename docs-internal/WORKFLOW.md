---
updated: 2026-12-06
authority: current
invalidated-by: a change to the build chain, the test harness, or how the site is deployed
---

# Workflow

How to change Titrate safely. For what the app is, see [ARCHITECTURE.md](ARCHITECTURE.md).
Machine-specific values — the Python path, the checkout path — are in
`CLAUDE.local.md` at the repository root (gitignored), not here.

Commands below are written as `python`. Use the project virtual environment's
interpreter: `.venv/Scripts/python` on Windows, `.venv/bin/python` elsewhere.

## The rule

**Never hand-edit `docs/assets/app/index-DwosoAbB.js`.**

Every change is a new `build/glpal_patchNN_<name>.py` that takes the previous
stage's output, asserts its input and output SHA-256, and is wired into
`build/build_fork.py`.

Why: there is no React source. The only guarantee of correctness is that the
whole chain reproduces byte-for-byte from the pinned upstream capture and
refuses to run on unexpected input.

## Non-negotiables

1. Never hand-edit the shipped bundle.
2. Never change the `GLPalDB` schema — store names, key paths, record shapes.
   The database name stays `GLPalDB`.
3. Never re-capture upstream. Every anchor and identifier is valid only for the
   pinned SHA.
4. Never commit health data. `exports/`, `backups/`, `private-data/`, `*.pat`
   are gitignored for that reason.
5. Ask Marc before pushing. A push redeploys the PWA he uses daily.

## Adding a change

**1. Find the anchor in the last artifact in the chain**: the artifact column
of the last row of the chain table in [CHAIN.md](CHAIN.md), which is generated
and so always current (at patch 32, `build/.artifacts/titrate-index-nototal.js`).
Run the build once to generate it — `.artifacts/` is gitignored.

Do **not** take anchors from `docs/`. `docs/` is post-recolour, so any colour
literal in an anchor must be the original purple (`#B19CD9`, and
`rgba(156, 123, 211, …)` in chart axis styling), never the shipped `#D69A5A`.

Generate long minified literals from the artifact. Do not retype them.

**2. Write `build/glpal_patchNN_<name>.py`.** Docstring format, in this order:

```
Symptom     what the user sees
Cause       the mechanism, named precisely
Fix         what changes and why that is the right place
What this deliberately does NOT change
Usage       python glpal_patchNN_<name>.py IN.js OUT.js
```

Assertions the script must make:

- `EXPECTED_INPUT_SHA256` matches, refuse otherwise
- every anchor occurs exactly the expected number of times, usually 1
- any new helper name is **absent** from the input
- anything that must stay untouched is still there — patch 14 asserts `v1` is
  unchanged, patch 12 asserts the dose chart's zoom is unchanged, patch 21
  asserts `v1`'s body survives byte-identical
- a global count invariant where one exists — patch 21 asserts the short-date
  call sites drop from 19 to 11, which catches an anchor matching somewhere
  unintended
- print the output SHA, then pin `EXPECTED_OUTPUT_SHA256` and re-run

**3. Wire it into `build/build_fork.py`**: a new `EXPECTED_<X>_SHA` constant, a
new block in `patch()`, and repoint `SHIP_SHA`.

**4. Regenerate the generated docs.** Do this before building.

```
python build/make_docs.py
```

Writes `docs-internal/CHAIN.md`, `INDEX.md`, and the identifier table inside
`ARCHITECTURE.md`. It reads `build_fork.py` and the patch scripts statically, so
it does not need a build first. Stage `[4]` of the build fails if `CHAIN.md` or
the identifier table is stale (`make_docs.py --check-chain`). `INDEX.md` is not
checked by the build; `make_docs.py --check` covers all three.

There is no `CHANGELOG.md`. Commit messages are written as user-visible
effects, so the changelog is:

```
git log --reverse --date=short --format='%ad  %s'
```

**5. Build.**

```
python build/build_fork.py
```

Stages: `[1]` extract upstream ZIP (SHA-checked) → `[2]…[2p]` every patch, SHA
in and out → `[3a]` recolour → `[3]` assemble (icons, index.html rewrite,
manifest, generated `sw.js`, `.nojekyll`, `robots.txt`) → `[4]` verify (no
external requests, no missing references, every precache entry exists, exactly
one `GLPal` string left in the bundle — the DB name — icons are the rebranded
ones, `CHAIN.md` and the identifier table current, every dynamic `import()`
target present) → `[5]` mirror into `docs/`.

Must print through the last patch stage, `[3] fork assembled` and `[4]` ok
with no `FAIL`. A `FAIL` at `[4]` stops before `[5]`, so `docs/` is not
touched. `git status` should then be clean if nothing actually changed.

`node --check docs/assets/app/index-DwosoAbB.js` if node is available.

`GLPAL_WORK`, `GLPAL_ARTIFACTS` and `GLPAL_DEST` override the build's temp,
artifact and output directories.

**6. Add or extend a test in `tests/`.** Keep seeds relative to `date.today()`.
A test pinned to a fixed calendar date goes stale silently.

**7. Commit** the patch script, `build_fork.py`, the regenerated `docs/`, the
regenerated `docs-internal/`, and the test. One-line message stating the
user-visible effect, e.g. "fix the weight chart period selector".

## Tests

Black-box Playwright (Python sync API) against a static server of `docs/` on
port 8099. `tests/testlib.py` provides `serve()`, `open_app(browser, seed)`,
IndexedDB seed/dump/clear JS, a `dose()` record factory, and a `Report` with
PASS/FAIL rows. Each test is a standalone script; run each and read the
`N/N checks passed` line.

| test | covers |
|---|---|
| `test_regression.py` | cases A–E: edit amount (same key), change date (key move), change medication (key move), delete (weights untouched), two meds one date (side-effects hit the right record) |
| `test_dates.py` | patch 7 display dates across five timezones, both read and write |
| `test_goalweight.py` | patches 9/10 — picker stays open, saves, persists, label in lb/kg |
| `test_chartperiod.py` | patch 12 — all four periods render differently at three history lengths |
| `test_currentlevel.py` | patch 13 — marker drawn, label not clipped, empty state |
| `test_samplenow.py` | patches 14/20 — card value tracks an independent Bateman reimplementation within 0.10 mg |
| `test_offline.py` | SW precache, offline cold launch, offline edit, zero egress |
| `test_axisyear.py` | patch 21 — history line starts at the left edge with one point per day, above and below a year |
| `test_nodemo.py` | patch 25 — Settings has no demo-data button; Import / Export CSV remains; seeded data untouched |
| `test_dosecalc.py` | patches 29, 30, 31 — results above the input and shown as zeros before input; calculator dose matches an independent exact method-B solve and peaks at the target; ml/unit lines; No dose needed; Avg Peak matches independent peak detection, excludes a peak still ahead, `--` with none; grid 2 / 4 columns |
| `test_logcalc.py` | patch 33 — Log this dose: disabled states, prefilled form, cancel and save, edited dose, custom medication, blocked when already logged today; ordinary Log Dose unaffected |
| `test_hiddenfeatures.py` | patches 24, 26, 27, 28, 32 — Total Doses hidden, 3-column grid; button labels renamed; with a plan and a storage item seeded, storage and plans are hidden, remaining cards, Quick Log, Log Dose, Dose Log and charts work, no crash, chunk never requested, records untouched |
| `test_dosetime.py` | patch 22 — card and chart place doses at their recorded time (HH:MM, AM/PM, weekly history); missing or bad time falls back to midnight; negative control is the patch-21 build |

### Running the tests

One-time setup, from the repository root:

```
python -m venv .venv
.venv/Scripts/python -m pip install playwright pillow
.venv/Scripts/python -m playwright install chromium
```

Then run each script, e.g. `.venv/Scripts/python tests/test_regression.py`.
`TITRATE_SITE` defaults to the checkout's `docs/`; set it only to test another
build (the patch-21 negative control in `test_dosetime.py`).

Earlier environments needed three local edits to `testlib.py` (threaded server,
`wait_until="load"`, wait for the `medications` store before seeding). They
are not committed. If a test hangs on `page.reload()` or a seed races Dexie's
first open, those are the fixes to try.

## Git

Branch `main`, remote `origin = https://github.com/mmccall55/Titrate.git`.
Authentication is Git Credential Manager on this machine; no token file is
involved.

`.gitattributes` forces LF in the working tree. The build hashes files on disk,
so a CRLF checkout would change the service-worker cache fingerprint. The build
scripts also write with `newline="\n"` for the same reason: a clean build
leaves `git status` clean on Windows and Linux alike.

## Deploy

**Ask Marc before every push.** A push redeploys the PWA he uses daily.

```
git push origin main
```

GitHub Pages rebuilds from `docs/` on `main`.

## Verify a deploy

GitHub Pages serves `docs/`. Use the desktop app's browser pane.

- **navigate** the pane to `sw.js?cb=<anything>` and check the
  `titrate-<fingerprint>` cache name matches what the build printed; then
  navigate to `assets/app/index-DwosoAbB.js?cb=<anything>` and hash
  `document.body.innerText` against the build's `docs/` bundle SHA
- do **not** use `fetch()` from an app page: once the worker controls the page,
  asset requests are answered from its cache with `ignoreSearch: true`, so a
  cache-busting query still returns the previous version. Navigations are
  network-first and bypass this.
- load the app and confirm `GLPalDB` still has its eight stores

The browser pane has its own profile, so `GLPalDB` reads zero records there.
That is not Marc's data; his installed PWA is untouched.

## Environments

| environment | used for | quirks |
|---|---|---|
| Local checkout in Claude Code (Windows) | builds, tests, commits, push | use the `.venv` interpreter; `python3` on Windows is the Microsoft Store stub |
| Desktop browser pane | verifying the live deploy | separate browser profile |

Until December 2026 the project ran in a Cowork project through a mounted Linux
VM (no unlinks, no github.com egress) with tests and pushes routed through a
cloud container. That workflow is retired; it is described in git history and
in [archive/2026-08-28-transfer-package.md](archive/2026-08-28-transfer-package.md).
