"""M035 localQa — reconectare din EntryActivity după resetarea reală M034."""
import os
import re
import subprocess
from time import sleep


BANNER = "Parola a fost schimbată. Conectează-te din nou."


def _submit(reset, session, value, status):
    actions, local, rotation = reset.actions, reset.local, reset.rotation
    _, field, _ = actions.form()
    rotation.tap(field)
    sleep(.4)
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        reset.login.roles.key("BACK")
    _, field, _ = actions.form()
    reset.require(field.get("focused") == field.get("enabled") == "true",
                  "Editorul protejat M035 nu are focus.")
    if field.get("text"):
        reset.require(status == 200 and field.get("text") in {c * len(local.PASSWORD) for c in "•●*"},
                      "Conținut neașteptat în editorul M035.")
        local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(local.PASSWORD)))
        _, field, _ = actions.form()
        reset.require(not field.get("text") and field.get("focused") == "true",
                      "Parola veche nu s-a șters.")

    # Comandă fixă. Pe dispozitiv, input primește câte o tastă, fără parola în argv.
    subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T",
                    'while IFS= read -r ch; do input text "$ch" </dev/null || exit 1; done'],
                   input=("\n".join(value) + "\n").encode("ascii"), check=True, timeout=20,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sleep(1.7)
    nodes, field, _ = actions.form()
    reset.require(field.get("text") in {c * len(value) for c in "•●*"}, "Mascare M035 incorectă.")
    actions.quiet(session)
    rotation.tap(actions.button(nodes, actions.LOGIN))
    actions.exchange(session, "POST", "auth/sessions", status,
                     {"email": local.EMAIL, "password": value, "remember": True})


def exercise(reset, listener, user_id, password):
    """Apel după submit_reset(..., status=200), în același private_relay()."""
    login, actions, local = reset.login, reset.actions, reset.local
    rotation, require, persistence = reset.rotation, reset.require, login.persistence
    host, port = rotation.API
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and host == listener.getsockname()[0] == "127.0.0.1" and port != 4000
            and reset.api._BASE == f"http://{host}:{port}/api/v1"
            and local.EMAIL == login.ADDRESS == actions.ADDRESS
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD)
            and re.fullmatch(r"Qa[a-z]{16}[0-9]", password) and user_id,
            "M035 necesită contul sintetic și releul privat M034.")

    nodes, field, _ = actions.form(remember=True, address="")
    email, _ = rotation.fields(nodes)
    texts = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"]
    labels = {n.get(key, "").strip().casefold() for n in nodes for key in ("text", "content-desc")}
    require(texts.count(BANNER) == texts.count(login.TITLE) == 1
            and not labels.intersection({"sau", "nu ai cont?", login.SIGNUP.casefold(), actions.BANNER.casefold()})
            and not field.get("text") and email.get("enabled") == field.get("enabled") == "true"
            and email.get("password") == "false", "Formular inițial M035 incorect.")
    for label in (actions.RESET_OPEN, actions.LOGIN, actions.MAGIC_OPEN):
        require(actions.button(nodes, label).get("enabled") == "true", "Acțiune M035 inactivă.")
    instance = actions.active_entry()
    process = persistence.pid()
    reset.qa.no_saved_session()
    actions.quiet(listener)
    local.type_at(*reset.intents.center(email), local.EMAIL)

    session = persistence.Session(listener)
    try:
        _submit(reset, session, local.PASSWORD, 401)
        actions.invalid_credentials(session, remember=True, length=len(local.PASSWORD), banner=BANNER)
        require(not session.cookie and not persistence.preference() and actions.active_entry() == instance,
                "Sesiune sau schimbare de activitate după refuzul parolei vechi.")
        actions.quiet(session)
        _submit(reset, session, password, 200)
        identity, logout = login.read_account(session, process)
        require(identity == user_id, "Alt cont după schimbarea parolei.")
        rotation.tap(logout)
        actions.exchange(session, "GET", "auth/csrf", 200)
        actions.exchange(session, "DELETE", "auth/session", 204)
        session.revoked = True
        login.read_identity(session, logged_out=True)
        actions.quiet(session)
        reset.qa.no_saved_session()
        require(not persistence.preference(), "Sesiune rămasă după logout M035.")
        for marker in (local.PASSWORD, password):
            reset.share.check_history(marker)
    except BaseException:
        if session.cookie:
            try:
                login.stop_localqa()
            finally:
                persistence.cleanup(session, None)
        raise
    finally:
        session.cookie = session.saved = None
