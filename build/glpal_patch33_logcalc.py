#!/usr/bin/env python3
"""
Patch 33 - "Log this dose" button in the dosage calculator.

Symptom
    The calculator (patches 29, 31) works out a dose but there is no way to
    log it. Marc has to open Log Dose, pick the medication and retype the
    dose.

Cause
    __glpalDoseCalc only renders text. The Log Dose form (`Dye`) always opens
    with the last-used medication and that medication's last dose, and takes
    no starting values.

Fix
    - A button between the calculator results and the target box. With a usable
      dose it reads "Log this dose (4.74 mg)" and opens the existing Log Dose
      form with today's date, the calculator's medication and the dose to 2
      decimals filled in, all still editable. Nothing is stored until the form
      is submitted.
    - It is always rendered, so the layout never changes height. It is
      disabled with no target, when no dose is needed, or when the dose is
      outside what the form accepts (it ignores 0 and 100 or more).
    - It is disabled and reads "Dose already logged today" when today already
      has a record for that medication. The store key is [date+medication], so
      a second record would replace the first, whose dose the calculator has
      already counted in the current level.
    - The medication is the one __glpalCalc assumes: that of the most recent
      record, or tirzepatide (its 127 h fallback) with no records. A
      medication that is not in the picker goes into the custom fields with
      its stored half-life.
    - Submitting the form from this button clears the target; cancelling keeps
      it.
    `Dye` gains a `prefill` prop. It is keyed on the prefill, so each opening
    from the calculator starts clean and a cancelled prefill cannot leak into
    the next ordinary Log Dose.

What this deliberately does NOT change
    - __glpalCalc, v1, the stored record shape, or how a dose is saved
    - the ordinary Log Dose button: same form, same starting values, and it
      still replaces an existing record for the same date and medication

Usage
    python glpal_patch33_logcalc.py IN.js OUT.js
"""

from pathlib import Path
import hashlib
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from glpal_patch31_calclayout import NEW as P31_CALC  # noqa: E402

EXPECTED_INPUT_SHA256 = "1632b24bc59b99b6024c8ce648402540dc36c7160e06786db0814b2c8bbe3b37"
EXPECTED_OUTPUT_SHA256 = "9afc10138b8e6fe00e91c1c28f6b953fa8ee48f80eab440da088538a7a30c29e"

# --- calculator component -------------------------------------------------
CALC_VARS = 'nd=!!(R&&R.none),'
CALC_VARS_NEW = (
    CALC_VARS +
    'md=r.length?r[r.length-1].medication:"Tirzepatide (Mounjaro/Zepbound)",'
    'dn=r.some(e=>e.date===Ht.todayString()&&e.medication===md),'
    'ds=R&&!R.none?R.dose.toFixed(2):"0",ok=!dn&&+ds>0&&+ds<100,'
)
CALC_INPUT = 'S.jsx("label",{htmlFor:"glpalTarget",'
CALC_BUTTON = (
    'S.jsx("button",{type:"button","data-glpal":"log-calc",disabled:!ok,'
    'onClick:()=>p.onLog({medication:md,halfLife:r.find(e=>e.medication===md)?.halfLifeHours||168,dose:ds,k:Date.now()}),'
    'className:`w-full py-2 mb-3 rounded-lg border text-sm font-medium transition-all ${ok?'
    '"border-[#B19CD9] "+(dk?"text-white":"text-gray-700"):'
    '"cursor-not-allowed "+(dk?"border-[#B19CD9]/20 text-gray-400":"border-gray-300 text-gray-500")}`,'
    'children:dn?"Dose already logged today":ok?`Log this dose (${ds} mg)`:"Log this dose"}),'
)


def once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError(f"anchor {old[:60]!r} found {text.count(old)} times, expected 1")
    return text.replace(old, new, 1)


CALC_NEW = once(once(P31_CALC, CALC_VARS, CALC_VARS_NEW), CALC_INPUT, CALC_BUTTON + CALC_INPUT)

# --- Log Dose form (Dye) and Doses screen (qye) ---------------------------
MATCH = '__pf&&ha.find(J=>J.id===%s)?.name===__pf.medication'
EDITS = [
    (P31_CALC, CALC_NEW),
    # form: accept a prefill
    ('Dye=({isOpen:r,onClose:t,onAddMedication:e,', 'Dye=({prefill:__pf,isOpen:r,onClose:t,onAddMedication:e,'),
    # form: starting medication when opened
    ('const K=_W();K&&c(K)}},[r])',
     'if(__pf){const K=ha.find(J=>J.name===__pf.medication);K?c(K.id):(h(__pf.medication),g(String(__pf.halfLife)),x(__pf.dose))}'
     'else{const K=_W();K&&c(K)}}},[r])'),
    # form: starting dose, and the dose restored when that medication is tapped again
    ('if(u){const Y=rC();if(Y[u])x(Y[u].toString());',
     'if(u){const Y=rC();if(' + MATCH % 'u' + ')x(__pf.dose);else if(Y[u])x(Y[u].toString());'),
    ('ee=Y=>{c(Y),h(""),g("");const K=rC();if(K[Y])x(K[Y].toString());',
     'ee=Y=>{c(Y),h(""),g("");const K=rC();if(' + MATCH % 'Y' + ')x(__pf.dose);else if(K[Y])x(K[Y].toString());'),
    # screen: prefill state, and a counter that remounts (clears) the calculator
    ('R=Q.useMemo(()=>new Set(h),[h]),[G,j]=Q.useState(!1),',
     '[__pf,__setPf]=Q.useState(null),[__cl,__setCl]=Q.useState(0),'
     'R=Q.useMemo(()=>new Set(h),[h]),[G,j]=Q.useState(!1),'),
    ('S.jsx(Xx,{onClick:()=>l("medication"),fullWidth:!0,children:"Log Dose"})',
     'S.jsx(Xx,{onClick:()=>{__setPf(null),l("medication")},fullWidth:!0,children:"Log Dose"})'),
    ('S.jsx(__glpalDoseCalc,{entries:r,now:ie,labelClass:Qe.label})',
     'S.jsx(__glpalDoseCalc,{entries:r,now:ie,labelClass:Qe.label,onLog:J=>{__setPf(J),l("medication")}},"calc"+__cl)'),
    ('S.jsx(Dye,{isOpen:s==="medication",onClose:u,onAddMedication:t,useWheelForDate:o,useWheelForNumbers:i})',
     'S.jsx(Dye,{prefill:__pf,isOpen:s==="medication",onClose:u,onAddMedication:(...J)=>{t(...J),__pf&&__setCl(__cl+1)},'
     'useWheelForDate:o,useWheelForNumbers:i},__pf?"calc"+__pf.k:"manual")'),
]

# Untouched: the model, the calculation and the save path.
KEEP = ['function __glpalCalc(', 'v1=(r,t,e)=>', 'Gf=async r=>{const t=await Es(),e={...r,isManual:!0}',
        'e(K,Z,b,U,D),c(""),h(""),g(""),x(""),t())']


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python glpal_patch33_logcalc.py INPUT_JS OUTPUT_JS")
    src, out_path = Path(sys.argv[1]), Path(sys.argv[2])
    raw = src.read_bytes()
    actual_in = sha256_bytes(raw)
    if actual_in != EXPECTED_INPUT_SHA256:
        raise RuntimeError("Input is not the verified patch-32 bundle.\n"
                           f"Expected: {EXPECTED_INPUT_SHA256}\n  Actual: {actual_in}")
    text = raw.decode("utf-8")
    for name in ("__pf", "__setPf", "__cl,", "__setCl", '"log-calc"'):
        if name in text:
            raise RuntimeError(f"{name} already present in input")
    for k in KEEP:
        if text.count(k) != 1:
            raise RuntimeError(f"expected exactly one {k!r} in input")
    for old, new in EDITS:
        text = once(text, old, new)
    for k in KEEP:
        if text.count(k) != 1:
            raise RuntimeError(f"{k!r} changed")
    if text.count("S.jsx(Dye,") != 1 or text.count("S.jsx(__glpalDoseCalc,") != 1:
        raise RuntimeError("form or calculator not rendered exactly once")

    data = text.encode("utf-8")
    actual_out = sha256_bytes(data)
    if EXPECTED_OUTPUT_SHA256 and actual_out != EXPECTED_OUTPUT_SHA256:
        raise RuntimeError(f"output sha mismatch\nExpected: {EXPECTED_OUTPUT_SHA256}\n  Actual: {actual_out}")
    out_path.write_bytes(data)
    print(f"Wrote {out_path}")
    print("calculated dose can be logged from the calculator")
    print(f"SHA-256: {actual_out}")


if __name__ == "__main__":
    main()
