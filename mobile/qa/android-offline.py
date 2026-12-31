#!/usr/bin/env python3
"""M041 pe localQa. Oprim doar redirecționarea proprie către releul NestJS."""
from contextlib import ExitStack, contextmanager
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import hashlib
import select
import signal
import struct
import socket
import subprocess
from time import sleep
import sys
import traceback

sys.dont_write_bytecode = True
from android_changed_actions import _isolated
from android_profiles import _layout as ui

spec = spec_from_file_location("expired", Path(__file__).with_name("android-expired-session.py"))
expired = module_from_spec(spec)
spec.loader.exec_module(expired)
reset, login, actions, p = expired.reset, expired.login, expired.actions, expired.persistence
local, rotation, require, roles = reset.local, reset.rotation, reset.require, login.roles
TITLE = "Nu ai conexiune"
INFO = "Verifică internetul și încearcă din nou."
RETRY = "Încearcă din nou"
AGAIN = "Conexiunea lipsește în continuare."
BUSY = "Se verifică…"
BASE = (500, 1055)
stage = "precondiții"


@contextmanager
def disconnected(session):
    listener = session.listener
    _isolated(reset, listener)
    local.adb("reverse", "--remove", rotation.DEVICE_PORT)
    try:
        rotation.port_free()
        yield
        rotation.port_free()
    finally:
        local.adb("reverse", "--no-rebind", rotation.DEVICE_PORT, f"tcp:{listener.getsockname()[1]}")
        _isolated(reset, listener)


def unchanged(session):
    require(session.saved and p.preference() == session.saved, "Sesiune schimbată în lipsa rețelei.")
    actions.quiet(session)


def frame(session):
    _, nodes = reset.intents.wait_for(local, "Button", RETRY, timeout=16)
    expired.recheck.no_event_data(nodes, login.EMPTY)
    texts = [" ".join(n.get("text", "").split()) for n in nodes]
    require(all(texts.count(label) == 1 for label in (TITLE, RETRY, INFO))
            and set(texts) <= {"", TITLE, INFO, RETRY}
            and all(n.get("content-desc", "") in ("", "Sarbato") for n in nodes)
            and not rotation.fields(nodes), "Texte, identitate sau editor M041 incorecte.")
    button = actions.button(nodes, RETRY)
    require([n for n in nodes if n.get("clickable") == "true"] == [button]
            and button.get("focusable") == "true", "Acțiune M041 absentă, ambiguă sau fără focus.")
    x, y, r, b = ui.bounds(button.attrib)
    require(0 <= x < 250 < r <= 500 and 0 <= y < 885 < b <= 1025 and min(r-x, b-y) >= 60,
            "Țintă M041 în afara reperului sau sub 48 dp.")
    reset.qa.ime.ime(False)
    expired.foreground(roles.ENTRY)
    unchanged(session)
    return button


def repeat_offline(tap, target, size=BASE):
    # Nu scoatem de pe AVD niciun eveniment de accesibilitate, numai verdictul.
    command = ("timeout -k 1 5 uiautomator events 2>/dev/null | "
               "grep -F 'TYPE_NOTIFICATION_STATE_CHANGED' | "
               f"grep -F '{local.PKG}' | grep -Fq '{AGAIN}' && echo OK")
    with subprocess.Popen(["adb", "-s", local.SERIAL, "exec-out", command],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as reader:
        sleep(1.5)
        tap()
        sleep(.6)
        capture(target / "again.png", size)
        require(reader.communicate(timeout=9)[0].strip() == b"OK", "Toast absent la reluare.")


def capture(path, size=BASE):
    data = local.adb("exec-out", "screencap", "-p")
    require(data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", data[16:24]) == size,
            "Profil de captură M041 incorect.")
    with path.open("xb") as file:
        file.write(data)


def events(session):
    nodes = rotation.await_screen(login.EMPTY)
    require(any(n.get("text") == expired.recheck.workspace.LIST for n in nodes),
            "Lipsește lista contului gol.")
    unchanged(session)
    return actions.button(nodes, "Deconectare")


def retry(session, button, *, compact_target=None):
    global stage
    stage = "retry numai GET"
    unchanged(session)
    if compact_target is None:
        rotation.tap(button)
    else:
        import android_offline_checks as checks
        checks.compact_tap(button)
    for path in (("workspaces",) if session.revoked else ("workspaces", "me")):
        require(select.select([session], [], [], 12)[0], "Cerere de citire absentă.")
        nodes = rotation.snapshot()
        expired.recheck.no_event_data(nodes, login.EMPTY)
        busy = actions.button(nodes, BUSY)
        require(busy.get("enabled") == "false" and not rotation.fields(nodes),
                "Buton de reluare activ în timpul citirii.")
        if compact_target is not None:
            _, boxes = checks.frame(TITLE, INFO, BUSY, checks.COMPACT_SIZE, pending=nodes)
            require(BUSY in boxes, "Butonul ocupat nu e complet vizibil la 150%.")
            capture(compact_target / f"pending-{path}.png", checks.COMPACT_SIZE)
        # Al doilea tap în timpul cererii nu trebuie să producă încă o reluare.
        if path == "workspaces":
            if compact_target is None:
                local.tap(250, 885)
            else:
                checks.compact_tap(boxes[BUSY])
        actions.exchange(session, "GET", path, 401 if session.revoked else 200, cookie=session.cookie)
    actions.quiet(session)
    if session.revoked:
        reset.intents.wait_for(local, "TextView", expired.TITLE)
        expired.frame(session.listener, actions.active_entry(), 0)
        print("PASS M041 — după DELETE cu răspuns pierdut, numai GET /workspaces 401 → M039, sesiune eliminată.", flush=True)
        return None
    logout = events(session)
    print("PASS M041 — buton inactiv în curs, GET /workspaces și /me 200, aceeași sesiune, fără altă cerere.", flush=True)
    return logout


def compact_recovery(session, process, task, target):
    global stage
    import android_offline_checks as checks

    stage = "M041 · revenire fără conexiune pe compact"
    require(ui.display() == checks.BASE, "Profil inițial M041 incorect.")
    # Restabilim conexiunea înainte de a ieși din profilul compact.
    with ExitStack() as stack:
        with disconnected(session):
            expired.recheck.resume(session, process, task)
            frame(session)
            capture(target / "android.png")
            stack.enter_context(checks.profile("compact"))
            button = checks.compact_button(TITLE, INFO, RETRY)
            unchanged(session)
            capture(target / "compact-150.png", checks.COMPACT_SIZE)
            stage = "M041 · a doua eroare la 150%"
            repeat_offline(lambda: checks.compact_tap(button), target, checks.COMPACT_SIZE)
            button = checks.compact_button(TITLE, INFO, RETRY)
            unchanged(session)
            print(f"PASS M041 — compact 150%, eroare anunțată și buton disponibil {button}.", flush=True)
        require(checks.compact_button(TITLE, INFO, RETRY) == button,
                "Butonul de reîncercare s-a mutat după reconectare.")
        logout = retry(session, button, compact_target=target)
        require(ui.display() == checks.COMPACT and logout.get("enabled") == logout.get("clickable") == "true",
                "Profil schimbat sau deconectare indisponibilă după reconectare.")
        stage = "M041 · deconectare pe compact"
        checks.compact_tap(ui.bounds(logout.attrib))
        actions.exchange(session, "GET", "auth/csrf", 200, cookie=session.cookie)
        actions.exchange(session, "DELETE", "auth/session", 204, cookie=session.cookie)
        session.revoked = True
        rotation.await_screen(login.WELCOME)
        reset.qa.no_saved_session()
        actions.quiet(session)
    require(ui.display() == checks.BASE, "Profilul inițial nu a fost restaurat.")
    login.welcome()
    actions.quiet(session)
    print("PASS M041 — reconectare și deconectare 204 la 150%, profil restaurat.", flush=True)


def uncertain(session, logout):
    global stage
    stage = "DELETE confirmat de API, răspuns întrerupt"
    rotation.tap(logout)
    actions.exchange(session, "GET", "auth/csrf", 200, cookie=session.cookie)
    # Releul validează cererea și statusul 204 real. Android nu primește răspunsul.
    class DropResponse:
        def accept(self):
            client, peer = session.accept()
            client.sendall = lambda _: None
            return client, peer

    actions.exchange(DropResponse(), "DELETE", "auth/session", 204, cookie=session.cookie)
    session.revoked = True
    actions.quiet(session)


def logout_problem(session, logout, revoked):
    global stage
    if revoked:
        uncertain(session, logout)
    with disconnected(session):
        stage = "deconectare incertă și Reîncarcă"
        if not revoked:
            rotation.tap(logout)
        reload_button, nodes = reset.intents.wait_for(local, "Button", "Reîncarcă", timeout=16)
        require(any(n.get("text") == "Nu am putut confirma deconectarea." for n in nodes),
                "Nu a fost indicată deconectarea incertă.")
        unchanged(session)
        rotation.tap(reload_button)
        button = frame(session)
        print("PASS M041 — deconectare neconfirmată, Reîncarcă → M041.", flush=True)
    return retry(session, button)


def exercise(session, user_id, target, mode):
    global stage
    stage = "M018 → lista goală"
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *roles.LAUNCH), "Pornire eșuată.")
    rotation.tap(login.welcome())
    login.enter_email()
    process, task = p.pid(), p.task()
    actions.login(session, local.PASSWORD, remember=True, status=200)
    expired.reads(session, user_id)
    events(session)
    if mode == "compact":
        compact_recovery(session, process, task, target)
        reset.qa.no_saved_session()
        require(not p.preference(), "Sesiune reziduală.")
        return
    with disconnected(session):
        stage = "restaurare fără conexiune"
        if mode == "actions":
            p.background_kill(process, task)
            require(b"Status: ok" in local.shell("am", "start", "-W", *roles.LAUNCH)
                    and p.pid() and p.pid() != process and p.task() == task, "Restaurare la rece neconfirmată.")
            process = p.pid()
            print("PASS M041 — proces nou în taskul inițial fără reverse.", flush=True)
        else:
            expired.recheck.resume(session, process, task)
        frame(session)
        capture(target / "android.png")
        stage = "HOME pe M041"
        expired.recheck.resume(session, process, task)
        button = frame(session)
        capture(target / "resumed.png")
        print("PASS M041 — restaurare offline, HOME și revenire fără date private sau IME.", flush=True)
        if mode == "reference":
            stage = "Înapoi și restaurare la rece din M002"
            roles.key("BACK")
            enter = login.welcome()
            unchanged(session)
            rotation.tap(enter)
            button = frame(session)
            print("PASS M041 — Înapoi la M002, reintrare fără conexiune, sesiune memorată intactă.", flush=True)
        if mode in ("actions", "revoked"):
            stage = "a doua eroare"
            repeat_offline(lambda: rotation.tap(button), target)
            button = frame(session)
            print("PASS M041 — noua încercare offline afișează a doua eroare.", flush=True)
        if mode in ("layout", "profiles", "accessibility"):
            import android_offline_checks as checks
            for stage in (("accessibility", "layout") if mode == "profiles" else (mode,)):
                getattr(checks, stage)(target, TITLE, INFO, RETRY)
                button = frame(session)
    logout = retry(session, button)
    if mode in ("actions", "revoked"):
        logout = logout_problem(session, logout, mode == "revoked")
    if logout is not None:
        stage = "deconectare explicită"
        rotation.tap(logout)
        actions.exchange(session, "GET", "auth/csrf", 200, cookie=session.cookie)
        actions.exchange(session, "DELETE", "auth/session", 204, cookie=session.cookie)
        session.revoked = True
        login.welcome()
        print("PASS M041 — logout explicit 204, revenire M002.", flush=True)
    reset.qa.no_saved_session()
    require(not p.preference(), "Sesiune reziduală.")


def check_apk():
    global stage
    apk = Path("mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk")
    package = local.shell("pm", "path", local.PKG).strip().removeprefix(b"package:")
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    require(package.endswith(b"/base.apk") and local.shell("sha256sum", package.decode()).split()[0] == digest.encode(),
            "APK diferit de localQa.")
    print("M041 localQa SHA-256", digest, flush=True)


def cleanup(port):
    """Recover the synthetic organizer via the app after relay termination."""
    check_apk()
    routes = local.adb("reverse", "--list").strip().splitlines()
    require(1024 < port < 65536 and len(routes) == 1 and
            routes[0].split()[-2:] == [b"tcp:4000", f"tcp:{port}".encode()], "Alt releu.")
    with socket.socket() as stale:
        stale.bind(("127.0.0.1", port))
        local.adb("reverse", "--remove", rotation.DEVICE_PORT)
    rotation.preflight()
    if p.preference():
        with expired.membership.private_api(), socket.create_server(("127.0.0.1", 0)) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(16)
            require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *roles.LAUNCH), "Pornire QA.")
            rotation.tap(login.welcome())
            actions.exchange(listener, "GET", "workspaces", 200)
            actions.exchange(listener, "GET", "me", 200)
            nodes = rotation.await_screen(login.EMPTY)
            rotation.tap(actions.button(nodes, "Deconectare"))
            actions.exchange(listener, "GET", "auth/csrf", 200)
            actions.exchange(listener, "DELETE", "auth/session", 204)
            login.welcome()
            print("PASS M041 — deconectare din aplicație după întrerupere, 204.", flush=True)
    reset.qa.no_saved_session()
    rotation.port_free()
    print("PASS M041 — fără sesiune localQa sau reverse.", flush=True)


def run(out, mode):
    check_apk()
    target = out / mode if (out / "android.png").exists() else out
    target.mkdir(parents=True, exist_ok=True)
    require(not any(target.iterdir()), "Directorul de captură este ocupat.")
    with reset.private_relay() as listener:
        _isolated(reset, listener)
        require(not p.preference() and expired.ADDRESS == local.EMAIL == actions.ADDRESS
                and expired.recheck.rotation is p.rotation is actions.rotation is rotation,
                "Sesiune preexistentă sau client QA incorect.")
        stage = "cont QA verificat prin Mailpit"
        user_id, messages = expired.register()
        session = expired.ExpirySession(listener)
        try:
            exercise(session, user_id, target, mode)
            require(expired.membership.inbox(expired.ADDRESS) == messages, "A apărut altă livrare.")
            _isolated(reset, listener)
        except BaseException:
            if session.cookie:
                try:
                    login.stop_localqa()
                finally:
                    p.cleanup(session, None)
            raise
        finally:
            session.cookie = session.saved = None
    print(f"PASS M041 — {mode}, fără sesiune rămasă.", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "cleanup":
        cleanup(int(sys.argv[2]))
        sys.exit(0)
    if len(sys.argv) != 3 or sys.argv[2] not in ("reference", "actions", "profiles", "layout", "accessibility", "revoked", "compact"):
        sys.exit("Utilizare — android-offline.py DIRECTOR reference|actions|profiles|layout|accessibility|revoked|compact")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(Path(sys.argv[1]), sys.argv[2])
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        lines = " ".join(f"{Path(f.filename).name}#{f.lineno}"
                         for f in traceback.extract_tb(error.__traceback__)[-5:])
        sys.exit(f"FAIL M041 — {stage} ({type(error).__name__}, {lines})")
