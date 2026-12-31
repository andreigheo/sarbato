"""M062 → M039. Revoke a new Android session while a pending name is in the background."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import socket
import sys
from time import monotonic, sleep
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("canvas_return", Path(__file__).with_name("android-canvas-return.py"))
driver = module_from_spec(spec)
spec.loader.exec_module(driver)
canvas, c, studio, qa = driver.canvas, driver.c, driver.studio, driver.qa
local, login, rotation, require = driver.local, driver.login, driver.rotation, driver.require
SESSIONS = "/me/sessions"
SUFFIX = "Local"


def account_sessions(owner, user):
    profile = qa.api._request(owner, "/me")["user"]
    require(profile["id"] == user and profile["email"] == local.EMAIL, "Identitate de test diferită.")
    rows = qa.api._request(owner, SESSIONS)
    current, = [row for row in rows if row["current"] is True]
    return str(UUID(current["id"])), [row for row in rows if row["current"] is False]


def revoke_mobile(owner, user, initial):
    current, other = account_sessions(owner, user)
    phone, = other
    target = str(UUID(phone["id"]))
    require(current == initial and target != current and "Android" in (phone.get("userAgent") or ""),
            "Sesiunea nouă nu aparține aplicației Android.")
    qa.api._request(owner, SESSIONS + "/" + target, method="DELETE", expected=204,
                    csrf=qa.workspace.csrf(owner))
    require(account_sessions(owner, user) == (initial, []), "Sesiunea mobilă este încă activă.")
    c.note("revoked", status=204, remaining_sessions=1)


def draft(owner, workspace):
    def get(path):
        return qa.api._request(owner, "/workspaces/" + workspace + path)

    site = get("/invitation-site")
    history = get("/invitation-site/versions")
    version, = history["items"]
    saved = site["draft"]
    hero, = saved["document"]["sections"]
    require(site["workspaceId"] == workspace and site["status"] == "draft"
            and site["accessPolicy"] == "token_only" and site["published"] is None
            and site["publishedAt"] is None and saved["versionNumber"] == 1
            and saved["settings"]["template"] == "bujor" and hero["type"] == "hero"
            and hero["content"]["names"] == c.TITLE and not history.get("nextCursor")
            and version["isCurrentDraft"] and not version["isPublished"]
            and all(version[key] == value for key, value in saved.items())
            and not get("/campaigns")["items"] and not get("/invitation-recipients")["items"],
            "Schița, istoricul sau distribuirea s-au schimbat.")
    return site


def pending_name():
    canvas.tap_native(c.TITLE, "TextView")
    field = c.controls(driver.FIELD, editor=True)
    require(field.get("text") == c.TITLE, "Alt nume de pornire.")
    rotation.tap(field)
    local.shell("input", "keyevent", "KEYCODE_MOVE_END")
    local.shell("input", "text", SUFFIX)
    nodes = rotation.snapshot()
    field, = rotation.fields(nodes)
    require(field.get("focused") == "true" and field.get("text") == c.TITLE + SUFFIX
            and any(n.get("class") == "android.widget.TextView" and n.get("text") == c.TITLE + SUFFIX
                    for n in nodes), "Editarea provizorie nu apare în câmp și pe copertă.")
    canvas.capture("M062-pending")
    activity = rotation.activity()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 15
    while monotonic() < deadline:
        dump = local.shell("dumpsys", "activity", login.roles.ENTRY)
        if (b"Local Activity " + activity[1] + b" State:" in dump
                and b"mStopped=true" in dump and b"mResumed=false" in dump):
            c.note("stopped", pending=True, version=1)
            return activity
        sleep(.3)
    raise rotation.Failure("Editorul nu a trecut în fundal.")


def private_screen(nodes):
    forbidden = (c.TITLE, SUFFIX, driver.CITY, "Invitația mea", "Înapoi fără aplicare",
                 "Schiță nesalvată", "Continuă editarea", "Salvează schița", "Evenimentele mele")
    require(nodes and not any(marker in n.get(key, "") for n in nodes
                              for key in ("text", "content-desc") for marker in forbidden),
            "Date ale evenimentului vizibile fără autentificare.")


def signed_out_form():
    nodes, _, _ = qa.actions.form(remember=True, address="")
    qa.recheck.revoked.confirmed_ui._login(nodes, baseline=True)
    private_screen(nodes)
    login.qa.no_saved_session()


def resume(activity):
    # Hold the real GET until the screen is checked, then forward the unmodified NestJS 401.
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(12)
        sleep(7)  # Let the previous direct NestJS keep-alive expire.
        require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH),
                "Revenirea din fundal a eșuat.")
        require(select.select([listener], [], [], 10)[0], "Revalidarea nu a început.")
        nodes = rotation.snapshot()
        private_screen(nodes)
        require(any(n.get("text") == "Se încarcă evenimentele…" for n in nodes),
                "Lipsește ecranul de revalidare.")
        qa.actions.exchange(listener, "GET", "workspaces", 401)
        c.note("revalidation", status=401, editor_visible=False)
        switch = qa.recheck.revoked.expired_form(listener)
        require(rotation.activity() == activity, "Revenirea a schimbat instanța aplicației.")
        private_screen(rotation.snapshot())
        canvas.capture("M062-expired")
        rotation.tap(switch)
        signed_out_form()
        canvas.capture("M062-switch")
        qa.actions.quiet(listener)
        c.launch()
        rotation.tap(login.welcome())
        signed_out_form()
        qa.actions.quiet(listener)


def exercise(owner, user):
    initial, others = account_sessions(owner, user)
    require(not others, "Contul nou are deja alte sesiuni.")
    studio.step("M062 · proprietar, salvarea unei singure versiuni private")
    with rotation.reverse(rotation.API[1]):
        workspace = driver.wedding(owner)
        canvas.toolbar("Înapoi fără aplicare")
        c.screen("Modificări nesalvate")
        c.click("Salvează schița")
        c.screen("Schiță salvată")
        first = draft(owner, workspace)
        studio.step("M062 · editare provizorie și închiderea sesiunii mobile din celălalt client")
        activity = pending_name()
        require(draft(owner, workspace) == first, "HOME a salvat modificarea provizorie.")
        revoke_mobile(owner, user, initial)
    studio.step("M062 · revenire, sesiune expirată și schimbarea contului")
    resume(activity)
    require(draft(owner, workspace) == first and account_sessions(owner, user) == (initial, []),
            "Repornirea a schimbat schița sau a creat o sesiune.")
    c.note("verified", versions=1, published=False, campaigns=0, recipients=0, signed_out_after_restart=True)


def run():
    with qa.private_api(journey=True):
        canvas.preflight()
        require(qa.actions.rotation is rotation and driver.canvas.SIZE == (500, 1055), "Profil diferit.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, user, messages):
            try:
                exercise(owner, user)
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
        sys.exit("Utilizare — android_canvas_expiry.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M062 · sesiune mobilă revocată, editor ascuns, o versiune privată, ieșire verificată.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M062", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
