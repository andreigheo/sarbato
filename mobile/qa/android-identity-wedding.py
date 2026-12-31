"""M010 · Create one private wedding after discarding a conference organizer."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("types_qa", Path(__file__).with_name("android-event-types.py"))
types = module_from_spec(spec)
spec.loader.exec_module(types)
c, qa, login, local, rotation, require, w = types.c, types.qa, types.login, types.local, types.rotation, types.require, types.w
FIRST, SECOND, c.TITLE = "Ana Dumitrescu", "Mihai Ionescu", "Ana & Mihai"
DAY = "12 septembrie 2027"


def edit(label, value):
    field = c.controls(label, editor=True)
    require(not field.get("text"), "Câmp precompletat neașteptat.")
    rotation.tap(field)
    c.sleep(.35)
    require(value in (FIRST, SECOND, c.TITLE), "Valoare neautorizată.")
    local.shell("input", "text", "'" + value.replace(" ", "%s") + "'")
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        c.back()
    c.sleep(.4)
    require(c.controls(label, editor=True).get("text") == value, "Text diferit după editare.")


def resume():
    local.shell("input", "keyevent", "KEYCODE_HOME")
    c.sleep(2)
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH), "Reluare eșuată.")
    c.sleep(2)


def moments():
    c.step("M010 · momente temporare, revenire și anulare")
    label = "Alte momente, câte unul pe rând"
    c.click("Momentele zilei")
    c.screen("Momentele zilei")
    c.click("Recepție")
    c.fill(label, "CeremonieQA")
    finish_moments()


def finish_moments():
    label = "Alte momente, câte unul pe rând"
    resume()
    c.screen("Momentele zilei")
    c.capture("M010-moments")
    require(c.controls("Recepție").get("checked") == "false" and
            c.controls(label, editor=True).get("text") == "CeremonieQA", "Modificări pierdute.")
    c.back()
    c.screen("Numele și data")
    c.click("Momentele zilei")
    c.screen("Momentele zilei")
    c.capture("M010-cancel")
    require(c.controls("Recepție").get("checked") == "true" and
            not c.controls(label, editor=True).get("text"), "Anulare incompletă.")
    c.back()
    c.screen("Numele și data")


def choose_date(interrupt=False):
    year, month = map(int, local.shell("date", "+%Y-%m").decode().split("-"))
    offset = 12 * (2027 - year) + 9 - month
    require(abs(offset) <= 24, "Calendar în afara intervalului de probă.")
    c.click("Alege data")
    c.sleep(.6)
    for _ in range(abs(offset)):
        arrow, = [n for n in rotation.snapshot() if n.get("resource-id") ==
                  "android:id/" + ("next" if offset > 0 else "prev")]
        rotation.tap(arrow)
        c.sleep(.5)
    day, = [n for n in rotation.snapshot() if n.get("text") == "12" and n.get("content-desc")
            and n.get("enabled") == "true"]
    rotation.tap(day)
    c.sleep(.5)
    if interrupt:
        resume()
        c.capture("M010-calendar")
    c.dialog_button("OK")
    c.controls(DAY)


def exercise(owner):
    types.no_workspace(owner)
    c.sign_in()
    c.step("M010 · organizator abandonat la schimbarea tipului")
    c.click("Creează un eveniment")
    c.click("Conferință")
    c.click("Continuă")
    c.screen("Numele și data")
    c.fill("Organizator", "AsociatiaTest")
    c.back()
    c.screen("Ce organizezi?")
    c.click("Nuntă")
    c.click("Continuă")
    c.screen("Numele și data")
    c.step("M010 · parteneri, titlu și dată exactă")
    edit("Primul partener", FIRST)
    edit("Al doilea partener", SECOND)
    edit("Titlul nunții", c.TITLE)
    c.step("M010 · salvare cu dată exactă")
    choose_date()
    c.screen("Pasul 1 din 4")
    types.no_workspace(owner)
    c.capture("M010")
    c.step("M010 · creare și citire din serviciu")
    c.click("Continuă")
    c.screen("Locul și invitații")
    c.capture("M010-saved")

    def read():
        event, = qa.api._request(owner, "/workspaces")
        require(event["title"] == c.TITLE and event["eventType"] == "wedding"
                and event["role"] == "couple_owner" and event["eventDate"] == "2027-09-12"
                and not event.get("organizerName"), "Eveniment incorect.")
        draft = qa.api._request(owner, "/workspaces/" + event["id"] + "/onboarding")
        people, day = draft["couple"], draft["dateEvents"]
        require(draft["workspaceId"] == event["id"] and draft["version"] == 2 and
                people["partnerOne"] == FIRST and people["partnerTwo"] == SECOND and
                people["title"] == c.TITLE and not people.get("organizerName") and
                "AsociatiaTest" not in json.dumps(draft) and day["date"] == "2027-09-12"
                and not day["flexibleDate"] and all(day[key] for key in ("civil", "religious", "reception")),
                "Identitate, dată sau momente salvate incorect.")
        c.note("readback", workspaces=1, version=2, organizer=False, moments=3)
        return draft

    saved = read()
    c.step("M010 · redeschidere după repornire")
    login.stop_localqa()
    c.launch()
    rotation.tap(login.welcome())
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click(c.TITLE)
    w.wait_page(c.TITLE, "Reia de la locație")
    c.click("Reia de la locație")
    c.screen("Locul și invitații")
    c.back()
    c.screen("Numele și data")
    c.capture("M010-restored")
    for label, value in (("Primul partener", FIRST), ("Al doilea partener", SECOND), ("Titlul nunții", c.TITLE)):
        require(c.controls(label, editor=True).get("text") == value, "Date schimbate la revenire.")
    c.controls(DAY)
    require(saved == read(), "Rescriere după repornire.")
    c.failure_logout()
    login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    types.mode = "wedding"
    try:
        types.run(exercise, "M010")
        print("PASS M010 · nuntă unică, fără organizator rezidual, momente, dată și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M010", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
