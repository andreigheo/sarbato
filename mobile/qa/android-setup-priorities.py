#!/usr/bin/env python3
"""Check M012 from an existing draft. Never complete the event."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("preferences", Path(__file__).with_name("android-setup-preferences.py"))
p = module_from_spec(spec)
spec.loader.exec_module(p)
c, qa, w, require = p.c, p.qa, p.w, p.require
spec = spec_from_file_location("setup_budget", Path(__file__).with_name("android-setup-budget.py"))
setup_budget = module_from_spec(spec)
spec.loader.exec_module(setup_budget)
PICKS = ("Locația", "Mâncarea", "Muzica", "Fotografia")


def budget():
    p.resume.restore_setup(p.RESUME)
    c.click(p.RESUME)
    p.page(False)
    c.back()
    nodes = c.screen("Bugetul și stilul")
    field, = c.rotation.fields(nodes)
    require(field.get("text") == "50.000" and any(n.get("content-desc") == "Monedă · RON" for n in nodes),
            "Estimarea nu a fost încărcată.")
    more, = [n for n in nodes if n.get("text") == "Mai multe opțiuni"]
    next_button, = [n for n in nodes if n.get("text") == "Continuă"]
    x, y, end, bottom = map(int,re.findall(r"-?\d+",next_button.get("bounds")))
    require(bottom <= 1025 and bottom-y >= 60 and end-x >= 400, "Continuă nu încape pe ecran.")
    c.note("cta", width=end-x, height=bottom-y, bottom=bottom)
    return more


def priority(label, checked, enabled=True):
    # All four choices fit in the last viewport, including disabled rows.
    nodes = [n for n in c.local.snapshot() if n.get("package")==c.local.PKG]
    node, = [n for n in nodes if n.get("text")==label]
    x,y = c.intents.center(node)
    require(0 < x < 500 and 55 < y < 1000, "Prioritate în afara ecranului.")
    require(node.get("class") == "android.widget.CheckBox" and
            node.get("checked") == str(checked).lower() and node.get("enabled") == str(enabled).lower(),
            "Selecția priorităților este inconsistentă.")
    return node


def exercise(owner):
    c.step("M012 · redeschidere din preferințe")
    c.sign_in()
    base, initial = p.prepare(owner)
    more = budget()
    c.capture("M012",p.HEIGHT)
    c.rotation.tap(more)
    c.step("M012 · limita de trei și înlocuirea unei priorități")
    setup_budget.check_budget_label(c, "Alte stiluri")
    c.local.shell("input","swipe","482","898","482","130","180")
    c.controls("Locația")
    for item in PICKS[:3]:
        c.rotation.tap(priority(item,False))
    priority(PICKS[3],False,False)
    c.capture("M012-limit",p.HEIGHT)
    c.rotation.tap(priority(PICKS[1],True))
    c.rotation.tap(priority(PICKS[3],False))
    priority(PICKS[1],False,False)
    require(qa.api._request(owner,base+"/onboarding") == initial,"Salvare prematură.")
    for _ in range(10):
        nodes = c.local.snapshot()
        collapse = c.visible_control(nodes,"Mai puține opțiuni")
        if collapse is not None:
            c.rotation.tap(collapse)
            break
        c.local.shell("input","swipe","482","260","482","860","530")
    else:
        raise AssertionError("Controlul de restrângere lipsește.")
    c.screen("Bugetul și stilul")
    p.resume.save_exit()
    c.controls(p.RESUME)
    saved = qa.api._request(owner,base+"/onboarding")
    require(saved["version"] == initial["version"]+1 and saved["budget"] == dict(initial["budget"],
            priorities=[PICKS[0],PICKS[2],PICKS[3]]) and saved["style"] == initial["style"],
            "Preferințe modificate la salvare.")
    c.step("M012 · persistență și absența cheltuielilor")
    c.rotation.tap(budget())
    setup_budget.check_budget_label(c, "Alte stiluri")
    c.local.shell("input","swipe","482","898","482","130","180")
    c.controls("Locația")
    for i, item in enumerate(PICKS):
        priority(item,i!=1,i!=1)
    c.capture("M012-restored",p.HEIGHT)
    require(qa.api._request(owner,base+"/onboarding")==saved and
            not qa.api._request(owner,base+"/expenses")["items"] and
            qa.api._request(owner,base+"/budget")["plan"] is None,"Date modificate după reluare.")
    p.resume.restore_setup(p.RESUME)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele",c.TITLE)
    c.click("Deconectare")
    p.runner.login.welcome()
    p.runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700,parents=True,exist_ok=False)
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(143))
    try:
        p.runner.run(exercise,p.HEIGHT)
        print("PASS M012 · trei priorități după înlocuire și reluare, fără cheltuieli.")
    except (Exception,SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure",error=type(exc).__name__,lines=frames)
        print("FAIL M012",c.stage,type(exc).__name__,frames)
        sys.exit(1)
    finally:
        (c.target/"audit.json").write_text(json.dumps(c.diagnostics,indent=2))
