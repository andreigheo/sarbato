"""M035 localQa — opțiunea de memorare debifată înainte de resetare."""
import os
import re

from android_changed_actions import BANNER, _isolated


def exercise(reset, listener):
    """Primește M035 gol după resetarea reală, în același private_relay()."""
    local, actions, require = reset.local, reset.actions, reset.require
    host, port = reset.rotation.API
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and host == "127.0.0.1" and port != 4000
            and reset.api._BASE == f"http://{host}:{port}/api/v1"
            and local.EMAIL == actions.ADDRESS == reset.login.ADDRESS
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD), "Configurație M035 incorectă.")
    _isolated(reset, listener)
    instance = actions.active_entry(editor_id=202)

    def form(address):
        nodes, password, remember = actions.form(remember=False, address=address)
        email, _ = reset.rotation.fields(nodes)
        require(actions.active_entry() == instance and sum(n.get("text") == BANNER for n in nodes) == 1
                and email.get("enabled") == password.get("enabled") == remember.get("enabled") == "true"
                and email.get("password") == "false" and actions.button(nodes, actions.LOGIN).get("enabled") == "true",
                "Formularul M035 nu mai este disponibil în aceeași instanță.")
        reset.qa.no_saved_session()
        actions.quiet(listener)
        return email, password

    email, password = form("")
    require(password.get("text") == "", "Parola nu este goală după resetare.")
    local.type_at(*reset.intents.center(email), local.EMAIL)
    _, password = form(local.EMAIL)
    require(password.get("text") == "", "Parolă precompletată după introducerea adresei.")

    # Session respinge un cookie la cererea inițială. login verifică formularul
    # înainte de apăsare, corpul exact, INVALID_CREDENTIALS și absența Set-Cookie.
    session = reset.login.persistence.Session(listener)
    try:
        actions.login(session, local.PASSWORD, remember=False, status=401)
        actions.invalid_credentials(session, remember=False, length=len(local.PASSWORD),
                                    banner=BANNER, edit_email=True)
        _, password = form(local.EMAIL)
        masks = {c * len(local.PASSWORD) for c in "•●*"}
        require(not session.cookie and password.get("text") in masks | {""},
                "Sesiune sau parolă vizibilă după refuz.")
        reset.share.check_history(local.PASSWORD)
        _isolated(reset, listener)
    finally:
        if session.cookie:
            session.revoke()
            session.cookie = None
    print("PASS M035 — memorare debifată, un POST remember=false, 401 INVALID_CREDENTIALS, "
          "fără sesiune sau cerere suplimentară.", flush=True)
