"""M012 · verify private budget isolation during Android session revocation and reauthentication."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import socket
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("conflict", Path(__file__).with_name("android-budget-conflict.py"))
conflict = module_from_spec(spec)
spec.loader.exec_module(conflict)
summary, c, qa, require = conflict.summary, conflict.c, conflict.qa, conflict.require
PREFERENCES = sys.argv[2:] == ["preferences"]
SUMMARY = sys.argv[2:] == ["summary"]
FRAME = "M014" if SUMMARY else "M013" if PREFERENCES else "M012"
PAGE = summary.prefs.SUMMARY if SUMMARY else summary.prefs.PAGE if PREFERENCES else summary.ROWS[2][0]
CONCURRENT = sys.argv[2:] == ["conflict"]
LOCAL = ("50.001", "RON", ["Grădină", "Tradițional"])
login, rotation, local = c.login, c.rotation, c.local


def sessions(owner, user):
    profile = qa.api._request(owner, "/me")["user"]
    require(profile["id"] == user and profile["email"] == local.EMAIL, "Identitate de test incorectă.")
    rows = qa.api._request(owner, "/me/sessions")
    current, = [r for r in rows if r["current"] is True]
    return str(UUID(current["id"])), [r for r in rows if r["current"] is False]


def exercise(owner, user, port):
    c.step(f"{FRAME} · modificări înainte de expirare")
    initial, others = sessions(owner, user)
    require(not others, "Sesiune suplimentară la pornire.")
    with rotation.reverse(port):
        c.sign_in()
        base, draft = summary.prepare(owner)
        if SUMMARY:
            summary.reopen()
            label = "Permite serviciului AI să folosească detaliile evenimentului pentru plan"
            rotation.tap(c.controls(label))
            summary.prefs.check_box(c.controls(label), True)
        elif PREFERENCES:
            rotation.tap(summary.reopen()[3])
            summary.prefs.page(True)
            c.click(summary.prefs.CHECKS[0])
            nodes = c.screen(PAGE)
            for i, key in enumerate(summary.prefs.CHECKS):
                summary.prefs.check_box(c.visible_control(nodes, key), i in (0, 3))
        else:
            rotation.tap(summary.reopen()[2])
            field, = rotation.fields(c.screen(PAGE))
            require(field.get("text") == "50.000", "Estimare inițială diferită.")
            rotation.tap(field)
            local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL", "KEYCODE_1")
            c.click("Tradițional")
            conflict.editor(*LOCAL)
        c.capture(f"{FRAME}-expiry-edit")
        activity = rotation.activity()
        local.shell("input", "keyevent", "KEYCODE_HOME")
        c.sleep(2)
        require(b"mStopped=true" in local.shell("dumpsys", "activity", login.roles.ENTRY),
                "Aplicația este încă activă.")
        current, (mobile,) = sessions(owner, user)
        target = str(UUID(mobile["id"]))
        require(initial == current and current != target and "Android" in (mobile.get("userAgent") or ""),
                "Sesiunea Android nu aparține contului de test.")
        qa.api._request(owner, "/me/sessions/" + target, method="DELETE", expected=204,
                        csrf=qa.workspace.csrf(owner))
        require(sessions(owner, user) == (initial, []), "Sesiune Android încă activă.")
        summary.audit(owner, base, draft)

    c.step(f"{FRAME} · verificarea protecției înainte și după refuz")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(12)
        c.sleep(7)
        require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH), "Reluare eșuată.")
        require(select.select([listener], [], [], 10)[0], "Revalidare absentă.")
        waiting = rotation.snapshot()
        loading = "Se încarcă evenimentele…"
        require(any(n.get("text") == loading for n in waiting) and all(n.get(k, "") in ("", loading)
                for n in waiting for k in ("text", "content-desc", "hint")), "Date vizibile fără validare.")
        qa.actions.exchange(listener, "GET", "workspaces", 401)
        c.note("revoked", status=401, hidden=True)
        switch = qa.recheck.revoked.expired_form(listener)
        require(rotation.activity() == activity, "Activitatea s-a schimbat.")
        c.capture(f"{FRAME}-expiry-protected")
        qa.actions.quiet(listener)
        if sys.argv[2:] == ["switch"]:
            c.step("M012 · abandonarea schiței locale la schimbarea contului")
            rotation.tap(switch)
            for restart in (False, True):
                if restart:
                    c.launch()
                    rotation.tap(login.welcome())
                nodes, _, _ = qa.actions.form(remember=True, address="")
                qa.recheck.revoked.confirmed_ui._login(nodes, baseline=True)
                require(not any(value in n.get(k, "") for n in nodes for k in ("text", "content-desc")
                                for value in (c.TITLE, "50.001", "Grădină", "Tradițional", local.EMAIL)),
                        "Date rămase în formularul de conectare.")
                login.qa.no_saved_session()
                qa.actions.quiet(listener)
                c.capture("M012-expiry-restart" if restart else "M012-expiry-switch")
            summary.audit(owner, base, draft)
            require(sessions(owner, user) == (initial, []), "Sesiune creată fără conectare.")
            return

    if CONCURRENT:
        c.step("M012 · versiune nouă înainte de reautentificare")
        draft = conflict.concurrent_save(owner, base, draft)
    c.step(f"{FRAME} · reconectare și verificarea schiței")
    with rotation.reverse(port):
        nodes = rotation.snapshot()
        password, = rotation.fields(nodes)
        require(password.get("password") == "true", "Editor de parolă absent.")
        local.type_at(*c.intents.center(password), local.PASSWORD)
        c.sleep(1.6)
        nodes = rotation.snapshot()
        password, = rotation.fields(nodes)
        require(password.get("text") in {mask * len(local.PASSWORD) for mask in "•●*"}, "Parolă vizibilă.")
        rotation.tap(qa.actions.button(nodes, qa.actions.LOGIN))
        if CONCURRENT:
            _, dialog = c.intents.wait_for(local, "TextView", "Verifică datele", timeout=25)
            message, = [n for n in dialog if n.get("resource-id") == "android:id/message"]
            require(message.get("text") == "Datele s-au schimbat pe server. Reîncărcarea înlocuiește modificările locale.",
                    "Avertismentul privind pierderea modificărilor lipsește.")
            c.capture("M012-expiry-warning")
            summary.audit(owner, base, draft)
            c.dialog_button("Anulează")
        _, nodes = c.intents.wait_for(local, "TextView", PAGE, timeout=25)
        labels = {n.get("text") for n in nodes}
        c.note("return", editor=PAGE in labels, home=summary.prefs.VERIFY in labels)
        if SUMMARY:
            summary.summary()
            summary.prefs.check_box(c.controls(label), False)
        elif PREFERENCES:
            for i, key in enumerate(summary.prefs.CHECKS):
                summary.prefs.check_box(c.visible_control(nodes, key), i in (0, 3))
        else:
            conflict.editor(*LOCAL)
        c.capture(f"{FRAME}-expiry-return")
        current, (replacement,) = sessions(owner, user)
        require(initial == current and replacement["id"] != target, "Sesiune nouă absentă.")
        summary.audit(owner, base, draft)
        if CONCURRENT:
            c.step("M012 · refuzul suprascrierii și reîncărcarea explicită")
            conflict.conflict("M012-expiry-retry")
            c.dialog_button("Reîncarcă")
            rotation.tap(conflict.server_row())
            conflict.editor(*conflict.SERVER)
            c.capture("M012-expiry-server")
            summary.audit(owner, base, draft)
        c.failure_logout()
        login.qa.no_saved_session()
        require(sessions(owner, user) == (initial, []), "Deconectare neconfirmată.")


def run():
    summary.w.installed_apk()
    with qa.private_api(journey=True):
        rotation.preflight(summary.HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "Serviciu privat neidentificat.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, user, messages):
            try:
                exercise(owner, user, port)
                require(qa.inbox(local.EMAIL) == messages, "Email suplimentar.")
            except (Exception, SystemExit):
                try:
                    with rotation.reverse(port):
                        c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M012 · expirare și conflict, anulare, refuz și reîncărcare fără suprascriere." if CONCURRENT
              else "PASS M012 · expirare, schimbare cont și repornire fără date private." if sys.argv[2:] == ["switch"]
              else "PASS M014 · sesiune nouă, rezumat recitit fără acord implicit." if SUMMARY
              else f"PASS {FRAME} · expirare, sesiune nouă, editări locale recuperate și schiță neschimbată.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print(f"FAIL {FRAME}", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
