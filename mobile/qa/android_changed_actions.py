"""M035 după reference() — acțiuni locale, fără capturi sau transmitere la API."""
import os
import secrets
from time import monotonic, sleep

ADDRESS = "ana@example.com"
BANNER = "Parola a fost schimbată. Conectează-te din nou."


def _isolated(reset, listener):
    host, port = listener.getsockname()
    routes = reset.local.adb("reverse", "--list").splitlines()
    reset.require(host == "127.0.0.1" and port not in (4000, reset.rotation.API[1])
                  and any(line.split()[-2:] == [b"tcp:4000", f"tcp:{port}".encode()] for line in routes),
                  "Portul localQa nu duce la socketul de întrerupere.")
    reset.actions.quiet(listener)


def _back(reset, listener, original):
    roles = reset.login.roles
    reset.require(reset.actions.active_entry() == original, "M035 nu este activ înainte de Înapoi.")
    reset.qa.ime.ime(False)
    roles.key("BACK")
    marker = b"Local Activity " + original + b" State:"
    deadline = monotonic() + 5
    while marker in reset.local.shell("dumpsys", "activity", roles.ENTRY):
        reset.require(monotonic() < deadline, "Înapoi nu a închis M035.")
        sleep(.2)
    reset.actions.quiet(listener)
    history = reset.local.shell("dumpsys", "activity", "activities")
    records = [line for line in history.splitlines() if b"Hist" in line and b"ActivityRecord{" in line]
    reset.require(records and not any(reset.share.TARGET.encode() in line for line in records)
                  and b"mResumed=true" not in reset.local.shell("dumpsys", "activity", reset.share.TARGET),
                  "M034 a rămas în stivă sau a revenit după Înapoi.")
    reset.qa.no_saved_session()
    reset.actions.quiet(listener)


def exercise(reset, listener):
    """Primește direct socketul private_relay, fără proxy sau sesiune autentificată."""
    actions, require = reset.actions, reset.require
    require(not os.getenv("ADB_TRACE") and reset.local.PKG == "ro.sarbato.mobile.localqa"
            and reset.local.SERIAL == "emulator-5580" and reset.SUCCESS == BANNER,
            "Configurație M035 incorectă.")
    _isolated(reset, listener)
    keys = reset.membership.recheck.load("android-login-keyboard-errors")
    wait_focus = reset.membership.recheck.load("android-login-keyboard-submit").wait_focus
    errors, ui, login = keys.errors, keys.ui, keys.login
    require(keys.ADDRESS == ADDRESS and ui.SERIAL == reset.local.SERIAL and ui.PKG == reset.local.PKG,
            "Adresă sau destinație incorectă.")
    original = actions.active_entry(editor_id=202)
    secret = "Qa7" + secrets.token_hex(4)

    def form(*, checked=True, missing=False, filled=False, revealed=False):
        nodes = ui.snapshot() if revealed else errors.full_form()
        require(actions.active_entry() == original, "Nu s-a păstrat instanța M035.")
        fields = reset.rotation.fields(nodes)
        require([n["content-desc"] for n in fields] == [keys.EMAIL, keys.PASSWORD]
                and fields[0]["text"] == ADDRESS and fields[0]["password"] == "false"
                and all(n["enabled"] == "true" for n in fields), "Editoare sau adresă M035 incorecte.")
        email, password = fields
        expected = {secret} if revealed else {c * (len(secret) if filled else 0) for c in "•●*"}
        require(password["password"] == ("false" if revealed else "true") and password["text"] in expected,
                "Conținut sau mască incorectă în Parolă.")
        eye = login.control(nodes, "ImageButton", "Ascunde parola" if revealed else "Arată parola")
        remember = login.control(nodes, "CheckBox", actions.REMEMBER)
        texts = [n["text"] for n in nodes if n["class"] == "android.widget.TextView"]
        require(remember["checked"] == str(checked).lower() and texts.count(BANNER) == 1
                and texts.count(errors.MISSING) == int(missing) and "sau" not in texts
                and not ui.find(nodes, "Button", ui.SIGNUP), "Stare, banner sau validare incorectă pe M035.")
        if missing:
            require(password["focused"] == "true", "Validarea nu a focalizat Parolă.")
            errors.inline_spacing(nodes, ui.find(nodes, "TextView", errors.MISSING), email, password, remember, eye)
        return nodes, remember, eye

    nodes, remember, _ = form()
    reset.rotation.tap(remember)
    nodes, _, _ = form(checked=False)
    for label, open_page, back in ((actions.RESET_OPEN, actions.open_reset, actions.RESET_BACK),
                                   (actions.MAGIC_OPEN, actions.open_magic, actions.USE_PASSWORD)):
        origin, *_, child = open_page(listener, login.control(nodes, "Button", label), ADDRESS)
        require(origin == original, "Formularul de adresă nu a pornit din M035.")
        reset.rotation.tap(actions.button(child, back))
        actions.quiet(listener)
        nodes, _, _ = form(checked=False)
    print("PASS M035 — M032 și M029, întoarcere cu adresa păstrată și memorarea debifată.", flush=True)

    reset.rotation.tap(login.control(nodes, "Button", actions.LOGIN))
    actions.quiet(listener)
    form(checked=False, missing=True)
    actions.quiet(listener)
    # Editorul gol este deja focalizat. Helperul scrie valoarea sintetică prin stdin.
    wait_focus(reset.login.roles.ENTRY)
    require(actions.active_entry() == original, "Instanță schimbată înainte de editare.")
    keys.keyboard.enter(secret)
    sleep(1.8)
    _, remember, _ = form(checked=False, filled=True)
    reset.rotation.tap(remember)
    _, _, eye = form(filled=True)
    reset.rotation.tap(eye)
    try:
        form(filled=True, revealed=True)
        ui.shell("cmd", "statusbar", "expand-notifications")
        wait_focus("NotificationShade")
        require(actions.active_entry() == original, "M035 a fost înlocuit sub panoul de notificări.")
    finally:
        ui.shell("cmd", "statusbar", "collapse")
    wait_focus(reset.login.roles.ENTRY)
    nodes, _, _ = form(filled=True)
    print("PASS M035 — validare locală, memorare rebifată, afișare și remascare la notificări.", flush=True)

    _isolated(reset, listener)
    reset.qa.no_saved_session()
    timeout = listener.gettimeout()
    try:
        reset.rotation.tap(login.control(nodes, "Button", actions.LOGIN))
        # Verifică ruta, adresa, parola și remember=true în RAM. Închide fără răspuns.
        keys.interrupt(listener, secret)
    finally:
        listener.settimeout(timeout)
    actions.dismiss(errors.UNCERTAIN)
    actions.quiet(listener)
    form(filled=True)
    reset.share.check_history(secret)
    _back(reset, listener, original)
    print("PASS M035 — un POST întrerupt local, dialog incert, fără retry sau sesiune, Înapoi fără M034.",
          flush=True)
