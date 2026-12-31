#!/usr/bin/env python3
"""M062 → M041 → M062. Real offline return, delayed authorization, caret and undo."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
from types import SimpleNamespace
from urllib.request import Request
from uuid import UUID, uuid4
import json
import select
import signal
import socket
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("canvas_return", Path(__file__).with_name("android-canvas-return.py"))
driver = module_from_spec(spec)
spec.loader.exec_module(driver)
canvas, c, studio, qa = driver.canvas, driver.c, driver.studio, driver.qa
local, login, rotation, require = driver.local, driver.login, driver.rotation, driver.require
TITLE = "Ștefan & Ani"
PENDING = TITLE + "a"
FINAL = TITLE + "ta"
OFFLINE = "Nu ai conexiune"
RETRY = "Încearcă din nou"
BUSY = "Se verifică…"


def wedding(owner):
    # Seed Romanian characters through the real event API. All edits use Android.
    c.TITLE = TITLE
    c.sign_in()
    require(not qa.api._request(owner, "/workspaces"), "Alt eveniment în cont.")
    data = dict(title=TITLE, eventType="wedding", partnerOneName="Ștefan", partnerTwoName="Ani",
                eventDate=driver.DATE, location=driver.CITY, timezone="Europe/Bucharest")
    request = Request(qa.api._BASE + "/workspaces", method="POST", data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "Crearea evenimentului a eșuat.")
        event = json.load(response)["data"]
    require(event["title"] == TITLE and event["role"] == "couple_owner"
            and event["eventType"] == "wedding" and event["status"] == "active", "Eveniment neașteptat.")
    workspace = str(UUID(event["id"]))
    studio.readback(owner, workspace, 0)
    studio.open_studio()
    c.screen("Biblioteca de modele")
    c.fill("Caută un model", "bujor")
    c.click("Aplică filtrele")
    c.click("Fir de bujor")
    c.screen("Fir de bujor")
    c.click("Folosește acest model")
    c.screen("Modificări nesalvate")
    canvas.tap_native(TITLE, "TextView")
    rotation.tap(driver.alignment("Centru")["Stânga"])
    c.click("Gata")
    c.screen("Modificări nesalvate")
    canvas.tap_native(TITLE, "TextView")
    return workspace


def editor(value):
    nodes = rotation.snapshot()
    field, = rotation.fields(nodes)
    require(field.get("text") == value and field.get("focused") == "true"
            and any(n.get("class") == "android.widget.TextView" and n.get("text") == value for n in nodes)
            and driver.FIELD in {n.get("text") for n in nodes}, "Textul, coperta sau focusul s-a pierdut.")


def background():
    field = c.controls(driver.FIELD, editor=True)
    require(field.get("text") == TITLE, "Nume inițial diferit.")
    rotation.tap(field)
    local.shell("input", "keyevent", "KEYCODE_MOVE_END")
    local.shell("input", "text", "a")
    local.shell("input", "keyevent", "KEYCODE_DPAD_LEFT")
    editor(PENDING)
    canvas.capture("M062-pending")
    activity = rotation.activity()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 15
    while monotonic() < deadline:
        dump = local.shell("dumpsys", "activity", login.roles.ENTRY)
        if (b"Local Activity " + activity[1] + b" State:" in dump
                and b"mStopped=true" in dump and b"mResumed=false" in dump):
            c.note("stopped", pending=True, versions=0)
            return activity
        sleep(.3)
    raise rotation.Failure("Editorul nu a trecut în fundal.")


def protected(nodes):
    forbidden = ("Ștefan", "Ani", driver.CITY, "Invitația mea", "Înapoi fără aplicare",
                 "PLANUL TĂU", "Evenimentele mele", "Schiță nesalvată", "Continuă editarea",
                 "Salvează schița", "Modificări nesalvate", local.EMAIL)
    require(nodes and not rotation.fields(nodes) and not any(
        marker.casefold() in n.get(key, "").casefold()
        for n in nodes for key in ("text", "content-desc", "hint") for marker in forbidden),
        "Date private înaintea reverificării.")


def offline(activity):
    rotation.port_free()
    sleep(7)  # let direct keep-alive connections expire
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH),
            "Revenirea din fundal nu a reușit.")
    button, nodes = c.intents.wait_for(local, "Button", RETRY, timeout=22)
    protected(nodes)
    require(OFFLINE in {n.get("text") for n in nodes} and button.get("clickable") == "true"
            and button.get("focusable") == "true" and rotation.activity() == activity,
            "Nu se poate relua verificarea din aceeași instanță.")
    rotation.port_free()
    canvas.capture("M041-offline")
    c.note("offline", same_instance=True, editor_visible=False)


def retry(workspace, activity):
    # One real GET at a time. Hold each socket while inspecting the still-private UI.
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(12)
        qa.actions.quiet(listener)
        retry_point = c.intents.center(qa.actions.button(rotation.snapshot(), RETRY))
        local.tap(*retry_point)
        base = "workspaces/" + workspace
        for resource, path in (("workspaces", "workspaces"), ("me", "me"),
                               ("bootstrap", base + "/bootstrap"), ("draft", base + "/invitation-site")):
            require(select.select([listener], [], [], 10)[0], "Recitirea nu a început.")
            started = monotonic()
            nodes = rotation.snapshot()
            protected(nodes)
            if resource != "draft":
                busy = qa.actions.button(nodes, BUSY)
                require(busy.get("enabled") == "false" and OFFLINE in {n.get("text") for n in nodes},
                        "Reîncercarea e activă înainte de răspuns.")
                if resource == "workspaces":
                    canvas.capture("M041-wait")
                    local.tap(*retry_point)
                qa.actions.exchange(listener, "GET", path, 200)
            else:
                # Classify a regression without forwarding any unexpected request or logging headers.
                client, peer = listener.accept()
                with client:
                    client.settimeout(8)
                    if client.recv(128, socket.MSG_PEEK).startswith(f"GET /api/v1/{base}/dashboard ".encode()):
                        c.note("unexpected-home", editor_restored=False)
                        raise rotation.Failure("Revenirea a deschis pagina principală.")
                    qa.actions.exchange(SimpleNamespace(accept=lambda: (client, peer)), "GET", path, 200)
            c.note("revalidation", resource=resource, status=200, editor_visible=False,
                   elapsed_ms=round((monotonic() - started) * 1000))
        qa.actions.quiet(listener)
        c.screen(driver.FIELD)
        require(rotation.activity() == activity, "Revenirea a schimbat instanța Android.")
        canvas.capture("M062-resumed")
        editor(PENDING)
        # No tap, focus or position command between the restore and this insertion.
        local.shell("input", "text", "t")
        editor(FINAL)
        driver.alignment("Stânga")
        canvas.capture("M062-caret")
        c.note("caret", index=len(PENDING) - 1, same_instance=True, diacritics=True)
        qa.actions.quiet(listener)


def history_and_save(owner, workspace):
    studio.readback(owner, workspace, 0)
    c.click("Gata")
    c.screen("Modificări nesalvate")
    c.controls(FINAL)
    canvas.toolbar("Anulează modificarea")
    c.screen("Modificări nesalvate")
    c.controls(TITLE)
    canvas.toolbar("Anulează modificarea")
    c.screen("Modificări nesalvate")
    canvas.tap_native(TITLE, "TextView")
    driver.alignment("Centru")
    canvas.capture("M062-undo")
    c.back()
    c.screen("Modificări nesalvate")
    for _ in range(2):
        canvas.toolbar("Refă modificarea")
        c.screen("Modificări nesalvate")
    c.controls(FINAL)
    studio.readback(owner, workspace, 0)
    c.click("Salvează schița")
    c.screen("Schiță salvată")

    def saved():
        def get(route):
            return qa.api._request(owner, "/workspaces/" + workspace + route)

        site = get("/invitation-site")
        history = get("/invitation-site/versions")
        version, = history["items"]
        draft = site["draft"]
        hero, = draft["document"]["sections"]
        content = hero["content"]
        require(site["workspaceId"] == workspace and site["status"] == "draft"
                and site["accessPolicy"] == "token_only" and site["published"] is None
                and site["publishedAt"] is None and draft["versionNumber"] == 1
                and draft["settings"]["template"] == "bujor" and hero["type"] == "hero"
                and content["names"] == FINAL and content["textStyles"]["names"]["mobile"]["align"] == "left"
                and content["date"] == driver.DATE and content["venue"] == driver.CITY
                and not history.get("nextCursor") and version["isCurrentDraft"] and not version["isPublished"]
                and all(version[key] == value for key, value in draft.items())
                and not get("/campaigns")["items"] and not get("/invitation-recipients")["items"],
                "Versiune, nume, aliniere sau distribuire neașteptată.")
        return site

    first = saved()
    studio.open_studio()
    c.screen("Schiță salvată")
    canvas.tap_native(FINAL, "TextView")
    require(c.controls(driver.FIELD, editor=True).get("text") == FINAL and saved() == first,
            "Nume sau versiune diferită după repornire.")
    driver.alignment("Stânga")
    canvas.capture("M062-restart")
    c.note("verified", versions=1, published=False, campaigns=0, recipients=0, undo=2, redo=2)
    studio.step("M062 · nume lung cu diacritice, mărire, revenire și abandon")
    rotation.tap(c.controls(driver.FIELD, editor=True))
    local.shell("input", "keyevent", "KEYCODE_MOVE_END")
    local.shell("input", "text", "-Maria%sPopescu")
    extended = FINAL + "-Maria Popescu"
    editor(extended)
    more, = [n for n in rotation.snapshot() if n.get("content-desc") == "Mărește"]
    rotation.tap(more)
    sleep(.6)
    require(c.controls(driver.FIELD, editor=True).get("text") == extended, "Nume lung trunchiat.")
    canvas.capture("M062-long")
    identity = rotation.activity()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 15
    while b"mStopped=true" not in local.shell("dumpsys", "activity", login.roles.ENTRY):
        require(monotonic() < deadline, "Editorul nu a trecut în fundal.")
        sleep(.3)
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH),
            "Revenirea nu a reușit.")
    c.screen(driver.FIELD)
    require(rotation.activity() == identity and c.controls(driver.FIELD, editor=True).get("text") == extended,
            "Nume lung diferit la revenire.")
    canvas.capture("M062-long-return")
    canvas.toolbar("Înapoi fără aplicare")
    c.screen("Schiță salvată")
    c.controls(FINAL)
    require(saved() == first, "A apărut o salvare la abandon.")
    c.note("long-name", characters=len(extended), reverted=True, versions=1)
    c.back()
    canvas.logout()


def run():
    with qa.private_api(journey=True):
        canvas.preflight()
        require(qa.actions.rotation is rotation and canvas.SIZE == (500, 1055), "Profil diferit.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages):
            try:
                studio.step("M062 · aliniere aplicată și nume provizoriu cu diacritice")
                with rotation.reverse(rotation.API[1]):
                    workspace = wedding(owner)
                    activity = background()
                studio.step("M041 · revenire fără conexiune, editor ascuns")
                offline(activity)
                studio.readback(owner, workspace, 0)
                studio.step("M062 · reîncercare întârziată, acces valid, cursor în interiorul numelui")
                retry(workspace, activity)
                studio.step("M062 · două anulări și refaceri, salvare unică și repornire")
                with rotation.reverse(rotation.API[1]):
                    history_and_save(owner, workspace)
                require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            except (Exception, SystemExit):
                try:
                    with rotation.reverse(rotation.API[1]):
                        c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-canvas-offline.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M062 · revenire fără conexiune, reîncercare, cursor, istoric și salvare privată.")
    except (Exception, SystemExit) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M062", c.stage, type(exc).__name__, lines)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
