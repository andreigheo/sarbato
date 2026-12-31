#!/usr/bin/env python3
"""M235–237. Read-only Studio access, synthetic plan change without checkout."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from uuid import uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("creative_fixture", Path(__file__).with_name("android-preflight-flow.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
model = fixture.model
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
HEIGHT = 1054
WORKSHOP, MANUAL = "Atelier de invitații", "Continuă manual"
DISABLED = "Generarea grafică nu este disponibilă, inclusiv în pachetul Pro. Nu se consumă credite."
def billing(owner, base):
    account = qa.api._request(owner, base + "/billing")
    require(account["provider"] == "disabled" and not account["checkoutAvailable"] and not account["transactions"]
            and account["subscription"]["plan"] == "FREE" and any(p["key"] == "PRO" for p in account["plans"]),
            "Pachet sau facturare în afara profilului local.")
    return {key: account[key] for key in ("subscription", "transactions", "messageCredits")}


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner, dated=True)
    before = billing(owner, base)
    if sys.argv[2:] == ["active"]:
        payload = dict(slug="qa-pro-" + uuid4().hex, accessPolicy="TOKEN_ONLY", defaultLanguage="ro",
                       availableLanguages=["ro"], settings=dict(template="nocturne"),
                       document=dict(sections=[dict(id="hero", type="hero", title="Copertă", visible=True,
                                                    content=dict(names=c.TITLE, subtitle="Program privat"))]))
        qa.api._request(owner, base + model.SITE + "/draft", method="PUT", body=payload, csrf=qa.workspace.csrf(owner))
        initial = model.draft(owner, base, 1)
        require(initial["draft"]["document"] == payload["document"] and billing(owner, base) == before,
                "Schiță sau plan inițial diferit.")
    else:
        model.enter_studio()
        model.catalog("Nocturne", "nocturne")
        c.click("Folosește acest model")
        c.screen("Modificări nesalvate")
        c.click("Salvează schița")
        c.screen("Schiță salvată")
        initial = model.draft(owner, base, 1)
        c.step("M235 · atelier pe plan gratuit")
        c.click(WORKSHOP)
        w.wait_page(WORKSHOP, DISABLED, MANUAL)
        c.controls("Vezi pachetul Pro")
        c.capture("M235", HEIGHT)
        c.click("Vezi pachetul Pro")
        nodes = w.wait_page("Pachet Pro", c.TITLE)
        c.capture("M236", HEIGHT)
        c.inspect_controls(("Generarea grafică nu este disponibilă în acest atelier.",
                            "Vezi prețul și opțiunile", "Înapoi în editor"), nodes)
        c.click("Înapoi în editor")
        c.screen("Schiță salvată")
        require(billing(owner, base) == before and model.draft(owner, base, 1) == initial, "Modificare la renunțare.")
    c.step("M237 · permisiuni actualizate după repornire pe Pro sintetic")
    runner.test_plan(owner, base, "PRO")
    model.enter_studio()
    c.screen("Schiță salvată")
    c.click(WORKSHOP)
    w.wait_page(WORKSHOP, DISABLED, MANUAL)
    c.click("Pro este activ · vezi beneficiile")
    nodes = w.wait_page("Pachet Pro", c.TITLE, "Pro este activ")
    c.capture("M237", HEIGHT)
    c.inspect_controls(("Generarea grafică nu este disponibilă în acest atelier.",
                        "Deschide abonamentul", "Înapoi în editor"), nodes)
    c.click("Înapoi în editor")
    c.screen("Schiță salvată")
    c.capture("M237-restored", HEIGHT)
    checked = qa.api._request(owner, base + "/billing")
    require(checked["subscription"]["plan"] == "PRO" and not checked["transactions"]
            and not checked["checkoutAvailable"] and model.draft(owner, base, 1) == initial,
            "Tranzacție sau modificare de schiță.")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M237 · revenire în editor pe Pro fără checkout" if sys.argv[2:] == ["active"] else
              "PASS M235–237 · revenire în editor pe Gratuit și Pro, fără checkout")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL abonament Studio", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
