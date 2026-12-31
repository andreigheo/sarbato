#!/usr/bin/env python3
"""M014 · moment opțional nesalvat, fundal, rotație și abandon pe o schiță privată."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_event_identity_profiles import BASE, _swipe
from android_profiles import _layout as ui
from android_resume_inflight import _relay, _turn

spec = spec_from_file_location("summary", Path(__file__).with_name("android-setup-summary.py"))
s = module_from_spec(spec)
spec.loader.exec_module(s)
c, w, qa, require = s.c, s.w, s.qa, s.require
KIND = "fundraiser"
PAGE = "Detaliile evenimentului"
FIELD = "Moment principal, opțional"
MOMENT = "DeschidereGala"
HOME = "Înapoi acasă"
LANDSCAPE = "1055x500"


def prepare(owner):
    require(not qa.private_env() and qa.api._request(owner, "/workspaces") == [],
            "Cont sau mediu de test neizolat.")

    def write(path, data, version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if version is None:
            headers["Idempotency-Key"] = str(uuid4())
        else:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + path, method="POST" if version is None else "PATCH",
                      data=json.dumps(data).encode(), headers=headers)
        with owner.open(req, timeout=16) as response:
            require(response.status == (201 if version is None else 200), "Pregătirea schiței a eșuat.")
            return json.load(response)["data"]

    identity = dict(title=c.TITLE, eventType=KIND, organizerName="AsociatiaTest")
    event = write("/workspaces", dict(identity, eventDate=s.DATE, timezone="Europe/Bucharest"))
    base = "/workspaces/" + str(UUID(event["id"]))
    require(event["title"] == c.TITLE and event["eventType"] == KIND and event["role"] == "couple_owner",
            "Eveniment sau rol diferit.")
    if c.target.parent.name.startswith("sarbato-registration-"):
        with c.target.with_suffix(".event").open("x", encoding="utf-8") as marker:
            marker.write(c.TITLE + "\n")
    route = base + "/onboarding"
    initial = qa.api._request(owner, route)
    data = {key: {"confirmed": True} for key in (*s.prefs.FIRST, "existingProgress", "planningPreferences")}
    data["couple"].update(identity)
    data["dateEvents"].update(date=s.DATE, flexibleDate=False, civil=False, religious=False,
                              reception=False, welcomeDinner=False, brunch=False, extraEvents=[])
    data["location"].update(country="România", city="Brașov", venueSelected=False)
    data["budget"].update(currency="RON")
    data["currentStep"] = 8
    saved = write(route, data, initial["version"])
    require(saved["workspaceId"] == event["id"] and saved["status"] == "draft" and not saved["completedAt"]
            and all(saved[key] == value for key, value in data.items()), "Schiță incompletă sau moment existent.")
    s.audit(owner, base, saved)
    return base, saved


def open_summary():
    w.wait_page(c.TITLE, s.prefs.VERIFY)
    button, _ = c.intents.wait_for(c.local, "Button", s.prefs.VERIFY)
    require(button.get("clickable") == button.get("enabled") == "true", "Reluare indisponibilă.")
    c.rotation.tap(button)
    nodes = w.wait_page(PAGE, c.TITLE, "Locul și participanții", FIELD)
    field, = c.rotation.fields(nodes)
    require(not field.get("text") and {"AsociatiaTest · " + s.WHEN, "Brașov", HOME,
            "Finalizează configurarea"} <= {n.get("text") for n in nodes},
            "Rezumat greșit sau moment completat fără confirmare.")


def check_field(state, expected=MOMENT, size=BASE[0]):
    require(ui.display() == (size, *BASE[1:]), "Profil Android diferit.")
    width, height = map(int, size.split("x"))
    for step in range(7):
        nodes = ui.snapshot()
        scroll = ui.find(nodes, "ScrollView")
        require(scroll, "Formularul nu mai este disponibil.")
        editor = ui.find(nodes, "EditText")
        if editor is not None and ui.find(nodes, "TextView", FIELD):
            x, y, right, bottom = ui.bounds(editor)
            left, top, end, stop = ui.bounds(scroll)
            if left <= x < right <= end and top <= y < bottom <= stop and min(right-x, bottom-y) >= 60:
                require(editor["text"] == expected and editor["enabled"] == editor["focusable"] == "true",
                        "Momentul s-a pierdut sau câmpul nu este accesibil.")
                require(not any(marker in n.get(key, "") for n in nodes for key in ("text", "content-desc")
                                for marker in ("@", "token=", "://")), "Date neașteptate în captură.")
                ui.capture(c.target / f"M014-moment-{state}.png", width, height)
                c.note("moment", state=state, length=len(expected), scrolls=step, bounds=[x, y, right, bottom])
                return
        _swipe(scroll)
    raise AssertionError("Câmpul momentului nu este vizibil în întregime.")


def read_only(listener, base, saved, owner, state, activity, size=BASE[0]):
    # Forward only the real revalidation reads. Reject an attempted PATCH even if it would fail.
    for path in ("workspaces", "me", base[1:] + "/bootstrap", base[1:] + "/onboarding"):
        qa.actions.exchange(listener, "GET", path, 200)
    qa.actions.quiet(listener)
    c.screen(PAGE)
    check_field(state, size=size)
    require(c.rotation.activity() == activity and qa.api._request(owner, base + "/onboarding") == saved,
            "Instanță diferită sau schiță modificată la revenire.")
    qa.actions.quiet(listener)
    c.note("read-only", state=state, reads=4, patches=0, version=saved["version"])


def exercise(owner):
    require(ui.display() == BASE and ui.SERIAL == c.local.SERIAL and ui.PKG == c.local.PKG,
            "Este necesar profilul localQa 500 × 1055.")
    c.step("M014 · strângere de fonduri cu schiță privată și fără invitație")
    c.sign_in()
    base, saved = prepare(owner)
    s.resume.restore_setup(s.prefs.VERIFY)
    open_summary()
    with _relay(c, qa) as listener:
        c.step("M014 · moment local și revenire din fundal")
        c.fill(FIELD, MOMENT)
        check_field("typed")
        qa.actions.quiet(listener)
        activity = c.rotation.activity()
        c.local.shell("input", "keyevent", "KEYCODE_HOME")
        for _ in range(25):
            dump = c.local.shell("dumpsys", "activity", c.login.roles.ENTRY)
            if (b"Local Activity " + activity[1] + b" State:" in dump
                    and b"mStopped=true" in dump and b"mResumed=false" in dump):
                break
            c.sleep(.2)
        else:
            raise AssertionError("Activitatea nu a ajuns în fundal.")
        qa.actions.quiet(listener)
        require(b"Status: ok" in c.local.shell("am", "start", "-W", *c.login.roles.LAUNCH),
                "Revenirea din fundal a eșuat.")
        read_only(listener, base, saved, owner, "resumed", activity)
        c.step("M014 · rotație și revenire fără rescrierea momentului")
        try:
            landscape = _turn(c, activity, LANDSCAPE)
            read_only(listener, base, saved, owner, "landscape", landscape, LANDSCAPE)
            portrait = _turn(c, landscape, BASE[0])
            read_only(listener, base, saved, owner, "restored", portrait)
        finally:
            if ui.display()[0] != BASE[0]:
                ui.shell("wm", "size", BASE[0])
                c.sleep(2)
            require(ui.display() == BASE, "Profilul Android nu a revenit.")

    c.step("M014 · abandon explicit și redeschidere de pe server")
    c.click(HOME)
    open_summary()
    check_field("abandoned", expected="")
    c.click(HOME)
    w.wait_page(c.TITLE, s.prefs.VERIFY)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    c.login.welcome()
    c.login.qa.no_saved_session()
    s.audit(owner, base, saved)
    c.note("verified", kind=KIND, abandoned=True, unchanged=True, invitations=0, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-summary-moment.py DIRECTOR")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        s.runner.run(exercise, s.HEIGHT)
        print("PASS M014 · moment păstrat în fundal și la rotație, abandon fără salvare.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M014", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
