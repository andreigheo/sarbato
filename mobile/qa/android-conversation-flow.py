#!/usr/bin/env python3
"""Conversation lifecycle, without sending messages or consuming AI quota."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
TITLE = "PlanificareLocala"
REVISED = "LogisticaLocala"


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"copilot.read","copilot.use"} <= grants, "Asistent neautorizat.")
    route = base + "/copilot/conversations"
    require(qa.api._request(owner, route)["items"] == [], "Contul conține conversații.")
    w.restore()
    w.enter_more()
    c.step("mesaje și conversație fără trimitere")
    c.click("Asistent")
    w.wait_page("Asistent","Nu ai încă nicio conversație.")
    c.fill("Subiectul conversației", TITLE)
    c.click("Începe o conversație")
    w.wait_page(TITLE,c.TITLE,"Trimite mesajul")
    c.capture("conversation")
    first, = qa.api._request(owner, route)["items"]
    require(first["title"] == TITLE and first["status"] == "active","Crearea nu a fost confirmată.")
    resource = route + "/" + first["id"]
    c.step("redenumire și recitire")
    c.click("Redenumește conversația")
    c.screen("Redenumește conversația")
    field = c.controls("Subiect",editor=True)
    require(field.get("text") == TITLE,"Titlu inițial greșit.")
    c.rotation.tap(field)
    c.local.shell("input","keyevent","KEYCODE_MOVE_END",*(["KEYCODE_DEL"] * len(TITLE)))
    c.fill("Subiect",REVISED)
    c.click("Salvează")
    w.wait_page(REVISED, c.TITLE)
    updated = qa.api._request(owner, resource)
    require(updated["title"] == REVISED and updated["version"] == first["version"] + 1
            and not updated["messages"] and not updated["proposals"],"Redenumirea a produs efecte neașteptate.")
    w.restore()
    w.enter_more()
    c.click("Asistent")
    c.click(REVISED)
    w.wait_page(REVISED,c.TITLE)
    c.step("anulare și confirmare arhivare")
    c.click("Arhivează conversația")
    c.dialog_button("Anulează")
    require(qa.api._request(owner, resource) == updated,"Anularea a schimbat conversația.")
    c.click("Arhivează conversația")
    c.dialog_button("Arhivează")
    w.wait_page("Asistent","Nu ai încă nicio conversație.")
    restored = qa.api._request(owner, resource)
    require(restored["status"] == "archived" and restored["version"] == updated["version"] + 1
            and not restored["messages"] and not restored["proposals"],"Arhivarea nu a fost confirmată.")
    w.assert_empty(owner,base)
    c.back()
    w.more()
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise)
        print("PASS conversație, redenumire, repornire și arhivare fără mesaje.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL conversație", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
