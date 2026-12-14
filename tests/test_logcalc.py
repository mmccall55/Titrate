#!/usr/bin/env python3
"""
"Log this dose" button in the dosage calculator (patch 33).

- sits between the results and the target box; disabled with no target and
  when no dose is needed, and the calculator never changes height
- with a usable dose it names that dose, and tapping it opens the Log Dose
  form with today's date, the calculator's medication and that dose; nothing
  is stored yet
- tapping the highlighted medication again keeps the calculated dose
- Cancel stores nothing and keeps the target; the ordinary Log Dose button
  then opens with the last-logged dose, not the calculated one
- submitting stores exactly one new record, leaves the others untouched, and
  clears the target
- a dose edited in the form is stored as edited
- a medication outside the picker keeps its exact name and half-life
- with no records the form opens on tirzepatide, as the calculator assumes
- when today already has a dose of that medication the button is disabled and
  says so; a recent dose on another day does not block it

Negative control: the patch-32 build has no button, so the checks fail there.
"""
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from testlib import serve, meds, Report  # noqa: E402
from test_dosecalc import open_doses  # noqa: E402

TIRZ = "Tirzepatide (Mounjaro/Zepbound)"
SEMA = "Semaglutide (Ozempic/Wegovy)"
BTN = "[data-glpal='log-calc']"
PICKED = """() => [...document.querySelectorAll('form button[type=button]')]
  .filter(b => /(^| )border-\\[#D69A5A\\]( |$)/.test(b.className)).map(b => b.innerText.trim())"""


def rec(days_ago, med=TIRZ, mg=5, hl=127):
    return {"date": (date.today() - timedelta(days=days_ago)).isoformat(), "time": "00:00",
            "medication": med, "dose": mg, "halfLifeHours": hl, "isManual": True}


def weekly(med=TIRZ, hl=127):
    return sorted((rec(7 * i, med, 5, hl) for i in range(1, 6)), key=lambda r: r["date"])


def target(pg, v):
    pg.fill("#glpalTarget", str(v))
    pg.wait_for_timeout(500)


def form(pg):
    f = pg.locator("form")
    return {"date": f.locator("input[type=text]").nth(0).input_value(),
            "custom": f.locator("input[type=text]").nth(1).input_value(),
            "dose": f.locator("input[step='0.01']").input_value(),
            "picked": pg.evaluate(PICKED)}


def submit(pg):
    pg.locator("form button[type=submit]").click()
    pg.wait_for_timeout(1000)


def main():
    srv = serve()
    rep = Report()
    today = date.today().isoformat()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()

            print("\nButton states")
            seed = weekly()
            ctx, pg = open_doses(b, seed, width=390)
            btn = pg.locator(BTN)
            if not rep.check("BTN", "button is in the calculator", btn.count() == 1):
                return 1 if not rep.summary() else 0
            order = pg.evaluate("""() => { const q=s=>document.querySelector(s), f=Node.DOCUMENT_POSITION_FOLLOWING,
              r=q("[data-glpal='dose-calc-results']"), b=q("[data-glpal='log-calc']"), i=q('#glpalTarget');
              return !!(r.compareDocumentPosition(b)&f) && !!(b.compareDocumentPosition(i)&f) }""")
            rep.check("BTN", "between the results and the target box", order)
            calc = pg.locator("[data-glpal='dose-calc']")
            h0 = calc.bounding_box()["height"]
            rep.check("BTN", "disabled with no target", btn.is_disabled() and btn.inner_text() == "Log this dose",
                      btn.inner_text())
            target(pg, 0.5)
            rep.check("BTN", "disabled when no dose is needed",
                      btn.is_disabled() and "No dose needed" in calc.inner_text())
            target(pg, 250)
            rep.check("BTN", "disabled when the dose is more than the form accepts", btn.is_disabled(),
                      calc.inner_text().split("\n")[1])
            target(pg, 8)
            shown = re.search(r"Dose\s*([\d.]+) mg", calc.inner_text()).group(1)
            rep.check("BTN", "names the calculated dose",
                      btn.is_enabled() and btn.inner_text() == f"Log this dose ({shown} mg)", btn.inner_text())
            h1 = calc.bounding_box()["height"]
            rep.check("BTN", "calculator height does not change", abs(h0 - h1) < 0.5, f"{h0} / {h1}")

            print("\nPrefilled form")
            btn.click()
            pg.wait_for_timeout(700)
            f = form(pg)
            rep.check("FORM", "today, calculator's medication and dose filled in",
                      f == {"date": today, "custom": "", "dose": shown, "picked": [TIRZ]}, str(f))
            rep.check("FORM", "nothing stored yet", len(meds(pg)[0]) == len(seed))
            pg.locator("form button", has_text="Tirzepatide").click()
            pg.wait_for_timeout(300)
            rep.check("FORM", "tapping the same medication keeps the dose", form(pg)["dose"] == shown,
                      form(pg)["dose"])
            pg.locator("form button", has_text="Cancel").click()
            pg.wait_for_timeout(700)
            rep.check("FORM", "Cancel stores nothing and keeps the target",
                      meds(pg)[0] == seed and pg.input_value("#glpalTarget") == "8")

            print("\nSaving")
            # browser clock, not Python's: Chromium's runs a second or two ahead of it here
            clock = "() => new Date().toTimeString().slice(0, 5)"
            times = [pg.evaluate(clock)]
            pg.locator(BTN).click()
            pg.wait_for_timeout(700)
            times.append(pg.evaluate(clock))
            submit(pg)
            after = meds(pg)[0]
            new = [r for r in after if r["date"] == today]
            rep.check("SAVE", "one new record; earlier ones untouched",
                      len(new) == 1 and [r for r in after if r["date"] != today] == seed, f"{len(after)} records")
            n = new[0] if new else {}
            rep.check("SAVE", "record has the medication, dose, half-life and manual flag",
                      (n.get("medication"), n.get("dose"), n.get("halfLifeHours"), n.get("isManual"))
                      == (TIRZ, float(shown), 127, True), str(n))
            rep.check("SAVE", "record time is when the form opened", n.get("time") in times, f"{n.get('time')} in {times}")
            rep.check("SAVE", "target cleared", pg.input_value("#glpalTarget") == "")
            rep.check("TODAY", "button now says a dose is already logged today",
                      pg.locator(BTN).is_disabled() and pg.locator(BTN).inner_text() == "Dose already logged today",
                      pg.locator(BTN).inner_text())
            target(pg, 30)
            rep.check("TODAY", "and stays disabled with a target", pg.locator(BTN).is_disabled())
            ctx.close()

            print("\nOrdinary Log Dose is unaffected")
            ctx, pg = open_doses(b, weekly())
            pg.evaluate("""m => { localStorage.setItem('glpal_last_medication','tirzepatide');
                                  localStorage.setItem('glpal_last_doses','{"tirzepatide":5}') }""", None)
            target(pg, 8)
            pg.locator(BTN).click()
            pg.wait_for_timeout(700)
            d1 = form(pg)["dose"]
            pg.locator("form button", has_text="Cancel").click()
            pg.wait_for_timeout(700)
            pg.get_by_role("button", name="Log Dose", exact=True).click()
            pg.wait_for_timeout(700)
            f = form(pg)
            rep.check("PLAIN", "opens with the last logged dose after a cancelled calculator form",
                      f["dose"] == "5" and d1 != "5" and f["picked"] == [TIRZ], f"calculator {d1}, plain {f}")
            submit(pg)
            rep.check("PLAIN", "ordinary save keeps the target", pg.input_value("#glpalTarget") == "8")
            ctx.close()

            print("\nEdited dose")
            ctx, pg = open_doses(b, weekly())
            target(pg, 8)
            pg.locator(BTN).click()
            pg.wait_for_timeout(700)
            pg.fill("form input[step='0.01']", "4.7")
            submit(pg)
            got = [r["dose"] for r in meds(pg)[0] if r["date"] == today]
            rep.check("EDIT", "the edited dose is stored", got == [4.7], str(got))
            ctx.close()

            print("\nOther medications")
            ctx, pg = open_doses(b, weekly("My Compound", 100))
            target(pg, 9)
            pg.locator(BTN).click()
            pg.wait_for_timeout(700)
            f = form(pg)
            submit(pg)
            got = [(r["medication"], r["halfLifeHours"], str(r["dose"])) for r in meds(pg)[0] if r["date"] == today]
            rep.check("MED", "a medication outside the picker keeps its name and half-life",
                      f["custom"] == "My Compound" and len(got) == 1 and got[0][:2] == ("My Compound", 100)
                      and float(got[0][2]) == float(f["dose"]), f"{f} -> {got}")
            ctx.close()

            ctx, pg = open_doses(b, [])
            target(pg, 5)
            pg.locator(BTN).click()
            pg.wait_for_timeout(700)
            f = form(pg)
            rep.check("MED", "no records: tirzepatide", f["picked"] == [TIRZ] and float(f["dose"]) == 5, str(f))
            ctx.close()

            ctx, pg = open_doses(b, weekly() + [rec(0, TIRZ, 5)])
            target(pg, 30)
            rep.check("TODAY", "an existing dose today blocks the button", pg.locator(BTN).is_disabled())
            ctx.close()
            ctx, pg = open_doses(b, weekly(SEMA, 168) + [rec(3, TIRZ, 5)])
            target(pg, 30)
            rep.check("TODAY", "a recent dose on another day does not", pg.locator(BTN).is_enabled())
            ctx.close()
            b.close()
    finally:
        srv.shutdown()
    return 0 if rep.summary() else 1


if __name__ == "__main__":
    sys.exit(main())
