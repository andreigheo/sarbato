#!/usr/bin/env python3
"""M062 · foreground the same text editor with pending name and alignment, then save once."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("canvas", Path(__file__).with_name("android-canvas-flow.py"))
canvas = module_from_spec(spec)
spec.loader.exec_module(canvas)
canvas.SIZE = (500, 1055)
c, studio, qa, require = canvas.c, canvas.studio, canvas.qa, canvas.require
local, rotation, login = canvas.local, canvas.rotation, canvas.login
FIELD = "Nume"
IME = "show_ime_with_hard_keyboard"
DATE, CITY = "2027-09-12", "Brașov"


def wedding(owner):
    c.TITLE = "Ana & Mihai"
    c.sign_in()
    require(not qa.api._request(owner, "/workspaces"), "Alt eveniment în cont.")
    data = dict(title=c.TITLE, eventType="wedding", partnerOneName="Ana", partnerTwoName="Mihai",
                eventDate=DATE, location=CITY, timezone="Europe/Bucharest")
    request = Request(qa.api._BASE + "/workspaces", method="POST", data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "Crearea evenimentului M062 a eșuat.")
        event = json.load(response)["data"]
    require(event["title"] == c.TITLE and event["role"] == "couple_owner"
            and event["eventType"] == "wedding" and event["status"] == "active", "Eveniment neașteptat.")
    workspace_id = str(UUID(event["id"]))
    studio.readback(owner, workspace_id, 0)
    studio.open_studio()
    c.screen("Biblioteca de modele")
    c.fill("Caută un model", "bujor")
    c.click("Aplică filtrele")
    c.click("Fir de bujor")
    c.screen("Fir de bujor")
    c.click("Folosește acest model")
    c.screen("Modificări nesalvate")
    canvas.tap_native(c.TITLE, "TextView")
    return workspace_id


def alignment(expected):
    labels = {"Stânga", "Centru", "Dreapta"}
    c.controls("Gata")
    controls = [n for n in rotation.snapshot() if n.get("class") == "android.widget.ImageButton"
                and n.get("content-desc") in labels]
    require(len(controls) == 3 and {n.get("content-desc") for n in controls} == labels
            and [n.get("content-desc") for n in controls if n.get("selected") == "true"] == [expected],
            "Aliniere incorectă sau selecție multiplă.")
    return {n.get("content-desc"): n for n in controls}


def keyboard_top():
    match = re.search(rb"type=ime frame=\[0,(\d+)\]\[500,1055\].*?visible=true",
                      local.shell("dumpsys", "window"))
    return int(match[1]) if match else 0


def keyboard():
    return 0 < keyboard_top() < 905 and b"mInputShown=true" in local.shell("dumpsys", "input_method")


def interrupt(owner, workspace_id, edited):
    require(local.shell("settings", "get", "secure", IME).strip() == b"0", "Profil IME modificat.")
    try:
        local.shell("settings", "put", "secure", IME, "1")
        sleep(.6)
        local.tap(*canvas.point(c.controls(FIELD, editor=True)))
        local.shell("input", "keyevent", "KEYCODE_MOVE_END")
        local.shell("input", "text", "Test")
        sleep(.5)
        field, = rotation.fields(rotation.snapshot())
        require(field.get("text") == edited and field.get("focused") == "true", "Textul sau focusul lipsește.")
        # Injected hardware keystrokes can dismiss the soft keyboard. Reopen it with a real tap.
        if not keyboard():
            rotation.tap(field)
        deadline = monotonic() + 16
        while not keyboard():
            edge = keyboard_top()
            c.note("keyboard-wait", top=edge)
            require(monotonic() < deadline, "Tastatura nu a apărut.")
            sleep(.4)
        sleep(.7)
        visible = rotation.snapshot()
        canvas.capture("M062-ime")
        field, = rotation.fields(visible)
        done, = [n for n in visible if n.get("text") == "Gata"]
        button = list(map(int,re.findall(r"-?\d+", done.get("bounds"))))
        rect = list(map(int,re.findall(r"-?\d+",field.get("bounds"))))
        edge = keyboard_top()
        c.note("keyboard-visible", top=edge, field=rect, button=button)
        require(keyboard() and 0 <= rect[1] < rect[3] < button[1] < button[3] <= edge-8 and rect[3]-rect[1] >= 60 and button[3]-button[1] >= 60,
                "Tastatura acoperă câmpul activ.")
        identity = rotation.activity()
        local.shell("input", "keyevent", "KEYCODE_HOME")
        deadline = monotonic() + 12
        while True:
            dump = local.shell("dumpsys", "activity", login.roles.ENTRY)
            if (b"Local Activity " + identity[1] + b" State:" in dump
                    and b"mStopped=true" in dump and b"mResumed=false" in dump):
                break
            require(monotonic() < deadline, "Activitatea nu a ajuns în fundal.")
            sleep(.3)
        studio.readback(owner, workspace_id, 0)
        c.note("stopped", keyboard_before_home=True, versions=0)
        require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH),
                "Revenirea din fundal nu a reușit.")
        # Wait for the text editor itself, without tapping any recovery or navigation action.
        c.screen(FIELD)
        require(rotation.activity() == identity, "Instanța s-a schimbat după HOME.")
    finally:
        local.shell("settings", "put", "secure", IME, "0")
        require(local.shell("settings", "get", "secure", IME).strip() == b"0", "Profil IME nerestabilit.")
    sleep(.6)
    if keyboard():
        c.back()
    require(c.controls(FIELD, editor=True).get("text") == edited, "Textul provizoriu s-a pierdut.")
    alignment("Stânga")
    sleep(.6)
    canvas.capture("M062-return")
    studio.readback(owner, workspace_id, 0)
    c.note("resumed", same_instance=True, pending=True, align="left", versions=0)


def sizing():
    def measure(command=None):
        if command:
            control, = [node for node in rotation.snapshot() if node.get("content-desc") == command]
            rotation.tap(control)
        title, = [node for node in rotation.snapshot() if node.get("class") == "android.widget.TextView"
                  and node.get("text") == c.TITLE]
        _, y, _, bottom = map(int, re.findall(r"-?\d+", title.get("bounds")))
        c.note("title-measurement", command=command, height=bottom-y)
        return bottom-y
    normal = measure()
    small = measure("Micșorează")
    reset = measure("Standard")
    large = measure("Mărește")
    canvas.capture("M062-larger")
    require(small < normal < large and reset == normal == measure("Standard"),
            "Mărimea afișată nu urmează comenzile.")


def exercise(owner):
    studio.step("M062 · nume pe coperta Fir de bujor")
    workspace_id = wedding(owner)
    edited = c.TITLE + "Test"
    require(c.controls(FIELD, editor=True).get("text") == c.TITLE, "Nume inițial diferit.")
    canvas.capture("M062")
    studio.step("M062 · micșorare, standard, mărire și aliniere aplicată separat")
    sizing()
    local.tap(*canvas.point(alignment("Centru")["Stânga"]))
    c.click("Gata")
    c.screen("Modificări nesalvate")
    canvas.tap_native(c.TITLE, "TextView")
    alignment("Stânga")
    studio.step("M062 · HOME cu tastatura deschisă și revenire direct în editor")
    interrupt(owner, workspace_id, edited)
    studio.step("M062 · HOME din previzualizarea pentru tabletă")
    canvas.toolbar("Previzualizează")
    c.screen("Previzualizare")
    c.click("Tabletă")
    c.screen("Previzualizare la lățimea de 768 de unități, micșorată pentru telefon.")
    identity = rotation.activity()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 15
    while b"mStopped=true" not in local.shell("dumpsys", "activity", login.roles.ENTRY):
        require(monotonic() < deadline, "Previzualizarea nu a intrat în fundal.")
        sleep(.3)
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH),
            "Revenirea din previzualizare nu a reușit.")
    c.screen(FIELD)
    require(rotation.activity() == identity and c.controls(FIELD, editor=True).get("text") == edited,
            "Textul local lipsește la revenirea din previzualizare.")
    alignment("Stânga")
    canvas.capture("M062-preview-return")
    studio.readback(owner, workspace_id, 0)
    studio.step("M062 · aplicare locală și o singură salvare")
    c.click("Gata")
    c.screen("Modificări nesalvate")
    c.controls(edited)
    studio.step("M062 · anulare și refacere inclusiv pentru alinierea de dinainte de HOME")
    def history(action):
        canvas.toolbar(action)
        c.screen("Modificări nesalvate")
    history("Anulează modificarea")
    c.controls(c.TITLE)
    history("Anulează modificarea")
    canvas.tap_native(c.TITLE, "TextView")
    alignment("Centru")
    canvas.capture("M062-undo")
    c.back()
    c.screen("Modificări nesalvate")
    history("Refă modificarea")
    history("Refă modificarea")
    c.controls(edited)
    c.note("undo-redo", changes=2)
    studio.readback(owner, workspace_id, 0)
    c.click("Salvează schița")
    c.screen("Schiță salvată")

    def verify():
        def get(resource):
            return qa.api._request(owner, "/workspaces/" + workspace_id + resource)

        site = get("/invitation-site")
        draft = site["draft"]
        hero, = draft["document"]["sections"]
        content = hero["content"]
        history = get("/invitation-site/versions")
        version, = history["items"]
        require(site["workspaceId"] == workspace_id and site["status"] == "draft"
                and site["accessPolicy"] == "token_only" and site["published"] is None
                and site["publishedAt"] is None and draft["versionNumber"] == 1
                and draft["settings"]["template"] == "bujor" and hero["type"] == "hero"
                and content["names"] == edited and content["textStyles"]["names"]["mobile"]["align"] == "left"
                and content["textStyles"]["names"]["mobile"]["fontSize"] == 38
                and content["date"] == DATE and content["venue"] == CITY
                and not history.get("nextCursor") and version["isCurrentDraft"] and not version["isPublished"]
                and all(version[key] == value for key, value in draft.items())
                and not get("/campaigns")["items"] and not get("/invitation-recipients")["items"],
                "Schița sau istoricul nu corespund salvării unice.")
        return site

    saved = verify()
    studio.open_studio()
    c.screen("Schiță salvată")
    canvas.tap_native(edited, "TextView")
    require(c.controls(FIELD, editor=True).get("text") == edited and verify() == saved,
            "Nume sau versiune schimbată după repornire.")
    alignment("Stânga")
    canvas.capture("M062-restart")
    c.note("verified", versions=1, published=False, align="left")
    c.back()
    c.screen("Schiță salvată")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        with qa.private_api(journey=True):
            canvas.preflight()
            with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages), rotation.reverse(rotation.API[1]):
                try:
                    if sys.argv[2:] == ["conflict"]:
                        import android_canvas_conflict
                        android_canvas_conflict.exercise(sys.modules[__name__], owner)
                    else:
                        exercise(owner)
                    require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
                except (Exception, SystemExit):
                    try:
                        c.failure_logout()
                    except (Exception, SystemExit):
                        c.note("logout-not-confirmed")
                    raise
                finally:
                    login.stop_localqa()
        if sys.argv[2:] == ["conflict"]:
            print("PASS M062 · deconectare de la rețea, recuperare, conflict și repornire.")
        else:
            print("PASS M062 HOME cu tastatură, text și aliniere păstrate, salvare unică și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M062", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
