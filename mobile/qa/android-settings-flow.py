#!/usr/bin/env python3
"""Fresh local account only. No exports, purchases, session termination or deletion requests."""
import json
from pathlib import Path
import signal
import sys
import traceback
from importlib.util import module_from_spec, spec_from_file_location

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
HEIGHT = 1054 if sys.argv[2:] == ["privacy"] else 1055


def settings():
    w.wait_page("Setări și cont", "Profil", "Preferințe")


def open_settings():
    w.restore()
    w.enter_more()
    c.click("Setări și cont")
    settings()


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    open_settings()
    if HEIGHT == 1054:
        c.step("profil și aspect")
        c.click("Profil")
        nodes = w.wait_page("Profil", "Prenume", "Nume")
        require([node.get("text") for node in c.rotation.fields(nodes)] == ["Test", "Mobil"], "Profil neașteptat.")
        c.capture("M229", HEIGHT)
        c.back()
        settings()
        c.click("Preferințe")
        w.wait_page("Preferințe", "Tema contului", "Fus orar")
        c.capture("M230", HEIGHT)
        c.back()
        settings()
        c.step("sesiuni și date personale")
        c.click("Sesiuni active")
        w.wait_page("Sesiuni active", "Acest dispozitiv")
        c.capture("M232", HEIGHT)
        c.back()
        settings()
        c.click("Date personale")
        w.wait_page("Date personale", "Consimțăminte")
        c.capture("M233", HEIGHT)
        before = qa.api._request(owner, "/me/privacy")
        c.click("Solicită exportul datelor")
        c.dialog_button("Anulează")
        c.click("Solicită ștergerea contului")
        w.wait_page("Cerere de ștergere", "Motiv")
        c.capture("M234", HEIGHT)
        c.back()
        w.wait_page("Date personale", "Consimțăminte")
        after = qa.api._request(owner, "/me/privacy")
        require(all(after[k] == before[k] for k in ("requests", "deletions")), "Cerere neașteptată.")
        c.back()
        settings()
    else:
        c.step("preferințe de notificare reversibile")
        c.capture("M109")
        endpoint = "/me/notification-preferences"
        original = qa.api._request(owner, endpoint)
        for enabled in (not original["productPush"], original["productPush"]):
            c.click("Notificări și ore de liniște")
            w.wait_page("Notificări", "Cum te anunțăm")
            switch = c.controls("Pe telefon")
            require(switch.get("checked") == str(not enabled).lower(), "Preferința curentă diferă.")
            c.rotation.tap(switch)
            c.capture("M110" if enabled != original["productPush"] else "restored-push")
            c.click("Salvează preferințele")
            w.wait_page("Notificări", "Cum te anunțăm")
            saved = qa.api._request(owner, endpoint)
            require(saved["productPush"] is enabled and all(saved[k] == original[k] for k in original
                    if k.endswith("Email") or k.startswith("quietHours")), "Preferințele au fost alterate.")
            open_settings()
        c.step("citire abonament fără checkout")
        require("workspace.billing.read" in grants, "Acces indisponibil.")
        c.click("Abonament")
        w.wait_page("Abonamentul evenimentului", c.TITLE, prefix="Pachetul actual · ")
        c.capture("M111")
        require(qa.api._request(owner, base + "/billing")["subscription"]["plan"] == "FREE",
                "Planul inițial diferă.")
        c.back()
        settings()
    w.assert_empty(owner, base)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS setări, verificare privată", HEIGHT)
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL setări", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
