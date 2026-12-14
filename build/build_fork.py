#!/usr/bin/env python3
"""
Assemble the GLPal editable-dose fork from the captured upstream ZIP.

Inputs (same directory):
  glpal-upstream.zip   captured 2026-08-13 from https://glpal.app/app/
  glpal_patch.py       deterministic six-part patcher

Outputs:
  upstream/            untouched extracted upstream assets
  glpal-index.js       untouched upstream bundle (convenience copy)
  glpal-index-editable.js  patched bundle
  fork/                complete, self-contained, base-path-agnostic PWA

Every stage is hash-verified. The script refuses to continue on any mismatch.
"""

from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent          # build/
REPO = ROOT.parent                               # repository root
ZIP = REPO / "upstream" / "glpal-upstream.zip"
ARTIFACTS = Path(os.environ.get("GLPAL_ARTIFACTS") or (ROOT / ".artifacts"))

# The project folder is a mount that permits writes but not unlinks, so the
# tree is assembled in scratch space and mirrored in as the final step.
WORK = Path(os.environ.get("GLPAL_WORK") or tempfile.mkdtemp(prefix="glpal-"))
UPSTREAM = WORK / "upstream"
FORK = WORK / "fork"
# Output location. Defaults to fork/ beside this script; set GLPAL_DEST to
# build straight into a checkout root (the repo layout puts the site there).
DEST = Path(os.environ.get("GLPAL_DEST") or REPO / "docs")

EXPECTED_ZIP_SHA = "031eceb2b3b2a9476a5589cd391dcad7afda2e888755c601697b71297f0409a1"
# Capacitor App plugin web shim. Lazily imported by the bundle, so it was missed
# by the initial resource sweep and is captured separately, outside the ZIP.
WEB_SHIM = REPO / "upstream" / "web-BkP7LE0t.js"
EXPECTED_WEB_SHA = "7e6a9a14841a8fcc021b3a24a0fd9c43033ff9f76acb20d41ab642cd7bfbe0d6"
EXPECTED_BUNDLE_SHA = "a561c9f0a86560313b7165758e131b3140807482ba140922035c810f0d7f5631"
EXPECTED_PATCHED_SHA = "dbea7baaff958b56a4567c1a984c9b7a46ef696b792412bd1279e7433f75236e"
# patch 7 (display-only date fix) runs on top of the six-fix bundle
EXPECTED_DATES_SHA = "13971fbc564d4b3df7c6317ad65843b64d1b5c58ea9fc1fcc07b6efcfd68e67f"
# patch 8 (rebrand to Titrate) runs on top of that
EXPECTED_BRAND_SHA = "4d5953e0277df472e98da30315afda51bee0bab43de9b2021844bf03a10e148a"
# patch 9 (goal-weight picker fix) runs on top of that
EXPECTED_GOAL_SHA = "cd67d85fc07934caf3c2e23395fc713660ddda0fe611cea244470029a3761aff"
# patch 10 (goal weight unit label) runs on top of that
EXPECTED_UNIT_SHA = "e1330709887aeb115ac65dc0023e9372e8c7056b1161d77a51a703d1773a66ab"
# patch 11 (weight chart y-axis bounds) runs on top of that
EXPECTED_CHART_SHA = "37638391810ef2babbee71c5482db5c6bc49fe8d3163b2a9a54d78326b4dfd69"
# patch 12 (weight chart period selector) runs on top of that
EXPECTED_PERIOD_SHA = "5797758f0e14262c54051165c93129eb91d9c5e2905716a0b07a08f95d1c9a76"
# patch 13 (current level marker on the dose chart) runs on top of that
EXPECTED_LEVEL_SHA = "0290848e7b5db004b190a76a8af3dc74b3b17ec093fa5ad6e544d7cef59d99c5"
# patch 14 (sample today at the current time) runs on top of that
EXPECTED_NOW_SHA = "1b5d6f0bb61a7f9308085186783727d71f9ce4ae441f1ecf0b728e24155b6a35"
# patch 15 (hide Peptides and Calculator) runs on top of that
EXPECTED_TRIM_SHA = "14e161b18f1950a00b03de32ef3427bc1352a0b18caefddef01952766d815e1a"
# patch 16 (Total Doses card reads totalDoses) runs on top of that
EXPECTED_TOTAL_SHA = "c12bae59191c5f5b86da0060a2719e890614b43bac5af918cdbcc4b7da5af780"
# patch 17 (merge dashboard cards, rename Daily Log) runs on top of that
EXPECTED_LAYOUT_SHA = "c388a97543015b78bbb3de446fee4e40aea0ef7898332ed2a6f79826fcd37e5a"
# patch 18 (final dashboard card set and order) runs on top of that
EXPECTED_CARDS_SHA = "46b1164aab5818c1f3dd8f7f8ba4db398205a1123429188f2eeceff14c7242e2"
# patch 19 (drop Best Week / Best Month) runs on top of that
EXPECTED_BEST_SHA = "ff23c8f4593df5cefd946aba41b7f013de7274d8e3aad40326c0f87befe1d786"
# patch 20 (Bateman-curve level model) runs on top of that
EXPECTED_BATEMAN_SHA = "78f6ca4ca7b000a6ebf44601a4d9caff1b4790852d38a1914fe58c7be043945d"
# patch 21 (year-qualified chart axis categories) runs on top of that
EXPECTED_AXISYEAR_SHA = "d02bc0329c5c0fd7d8629d26f3944bafdf349bbdf658013da4428dc4cdaf941a"
# patch 22 (doses placed at their recorded time) runs on top of that
EXPECTED_DOSETIME_SHA = "25c35ae27dbaacf6ba5573278fe454ad1ffe8a6c9e3e75b0044ee69ab4cf76e3"
# patch 23 (remove the unused Wye level calculation) runs on top of that
EXPECTED_WYELEVEL_SHA = "9a2e5b39cb4d253cdea5b8c66a985adff38154adaf8426dd68e62741b0449019"
# patch 24 (stub the never-captured MedicationProgressBar chunk) runs on top of that
EXPECTED_PROGRESSBAR_SHA = "cb28ba6620061907c58b525223183d4918a615a471049856e72e2680da9db723"
# patch 25 (remove the Load Sample Data button) runs on top of that
EXPECTED_NODEMO_SHA = "8334d584743780575f8f1ec04809f170feb4699f27a3df604c24a886809d22a7"
# patch 26 (hide medication storage) runs on top of that
EXPECTED_NOSTORAGE_SHA = "055531610e1c54a3488a0bfb9b1a181072fdc6972b78357b38449bd126ce5eda"
# patch 27 (hide dosing plans) runs on top of that
EXPECTED_NOPLANS_SHA = "13295d53d2b17ac6a543df812bfc5a7ea6358603f46df32f36afca79ed042371"
# patch 28 (button labels) runs on top of that
EXPECTED_LABELS_SHA = "535bdacccaed7c4d48b671990266bb6b7a5dd2667fd4f2bdd5068e9eb12f9352"
# patch 29 (dosage calculator) runs on top of that
EXPECTED_DOSECALC_SHA = "a9ba5fcf6250d8fab2b230eadfd0c54aed4f5507dc955de7d0769f8494453a4e"
# patch 30 (Avg Peak (14d) card) runs on top of that
EXPECTED_AVGPEAK_SHA = "49111672aaba7538524bff25b5fd9d243f2aa48f6895d2c94925c666228f69fd"
# patch 31 (calculator results always shown, above the input) runs on top of that
EXPECTED_CALCLAYOUT_SHA = "d24fc503a1d812934b081709608d56d30bbbb5e89d9ddf017910afeed2857c43"
# patch 32 (hide Total Doses) runs on top of that
EXPECTED_NOTOTAL_SHA = "1632b24bc59b99b6024c8ce648402540dc36c7160e06786db0814b2c8bbe3b37"
# patch 33 (log the calculated dose) runs on top of that
EXPECTED_LOGCALC_SHA = "9afc10138b8e6fe00e91c1c28f6b953fa8ee48f80eab440da088538a7a30c29e"
SHIP_SHA = EXPECTED_LOGCALC_SHA  # what actually goes into fork/

BRAND = "Titrate"
BRAND_LONG = "Titrate - GLP-1 Tracker"
BRAND_DESC = "Track GLP-1 doses, weight, and side effects. Private, offline, on your device."
BRAND_DIR = ROOT / "brand"  # generated by make_icons.py
ACCENT = "#D69A5A"          # muted orange, replaces #B19CD9
PALETTE = ROOT / "palette.json"

BUNDLE_REL = "assets/app/index-DwosoAbB.js"
CSS_REL = "assets/index-CDUEMmyD.css"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def die(msg: str):
    raise SystemExit("FAIL: " + msg)


def sub_once(text: str, pattern: str, repl: str, label: str, flags=0) -> str:
    new, n = re.subn(pattern, repl, text, flags=flags)
    if n != 1:
        die(f"{label}: expected 1 substitution, made {n}")
    return new


# ---------------------------------------------------------------- stage 1
def extract():
    if not ZIP.exists():
        die(f"{ZIP.name} not found. Move it here from your Downloads folder.")
    actual = sha256(ZIP)
    if actual != EXPECTED_ZIP_SHA:
        die("ZIP SHA-256 mismatch.\n"
            f"  expected {EXPECTED_ZIP_SHA}\n  actual   {actual}")
    if UPSTREAM.exists():
        shutil.rmtree(UPSTREAM)
    with zipfile.ZipFile(ZIP) as z:
        for name in z.namelist():
            if name.startswith("/") or ".." in name:
                die(f"unsafe zip entry: {name}")
        z.extractall(UPSTREAM)
    print(f"[1] extracted {ZIP.name}  sha256 ok")


# ---------------------------------------------------------------- stage 2
def patch():
    src = UPSTREAM / BUNDLE_REL
    actual = sha256(src)
    if actual != EXPECTED_BUNDLE_SHA:
        die("Upstream bundle changed since the 2026-08-13 audit.\n"
            f"  expected {EXPECTED_BUNDLE_SHA}\n  actual   {actual}\n"
            "  Re-audit before patching. Do not force this.")
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    plain = ARTIFACTS / "glpal-index.js"
    shutil.copy2(src, plain)

    out = ARTIFACTS / "glpal-index-editable.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch.py"), str(plain), str(out)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch.py failed:\n" + r.stdout + r.stderr)
    actual_out = sha256(out)
    if actual_out != EXPECTED_PATCHED_SHA:
        die(f"patched bundle sha mismatch: {actual_out}")
    print(f"[2] six-fix bundle  sha256 ok  ({out.stat().st_size} bytes)")

    dated = ARTIFACTS / "glpal-index-dates.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch7_dates.py"), str(out), str(dated)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch7_dates.py failed:\n" + r.stdout + r.stderr)
    if sha256(dated) != EXPECTED_DATES_SHA:
        die(f"date-patched bundle sha mismatch: {sha256(dated)}")
    print(f"[2b] patch 7 (dates)  sha256 ok  ({dated.stat().st_size} bytes)")

    branded = ARTIFACTS / "titrate-index.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch8_brand.py"), str(dated), str(branded)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch8_brand.py failed:\n" + r.stdout + r.stderr)
    if sha256(branded) != EXPECTED_BRAND_SHA:
        die(f"branded bundle sha mismatch: {sha256(branded)}")
    print(f"[2c] patch 8 (brand)  sha256 ok  ({branded.stat().st_size} bytes)")

    goal = ARTIFACTS / "titrate-index-goal.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch9_goalweight.py"), str(branded), str(goal)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch9_goalweight.py failed:\n" + r.stdout + r.stderr)
    if sha256(goal) != EXPECTED_GOAL_SHA:
        die(f"goal-weight-patched bundle sha mismatch: {sha256(goal)}")
    print(f"[2d] patch 9 (goal weight)  sha256 ok  ({goal.stat().st_size} bytes)")

    unit = ARTIFACTS / "titrate-index-unit.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch10_goalunit.py"), str(goal), str(unit)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch10_goalunit.py failed:\n" + r.stdout + r.stderr)
    if sha256(unit) != EXPECTED_UNIT_SHA:
        die(f"unit-patched bundle sha mismatch: {sha256(unit)}")
    print(f"[2e] patch 10 (goal unit)  sha256 ok  ({unit.stat().st_size} bytes)")

    chart = ARTIFACTS / "titrate-index-chart.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch11_charty.py"), str(unit), str(chart)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch11_charty.py failed:\n" + r.stdout + r.stderr)
    if sha256(chart) != EXPECTED_CHART_SHA:
        die(f"chart-patched bundle sha mismatch: {sha256(chart)}")
    print(f"[2f] patch 11 (chart axis)  sha256 ok  ({chart.stat().st_size} bytes)")

    period = ARTIFACTS / "titrate-index-period.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch12_chartperiod.py"), str(chart), str(period)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch12_chartperiod.py failed:\n" + r.stdout + r.stderr)
    if sha256(period) != EXPECTED_PERIOD_SHA:
        die(f"period-patched bundle sha mismatch: {sha256(period)}")
    print(f"[2g] patch 12 (chart period)  sha256 ok  ({period.stat().st_size} bytes)")

    level = ARTIFACTS / "titrate-index-level.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch13_currentlevel.py"), str(period), str(level)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch13_currentlevel.py failed:\n" + r.stdout + r.stderr)
    if sha256(level) != EXPECTED_LEVEL_SHA:
        die(f"level-patched bundle sha mismatch: {sha256(level)}")
    print(f"[2h] patch 13 (current level)  sha256 ok  ({level.stat().st_size} bytes)")

    now = ARTIFACTS / "titrate-index-now.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch14_samplenow.py"), str(level), str(now)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch14_samplenow.py failed:\n" + r.stdout + r.stderr)
    if sha256(now) != EXPECTED_NOW_SHA:
        die(f"now-patched bundle sha mismatch: {sha256(now)}")
    print(f"[2i] patch 14 (sample now)  sha256 ok  ({now.stat().st_size} bytes)")

    trim = ARTIFACTS / "titrate-index-trim.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch15_trim.py"), str(now), str(trim)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch15_trim.py failed:\n" + r.stdout + r.stderr)
    if sha256(trim) != EXPECTED_TRIM_SHA:
        die(f"trim-patched bundle sha mismatch: {sha256(trim)}")
    print(f"[2j] patch 15 (trim tabs)  sha256 ok  ({trim.stat().st_size} bytes)")

    total = ARTIFACTS / "titrate-index-total.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch16_totaldoses.py"), str(trim), str(total)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch16_totaldoses.py failed:\n" + r.stdout + r.stderr)
    if sha256(total) != EXPECTED_TOTAL_SHA:
        die(f"total-patched bundle sha mismatch: {sha256(total)}")
    print(f"[2k] patch 16 (total doses)  sha256 ok  ({total.stat().st_size} bytes)")

    layout = ARTIFACTS / "titrate-index-layout.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch17_layout.py"), str(total), str(layout)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch17_layout.py failed:\n" + r.stdout + r.stderr)
    if sha256(layout) != EXPECTED_LAYOUT_SHA:
        die(f"layout-patched bundle sha mismatch: {sha256(layout)}")
    print(f"[2l] patch 17 (layout)  sha256 ok  ({layout.stat().st_size} bytes)")

    cards = ARTIFACTS / "titrate-index-cards.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch18_cards.py"), str(layout), str(cards)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch18_cards.py failed:\n" + r.stdout + r.stderr)
    if sha256(cards) != EXPECTED_CARDS_SHA:
        die(f"cards-patched bundle sha mismatch: {sha256(cards)}")
    print(f"[2m] patch 18 (cards)  sha256 ok  ({cards.stat().st_size} bytes)")

    best = ARTIFACTS / "titrate-index-best.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch19_bestcards.py"), str(cards), str(best)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch19_bestcards.py failed:\n" + r.stdout + r.stderr)
    if sha256(best) != EXPECTED_BEST_SHA:
        die(f"best-patched bundle sha mismatch: {sha256(best)}")
    print(f"[2n] patch 19 (best cards)  sha256 ok  ({best.stat().st_size} bytes)")

    bateman = ARTIFACTS / "titrate-index-bateman.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch20_bateman.py"), str(best), str(bateman)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch20_bateman.py failed:\n" + r.stdout + r.stderr)
    if sha256(bateman) != EXPECTED_BATEMAN_SHA:
        die(f"bateman-patched bundle sha mismatch: {sha256(bateman)}")
    print(f"[2o] patch 20 (bateman level)  sha256 ok  ({bateman.stat().st_size} bytes)")

    axisyear = ARTIFACTS / "titrate-index-axisyear.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch21_axisyear.py"), str(bateman), str(axisyear)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch21_axisyear.py failed:\n" + r.stdout + r.stderr)
    if sha256(axisyear) != EXPECTED_AXISYEAR_SHA:
        die(f"axisyear-patched bundle sha mismatch: {sha256(axisyear)}")
    print(f"[2p] patch 21 (axis year)  sha256 ok  ({axisyear.stat().st_size} bytes)")

    dosetime = ARTIFACTS / "titrate-index-dosetime.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch22_dosetime.py"), str(axisyear), str(dosetime)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch22_dosetime.py failed:\n" + r.stdout + r.stderr)
    if sha256(dosetime) != EXPECTED_DOSETIME_SHA:
        die(f"dosetime-patched bundle sha mismatch: {sha256(dosetime)}")
    print(f"[2q] patch 22 (dose time)  sha256 ok  ({dosetime.stat().st_size} bytes)")

    wyelevel = ARTIFACTS / "titrate-index-wyelevel.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch23_wyelevel.py"), str(dosetime), str(wyelevel)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch23_wyelevel.py failed:\n" + r.stdout + r.stderr)
    if sha256(wyelevel) != EXPECTED_WYELEVEL_SHA:
        die(f"wyelevel-patched bundle sha mismatch: {sha256(wyelevel)}")
    print(f"[2r] patch 23 (Wye level removed)  sha256 ok  ({wyelevel.stat().st_size} bytes)")

    progressbar = ARTIFACTS / "titrate-index-progressbar.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch24_progressbar.py"), str(wyelevel), str(progressbar)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch24_progressbar.py failed:\n" + r.stdout + r.stderr)
    if sha256(progressbar) != EXPECTED_PROGRESSBAR_SHA:
        die(f"progressbar-patched bundle sha mismatch: {sha256(progressbar)}")
    print(f"[2s] patch 24 (progress bar stub)  sha256 ok  ({progressbar.stat().st_size} bytes)")

    nodemo = ARTIFACTS / "titrate-index-nodemo.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch25_nodemo.py"), str(progressbar), str(nodemo)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch25_nodemo.py failed:\n" + r.stdout + r.stderr)
    if sha256(nodemo) != EXPECTED_NODEMO_SHA:
        die(f"nodemo-patched bundle sha mismatch: {sha256(nodemo)}")
    print(f"[2t] patch 25 (no demo-data button)  sha256 ok  ({nodemo.stat().st_size} bytes)")

    nostorage = ARTIFACTS / "titrate-index-nostorage.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch26_nostorage.py"), str(nodemo), str(nostorage)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch26_nostorage.py failed:\n" + r.stdout + r.stderr)
    if sha256(nostorage) != EXPECTED_NOSTORAGE_SHA:
        die(f"nostorage-patched bundle sha mismatch: {sha256(nostorage)}")
    print(f"[2u] patch 26 (storage hidden)  sha256 ok  ({nostorage.stat().st_size} bytes)")

    noplans = ARTIFACTS / "titrate-index-noplans.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch27_noplans.py"), str(nostorage), str(noplans)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch27_noplans.py failed:\n" + r.stdout + r.stderr)
    if sha256(noplans) != EXPECTED_NOPLANS_SHA:
        die(f"noplans-patched bundle sha mismatch: {sha256(noplans)}")
    print(f"[2v] patch 27 (plans hidden)  sha256 ok  ({noplans.stat().st_size} bytes)")

    labels = ARTIFACTS / "titrate-index-labels.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch28_buttonlabels.py"), str(noplans), str(labels)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch28_buttonlabels.py failed:\n" + r.stdout + r.stderr)
    if sha256(labels) != EXPECTED_LABELS_SHA:
        die(f"labels-patched bundle sha mismatch: {sha256(labels)}")
    print(f"[2w] patch 28 (button labels)  sha256 ok  ({labels.stat().st_size} bytes)")

    dosecalc = ARTIFACTS / "titrate-index-dosecalc.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch29_dosecalc.py"), str(labels), str(dosecalc)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch29_dosecalc.py failed:\n" + r.stdout + r.stderr)
    if sha256(dosecalc) != EXPECTED_DOSECALC_SHA:
        die(f"dosecalc-patched bundle sha mismatch: {sha256(dosecalc)}")
    print(f"[2x] patch 29 (dosage calculator)  sha256 ok  ({dosecalc.stat().st_size} bytes)")

    avgpeak = ARTIFACTS / "titrate-index-avgpeak.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch30_avgpeak.py"), str(dosecalc), str(avgpeak)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch30_avgpeak.py failed:\n" + r.stdout + r.stderr)
    if sha256(avgpeak) != EXPECTED_AVGPEAK_SHA:
        die(f"avgpeak-patched bundle sha mismatch: {sha256(avgpeak)}")
    print(f"[2y] patch 30 (avg peak card)  sha256 ok  ({avgpeak.stat().st_size} bytes)")

    calclayout = ARTIFACTS / "titrate-index-calclayout.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch31_calclayout.py"), str(avgpeak), str(calclayout)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch31_calclayout.py failed:\n" + r.stdout + r.stderr)
    if sha256(calclayout) != EXPECTED_CALCLAYOUT_SHA:
        die(f"calclayout-patched bundle sha mismatch: {sha256(calclayout)}")
    print(f"[2z] patch 31 (calculator layout)  sha256 ok  ({calclayout.stat().st_size} bytes)")

    nototal = ARTIFACTS / "titrate-index-nototal.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch32_nototaldoses.py"), str(calclayout), str(nototal)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch32_nototaldoses.py failed:\n" + r.stdout + r.stderr)
    if sha256(nototal) != EXPECTED_NOTOTAL_SHA:
        die(f"nototal-patched bundle sha mismatch: {sha256(nototal)}")
    print(f"[2za] patch 32 (Total Doses hidden)  sha256 ok  ({nototal.stat().st_size} bytes)")

    logcalc = ARTIFACTS / "titrate-index-logcalc.js"
    r = subprocess.run([sys.executable, str(ROOT / "glpal_patch33_logcalc.py"), str(nototal), str(logcalc)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("glpal_patch33_logcalc.py failed:\n" + r.stdout + r.stderr)
    if sha256(logcalc) != EXPECTED_LOGCALC_SHA:
        die(f"logcalc-patched bundle sha mismatch: {sha256(logcalc)}")
    print(f"[2zb] patch 33 (log the calculated dose)  sha256 ok  ({logcalc.stat().st_size} bytes)")
    return logcalc


# ---------------------------------------------------------------- stage 3
def build_fork(patched: Path):
    if FORK.exists():
        shutil.rmtree(FORK)
    # _original-css2.txt is a capture-only artefact and is deliberately not copied
    shutil.copytree(UPSTREAM, FORK,
                    ignore=shutil.ignore_patterns("_original-css2.txt"))

    # patched bundle replaces upstream under the filename index.html expects
    shutil.copy2(patched, FORK / BUNDLE_REL)
    if sha256(FORK / BUNDLE_REL) != SHIP_SHA:
        die("fork bundle is not the expected shipping build")

    # lazily-imported Capacitor shim, captured separately
    if not WEB_SHIM.exists():
        die(f"{WEB_SHIM.name} missing; the app 404s without it")
    if sha256(WEB_SHIM) != EXPECTED_WEB_SHA:
        die(f"{WEB_SHIM.name} sha mismatch: {sha256(WEB_SHIM)}")
    shutil.copy2(WEB_SHIM, FORK / "assets" / WEB_SHIM.name)

    # ---- recolour: purple -> muted orange ----------------------------
    if not PALETTE.exists():
        die("palette.json missing. Run make_palette.py first.")
    r = subprocess.run([sys.executable, str(ROOT / "recolour.py"),
                        str(FORK / BUNDLE_REL), str(FORK / CSS_REL)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        die("recolour.py failed:\n" + r.stdout + r.stderr)
    print("[3a] recoloured\n" + "\n".join("     " + l for l in r.stdout.strip().splitlines()))

    # ---- brand icons -------------------------------------------------
    icons = ["favicon.ico", "logo192.png", "logo512.png"]
    missing = [i for i in icons if not (BRAND_DIR / i).exists()]
    if missing:
        die(f"brand assets missing: {missing}. Run make_icons.py first.")
    for i in icons:
        shutil.copy2(BRAND_DIR / i, FORK / i)

    # ---- index.html -------------------------------------------------
    html = (FORK / "index.html").read_text(encoding="utf-8")

    html = sub_once(html, r"<title>[^<]*</title>", f"<title>{BRAND_LONG}</title>", "title")
    html = sub_once(html, r'(<meta name="theme-color" content=")[^"]*(")',
                    r"\g<1>" + ACCENT + r"\g<2>", "theme colour")
    # keep the deployed site out of search indexes
    html = sub_once(html, r'(<meta name="viewport"[^>]*>)',
                    r'\1\n    <meta name="robots" content="noindex, nofollow, noarchive, nosnippet" />',
                    "noindex meta")
    html = sub_once(html, r'(<meta name="apple-mobile-web-app-title" content=")[^"]*(")',
                    r"\g<1>" + BRAND + r"\g<2>", "apple web app title")
    html = sub_once(html, r'(<meta\s*\n?\s*name="description"\s*\n?\s*content=")[^"]*(")',
                    r"\g<1>" + BRAND_DESC + r"\g<2>", "meta description")

    # remove Google Fonts preconnects + stylesheet (now self-hosted)
    html, n = re.subn(r'\s*<link rel="preconnect" href="https://fonts\.[^>]*>', "", html)
    if n != 2:
        die(f"expected 2 font preconnects, removed {n}")
    html = sub_once(html, r'\s*<link href="https://fonts\.googleapis\.com/css2[^>]*>', "",
                    "remove Google Fonts stylesheet")

    # root-relative -> relative so the package works under any base path
    for attr, val in [("href", "/favicon.ico"), ("href", "/logo192.png"),
                      ("href", "/manifest.json"), ("src", "/" + BUNDLE_REL),
                      ("href", "/" + CSS_REL)]:
        html = sub_once(html, re.escape(f'{attr}="{val}"'), f'{attr}="./{val.lstrip("/")}"',
                        f"relativise {val}")

    # self-hosted fonts + service worker registration
    html = sub_once(html, r'(\s*)<link rel="manifest"',
                    r'\1<link rel="stylesheet" href="./fonts.css" />\1<link rel="manifest"',
                    "insert fonts.css link")
    html = sub_once(html, r"\s*</body>", """
    <script>
      if ('serviceWorker' in navigator) {
        window.addEventListener('load', function () {
          navigator.serviceWorker.register('./sw.js', { scope: './' });
        });
      }
    </script>
  </body>""", "insert service worker registration")

    for bad in ("cloudflareinsights", "fonts.googleapis", "fonts.gstatic", 'href="/', 'src="/',
                "GLPal"):
        if bad in html:
            die(f"index.html still contains {bad!r}")
    (FORK / "index.html").write_text(html, encoding="utf-8", newline="\n")

    # ---- manifest.json ----------------------------------------------
    mf = json.loads((FORK / "manifest.json").read_text(encoding="utf-8"))
    mf["name"] = BRAND_LONG
    mf["short_name"] = BRAND
    mf["description"] = BRAND_DESC
    mf["theme_color"] = ACCENT
    mf["background_color"] = "#1A1815"
    mf["start_url"] = "./"
    mf["scope"] = "./"
    mf["id"] = "./"
    for icon in mf.get("icons", []):
        if not icon["src"].startswith("./"):
            icon["src"] = "./" + icon["src"].lstrip("/")
    (FORK / "manifest.json").write_text(json.dumps(mf, indent=2) + "\n", encoding="utf-8",
                                        newline="\n")

    # ---- service worker ---------------------------------------------
    precache = sorted(
        "./" + p.relative_to(FORK).as_posix()
        for p in FORK.rglob("*")
        if p.is_file() and p.name not in {"sw.js", ".nojekyll", "robots.txt"}
    )
    precache = ["./"] + precache
    fingerprint = hashlib.sha256(
        "".join(sorted(sha256(p) for p in FORK.rglob("*") if p.is_file())).encode()
    ).hexdigest()[:12]

    (FORK / "sw.js").write_text(SW_TEMPLATE.replace("__VERSION__", fingerprint)
                                .replace("__PRECACHE__", json.dumps(precache, indent=2)),
                                encoding="utf-8", newline="\n")

    (FORK / ".nojekyll").write_text("", encoding="utf-8", newline="\n")
    (FORK / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8",
                                     newline="\n")
    print(f"[3] fork assembled  {len(precache) - 1} precached files  cache v{fingerprint}")
    return precache, fingerprint


SW_TEMPLATE = """// Titrate - offline service worker
// Generated by build_fork.py. Cache-first for the app shell; the app itself
// stores all health data in IndexedDB and this worker never touches it.
const CACHE = 'titrate-__VERSION__';
const PRECACHE = __PRECACHE__;

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((c) => c.addAll(PRECACHE.map((u) => new Request(u, { cache: 'reload' }))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(names.filter((n) => n !== CACHE).map((n) => caches.delete(n))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;   // never proxy third-party requests

  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req).catch(() => caches.match('./index.html', { ignoreSearch: true })
        .then((r) => r || caches.match('./')))
    );
    return;
  }

  event.respondWith(
    caches.match(req, { ignoreSearch: true }).then((hit) => {
      if (hit) return hit;
      return fetch(req).then((res) => {
        if (res && res.ok && res.type === 'basic') {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy));
        }
        return res;
      });
    })
  );
});
"""


# ---------------------------------------------------------------- stage 4
def missing_dynamic_imports(fork: Path) -> list:
    """Dynamic import() targets in the shipped bundle that do not exist in fork.

    Lazily imported chunks are invisible to a resource sweep, and a missing one
    only fails when the code path that loads it runs - the never-captured
    MedicationProgressBar chunk crashed the Doses screen this way (patch 24).
    """
    bundle = fork / BUNDLE_REL
    text = bundle.read_text(encoding="utf-8", errors="replace")
    missing = []
    for ref in re.findall(r'import\("([^"]+)"\)', text):
        if ref.startswith((".", "/")) and not (bundle.parent / ref).resolve().exists():
            missing.append(ref)
    return missing


def verify(precache):
    problems = []
    for ref in missing_dynamic_imports(FORK):
        problems.append(f"bundle dynamically imports {ref}, which is not in the build")
    html = (FORK / "index.html").read_text(encoding="utf-8")
    css = (FORK / CSS_REL).read_text(encoding="utf-8", errors="replace")
    fonts = (FORK / "fonts.css").read_text(encoding="utf-8")

    for label, text in (("index.html", html), ("app css", css), ("fonts.css", fonts)):
        for bad in ("fonts.googleapis.com", "fonts.gstatic.com", "cloudflareinsights"):
            if bad in text:
                problems.append(f"{label} references {bad}")

    for ref in re.findall(r'(?:href|src)="\./([^"]+)"', html):
        if not (FORK / ref).exists():
            problems.append(f"index.html references missing {ref}")
    for ref in re.findall(r"url\(\./([^)]+)\)", fonts):
        if not (FORK / ref).exists():
            problems.append(f"fonts.css references missing {ref}")
    for entry in precache[1:]:
        if not (FORK / entry[2:]).exists():
            problems.append(f"sw precache references missing {entry}")

    if not (FORK / "sw.js").exists():
        problems.append("sw.js missing")

    # branding: nothing user-visible may still say GLPal. The database name
    # inside the bundle is the single deliberate exception.
    if "GLPal" in (FORK / "manifest.json").read_text(encoding="utf-8"):
        problems.append("manifest.json still says GLPal")
    if "GLPal" in html:
        problems.append("index.html still says GLPal")
    bundle_hits = (FORK / BUNDLE_REL).read_text(encoding="utf-8", errors="replace").count("GLPal")
    if bundle_hits != 1:
        problems.append(f"bundle has {bundle_hits} GLPal strings, expected 1 (the DB name)")
    for icon in ("favicon.ico", "logo192.png", "logo512.png"):
        if (FORK / icon).read_bytes() != (BRAND_DIR / icon).read_bytes():
            problems.append(f"{icon} is not the rebranded asset")

    # CHAIN.md and the identifier table are derived from this file and the
    # patch scripts. A patch stage added without regenerating them is a stale
    # build, the same as a bad SHA.
    import make_docs
    for name in make_docs.stale_chain_docs():
        problems.append(f"docs-internal/{name} is stale, run build/make_docs.py")

    print("\n[4] verification")
    if problems:
        for p in problems:
            print("    FAIL " + p)
        raise SystemExit(1)
    print("    ok  no external requests, no missing references, all precache entries exist,")
    print("        chain documents current, every dynamic import present")


# ---------------------------------------------------------------- stage 5
def mirror():
    """Copy the verified tree into the project folder (writes only, no unlinks)."""
    built = {p.relative_to(FORK).as_posix() for p in FORK.rglob("*") if p.is_file()}
    for rel in sorted(built):
        dst = DEST / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(FORK / rel, dst)

    stale = sorted(
        {p.relative_to(DEST).as_posix() for p in DEST.rglob("*") if p.is_file()} - built
    ) if DEST.exists() else []
    print(f"[5] mirrored {len(built)} files into {DEST.name}/")
    if stale:
        print("    WARNING: leftover files from an earlier build (delete manually):")
        for s in stale:
            print("      " + s)


if __name__ == "__main__":
    print(f"work dir: {WORK}")
    extract()
    patched = patch()
    precache, _ = build_fork(patched)
    verify(precache)
    mirror()
    total = sum(p.stat().st_size for p in FORK.rglob("*") if p.is_file())
    print(f"\nfork/ ready  {total:,} bytes")
