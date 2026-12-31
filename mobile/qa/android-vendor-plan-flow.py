#!/usr/bin/env python3
"""M256–258. Read-only plans for a fresh localQa organization."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request

sys.dont_write_bytecode = True
spec = spec_from_file_location("contact_fixture", Path(__file__).with_name("android-vendor-offer-flow.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
runner, c, w, qa, require = fixture.runner, fixture.c, fixture.w, fixture.qa, fixture.require
HEIGHT, NAME = 1056, fixture.ORG
MENU, TEAM, FORM = "Meniu furnizor", "Echipa organizației", "Datele organizației"
CONTACT, WEBSITE = "Email de contact", "Site web"
SAVE, QUESTION = "Salvează modificările", "Actualizezi datele organizației?"
PLAN = "Abonamentul organizației"
EMAIL = "contact" + secrets.token_hex(5) + "@qa.test"
URL = "https://atelier.example.test"


def menu():
    return w.wait_page(MENU, "Furnizor · " + NAME, "Proprietar")


def exercise(owner):
    c.sign_in()
    workspace, _ = w.prepare(owner)
    identifier = fixture.organization(owner)
    base = fixture.vendor.BASE + "/" + identifier
    def subscription():
        return qa.api._request(owner, base + "/subscription")
    original = subscription()
    plans = qa.api._request(owner, "/vendor-subscription-plans")["items"]
    free, = [p for p in plans if p["key"] == "FREE"]
    require(original["planId"] == free["id"] and original["vendorOrganizationId"] == identifier
            and original["checkoutMode"] == "fake" and not original.get("lastCheckout")
            and any(price["amountMinor"] and price["provider"] == "fake" for price in free["prices"]),
            "Lipsește cazul de regresie al tarifului de produs.")
    c.step("M256 · revenire în organizația gratuită")
    fixture.restore()
    c.click("Mai mult")
    menu()
    c.capture("M256", HEIGHT)
    c.click(PLAN)
    w.wait_page("Abonament furnizor", NAME, "Date de facturare")
    c.capture("M258", HEIGHT)
    c.step("M258 · fără preț sau activare înainte de Starter")
    c.click("Vezi opțiunile")
    nodes = c.local.snapshot()
    texts = [n.get("text", "") for n in nodes if n.get("package") == c.local.PKG]
    first = texts.index("Gratuit", texts.index("Planuri disponibile"))
    end = texts.index("Starter", first)
    require("Planul tău actual" in texts[first:end] and not any(
        "RON" in t or "activarea" in t or "Alege planul" in t for t in texts[first:end]),
        "Tarif sau activare la gratuit.")
    c.capture("M258-plans", HEIGHT)
    c.controls("Simulează activarea")
    require(original == subscription(), "S-a modificat abonamentul.")
    c.back()
    menu()
    w.assert_empty(owner, workspace)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M256/M258 · Gratuit fără preț sau activare. Planurile plătite sunt separate.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL abonament furnizor", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
