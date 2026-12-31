#!/usr/bin/env python3
"""M013 · private wedding draft. Do not complete setup or request generation."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_profiles import _layout as display
spec = spec_from_file_location("resume", Path(__file__).with_name("android-resume-flow.py"))
resume = module_from_spec(spec)
spec.loader.exec_module(resume)
runner, c, w, qa, require = resume.runner, resume.c, resume.w, resume.qa, resume.require
HEIGHT = 1055
PAGE, RESUME = "Ce ați rezolvat?", "Reia de la preferințe"
VERIFY, SUMMARY = "Verifică detaliile", "Detaliile nunții"
GROUP = "Progres și preferințe"
FIRST = ("couple", "dateEvents", "location", "guests", "budget", "style")
CHECKS = ("Locație rezervată", "Fotograf ales", "Muzică aleasă", "Lista începută")
PREFERENCES = (("Notificări", "Săptămânal", "Zilnic"), ("Asistent AI", "La cerere", "Echilibrat"),
               ("Prioritate", "Bugetul", "Furnizorii"))
TIME = ("Timp pe săptămână", "3–5 ore", "Peste 5 ore")
HELPERS, ANSWER = "Cine te ajută?", "FamiliaTest"


def prepare(owner):
    require(qa.api._request(owner, "/workspaces") == [], "Cont inițial diferit.")

    def write(path, data, version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if version is None:
            headers["Idempotency-Key"] = str(uuid4())
        else:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + path, method="POST" if version is None else "PATCH",
                      headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as response:
            require(response.status in (200, 201), "Pregătire API eșuată.")
            return json.load(response)["data"]

    event = write("/workspaces", dict(title=c.TITLE, eventType="wedding", partnerOneName="AnaTest",
                                       partnerTwoName="IonTest", timezone="Europe/Bucharest"))
    base = "/workspaces/" + str(UUID(event["id"]))
    require(event["title"] == c.TITLE and event["eventType"] == "wedding" and event["role"] == "couple_owner",
            "Eveniment greșit.")
    if re.fullmatch(r"/tmp/sarbato-registration-[A-Za-z0-9]{6}/[a-z0-9-]+", str(c.target)):
        with c.target.with_suffix(".event").open("x", encoding="utf-8") as marker:
            marker.write(c.TITLE + "\n")
    route = base + "/onboarding"
    draft = qa.api._request(owner, route)
    data = {key: {"confirmed": True} for key in FIRST}
    data["couple"].update(title=c.TITLE, eventType="wedding", partnerOne="AnaTest", partnerTwo="IonTest")
    data["dateEvents"].update(civil=False, religious=False, reception=True, flexibleDate=True,
                              extraEvents=[], date="")
    data["location"].update(country="România", city="Brașov", venueSelected=False)
    data["guests"].update(guestCount="86")
    data["budget"].update(currency="RON", budget="50000")
    data["style"].update(styles=["garden", "traditional"])
    data["currentStep"] = 7
    saved = write(route, data, draft["version"])
    require(saved == qa.api._request(owner, route) and saved["workspaceId"] == event["id"]
            and saved["status"] == "draft" and all(saved[k] == v for k, v in data.items())
            and not saved["existingProgress"].get("confirmed") and not saved["planningPreferences"].get("confirmed"),
            "Pregătire incompletă după primele șase secțiuni.")
    return base, saved


def check_box(node, checked):
    require(node.get("class") == "android.widget.CheckBox" and node.get("checked") == str(checked).lower()
            and all(node.get(k) == "true" for k in ("enabled", "checkable", "focusable", "clickable")),
            "Bifă absentă, inaccesibilă sau în altă stare.")
    return node


def choice(label, value, nodes=None):
    def description(n):
        return " ".join(n.get("content-desc", "").split())

    if nodes is None:
        # A labelled LinearLayout can expose the whole row instead of its two text children.
        for direction in (1, -1):
            for _ in range(6):
                nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
                found = [n for n in nodes if description(n).startswith(label + " · ")]
                if found and 60 <= c.intents.center(found[0])[1] <= HEIGHT - 70:
                    break
                start, end = ("800", "480") if direction > 0 else ("480", "800")
                c.local.shell("input", "swipe", "482", start, "482", end, "650")
            else:
                continue
            break
        else:
            raise AssertionError("Preferința nu este accesibilă în pagină.")
    row, = [n for n in nodes if description(n) == label + " · " + value]
    require(all(row.get(k) == "true" for k in ("enabled", "clickable", "focusable")),
            "Preferință inaccesibilă.")
    return row


def page(started, updated=False):
    nodes = c.screen(PAGE)
    require({"Nuntă", "Pasul 4 din 4", "Preferințe"} <= {n.get("text") for n in nodes},
            "Pas sau tip greșit.")
    checks = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    require(tuple(n.get("text") for n in checks) == CHECKS, "Progres incomplet sau secțiune deja extinsă.")
    for i, node in enumerate(checks):
        check_box(node, started and i == 3)
    for label, before, after in PREFERENCES:
        choice(label, after if updated else before, nodes)
    return nodes


def select(option, nodes=None, cancel=False):
    label, before, after = option
    c.rotation.tap(choice(label, before, nodes))
    dialog = c.screen(label)
    box, = [n for n in dialog if n.get("class") == "android.widget.ListView"]
    rows = [n for n in box.iter("node") if n.get("class") == "android.widget.CheckedTextView"]
    require([n.get("text") for n in rows if n.get("checked") == "true"] == [before],
            "Valoare inițială greșită în dialog.")
    row, = [n for n in rows if n.get("text") == after]
    if cancel:
        c.back()
    else:
        c.rotation.tap(row)
    return [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]


def details(edit):
    c.click("Alte detalii")
    catering = check_box(c.controls("Catering ales"), not edit)
    if edit:
        c.rotation.tap(catering)
        check_box(c.controls("Catering ales"), True)
        select(TIME)
        c.fill(HELPERS, ANSWER)
    choice(TIME[0], TIME[2])
    require(c.controls(HELPERS, editor=True).get("text") == ANSWER, "Răspuns de ajutor diferit.")
    c.capture("M013-details" if edit else "M013-reopened", HEIGHT)
    for _ in range(7):
        nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
        collapse = c.visible_control(nodes, "Ascunde detaliile")
        if collapse is not None:
            c.rotation.tap(collapse)
            break
        c.local.shell("input", "swipe", "482", "260", "482", "860", "600")
    else:
        raise AssertionError("Controlul de restrângere lipsește.")
    c.local.shell("input", "swipe", "482", "260", "482", "860", "600")
    page(True, True)


def audit(owner, base, original):
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + event["id"] and event["title"] == c.TITLE, "Alt eveniment.")
    saved = qa.api._request(owner, base + "/onboarding")
    require(saved["status"] == "draft" and not saved["completedAt"] and saved["workspaceId"] == event["id"]
            and saved["version"] == original["version"] + 1 and saved["currentStep"] == 8
            and all(saved[k] == original[k] for k in FIRST), "Alte secțiuni rescrise sau configurare finalizată.")
    progress, prefs = saved["existingProgress"], saved["planningPreferences"]
    require(all(progress.get(k) is True for k in ("confirmed", "guestlist", "guestList", "catering"))
            and not any(progress.get(k) for k in ("venue", "photo", "photoVideo", "music", "entertainment")),
            "Progresul salvat nu corespunde.")
    expected = dict(confirmed=True, notifFreq="zilnic", aiLevel="echilibrat", concern="furnizori",
                    weeklyTime="5+", helpers=ANSWER)
    require(all(prefs.get(k) == v for k, v in expected.items()), "Preferințele nu au persistat.")
    for path in ("/guests", "/tasks", "/expenses", "/plan-proposals"):
        require(qa.api._request(owner, base + path)["items"] == [], "Date operaționale neașteptate.")
    w.assert_empty(owner, base)
    c.note("verified", step=8, version=saved["version"], guests=0, proposals=0)
    return saved


def exercise(owner):
    c.step("M013 · nuntă sintetică după șase secțiuni")
    c.sign_in()
    base, original = prepare(owner)
    resume.restore_setup(RESUME)
    c.click(RESUME)
    nodes = page(False)
    c.rotation.tap(c.visible_control(nodes, CHECKS[-1]))
    nodes = page(True)
    c.capture("M013", HEIGHT)
    previous = display.display()
    try:
        display.configure(("1224x2700", "442", "1.0", "no", False))
        nodes = c.screen(PAGE)
        display.capture(c.target / "M013-phone.png", 1224, 2700)
        rows = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
        require(len(rows) == 4, "Progres incomplet la dimensiunea telefonului.")
        check_box(rows[-1], True)
        rows.extend(choice(label, before, nodes) for label, before, _ in PREFERENCES)
        rows.extend(n for n in nodes if n.get("text") in ("Alte detalii", VERIFY))
        require(len(rows) == 9, "Lipsesc comenzile de verificare.")
        rects = [display.bounds(n.attrib) for n in rows]
        c.note("phone", controls=rects)
        require(all(0 <= x < r <= 1224 and 0 <= y < b <= 2700 and min(r-x,b-y) >= 133
                    for x,y,r,b in rects), "Țintă sub 48 dp pe telefon.")
        require(all(a[3] <= b[1] for a,b in zip(rects,rects[1:])), "Rânduri suprapuse.")
    finally:
        display.configure(previous)
    nodes = page(True)
    c.capture("M013-restored", HEIGHT)
    c.step("M013 · anulare și selecție explicită a preferințelor")
    select(PREFERENCES[0], nodes, cancel=True)
    nodes = page(True)
    for option in PREFERENCES:
        nodes = select(option, nodes)
        choice(option[0], option[2], nodes)
    page(True, True)
    c.capture("M013-choices", HEIGHT)
    c.step("M013 · catering, timp săptămânal și ajutor")
    details(True)
    require(qa.api._request(owner, base + "/onboarding") == original, "Salvare prematură.")
    c.click(VERIFY)
    c.screen(SUMMARY)
    c.controls(GROUP)
    saved = audit(owner, base, original)
    c.step("M013 · repornire și editare din rezumat fără finalizare")
    resume.restore_setup(VERIFY)
    # The heading and the actual button share the same label on the draft home.
    button, _ = c.intents.wait_for(c.local, "Button", VERIFY, timeout=15)
    c.rotation.tap(button)
    c.screen(SUMMARY)
    c.click(GROUP)
    page(True, True)
    details(False)
    require(audit(owner, base, original) == saved, "Redeschiderea a modificat răspunsurile.")
    resume.restore_setup(VERIFY)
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
        print("PASS M013 · listă începută, catering, preferințe, timp, ajutor și reluare din rezumat.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M013", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        with (c.target / "audit.json").open("x", encoding="utf-8") as file:
            json.dump(c.diagnostics, file, ensure_ascii=False, indent=2)
