#!/usr/bin/env python3
"""M202 · Gboard, revenire din permisiuni și anulare cu două conturi locale Test Mobil."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("management", Path(__file__).with_name("android-team-management-flow.py"))
m = module_from_spec(spec)
spec.loader.exec_module(m)
keyboard = m.team.load("android-login-keyboard-profiles")
ime, c, qa, require = keyboard.ime, m.c, m.qa, m.require
SIZE = (500, m.HEIGHT)


def form(value):
    nodes = c.screen("Invită un coleg")
    field, = m.rotation.fields(nodes)
    role, = [n for n in nodes if n.get("class") == "android.widget.Spinner"]
    action = c.visible_control(nodes, "Verifică accesul")
    require(field.get("text") == value and any(n.get("text") == c.TITLE for n in nodes)
            and any(n.get("text") == m.ROLE for n in role.iter("node")) and action is not None,
            "M202 — email, rol, eveniment sau comandă diferită.")
    edge = 0
    for label, node in (("email", field), ("role", role), ("verify", action)):
        edge = m.target(node, label, edge)
    return field, ime.bottom([n.attrib for n in nodes])


def edit():
    c.step("M202 · editare cu Gboard și revenire")
    field, full = form("")
    saved = ime.shell("settings", "get", "secure", ime.SETTING)
    gboard = keyboard.layout.GBOARD
    require(saved == "0" and ime.SERIAL == m.local.SERIAL and ime.PKG == m.local.PKG
            and ime.shell("settings", "get", "secure", "default_input_method").startswith(gboard),
            "Profil local sau Gboard incorect.")
    try:
        ime.shell("settings", "put", "secure", ime.SETTING, "1")
        m.rotation.tap(field)
        for _ in range(40):
            c.sleep(.25)
            if 0 < keyboard.keyboard_top(SIZE) < full - ime.TARGET:
                break
        else:
            raise RuntimeError("Gboard nu s-a deschis.")
        nodes = ime.snapshot()
        email = ime.find(nodes, "EditText")
        require(ime.reachable(nodes, email) and email["focused"] == "true" and gboard in ime.ime(True),
                "Editorul de email nu este activ deasupra Gboard.")
        # A local syntax error must leave focus in the editor, without navigating.
        m.rotation.enter(email, "x")
        nodes = ime.focused("x", full)
        ime.tap(nodes, "Button", "Verifică accesul")
        error = "Introdu o adresă de email validă."
        invalid = c.screen(error)
        field_error, = m.rotation.fields(invalid)
        require(field_error.get("focused") == "true" and field_error.get("text") == "x"
                and not any(n.get("text") == "Permisiuni" for n in invalid),
                "M202 — emailul invalid nu a păstrat formularul și focalizarea.")
        m.capture("M202-invalid")
        ime.shell("input", "keyevent", "KEYCODE_DEL")
        nodes = ime.focused("", full)
        require(not any(n.get("text") == error for n in nodes), "M202 — eroarea a rămas la editare.")
        email = ime.find(nodes, "EditText")
        c.note("email-validation", focusRetained=True, clearedOnEdit=True)
        # Enter only the disposable local address through stdin, then correct a typo.
        m.rotation.enter(email, m.COLLEAGUE + "x")
        ime.focused(m.COLLEAGUE + "x", full)
        ime.shell("input", "keyevent", "KEYCODE_DEL")
        nodes = ime.focused(m.COLLEAGUE, full)
        box = ime.bounds(ime.find(nodes, "EditText", m.COLLEAGUE))
        top = keyboard.keyboard_top(SIZE)
        require(box[3] <= ime.bottom(nodes) <= top < full and gboard in ime.ime(True),
                "Gboard acoperă emailul sau a pierdut focusul.")
        c.note("keyboard", editor=box, keyboard=top, full=full)
        m.capture("M202-keyboard")
        verify = ime.find(nodes, "Button", "Verifică accesul")
        if not ime.reachable(nodes, verify):
            require(ime.find(nodes, "ScrollView")["scrollable"] == "true", "Formular blocat de Gboard.")
            ime.shell("input", "swipe", "482", str(ime.bottom(nodes) - 70), "482", "100", "500")
            c.sleep(.55)
            nodes = ime.snapshot()
            verify = ime.find(nodes, "Button", "Verifică accesul")
            require(ime.reachable(nodes, verify) and ime.bottom(nodes) <= keyboard.keyboard_top(SIZE)
                    and gboard in ime.ime(True), "Verificarea accesului rămâne acoperită de Gboard.")
            m.capture("M202-keyboard-bottom")
        c.note("verify-above-keyboard", bounds=ime.bounds(verify))
        c.back()
        c.sleep(.7)
        ime.ime(False)
        restored, bottom = form(m.COLLEAGUE)
        require(bottom == full and restored.get("bounds") == field.get("bounds"),
                "Formularul nu și-a recuperat dimensiunile după închiderea Gboard.")
        m.capture("M202-closed")
    finally:
        ime.shell("settings", "put", "secure", ime.SETTING, saved)
        require(ime.shell("settings", "get", "secure", ime.SETTING) == saved, "Setare IME nerestaurată.")


def exercise(owner, viewer, user, initial, *, race=False):
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    member = qa.api._request(owner, base + "/bootstrap")["membership"]
    require(member["roleTemplate"] == "couple_owner" and "team.invite" in member["capabilities"]
            and qa.api._request(viewer, "/me")["user"]["id"] == user, "Acces local incorect.")

    def unchanged():
        data = qa.api._request(owner, base + "/members")
        only, = data["members"]
        require(only["id"] == member["id"] and only["role"] == "couple_owner" and not data["invitations"]
                and not qa.api._request(viewer, "/workspaces") and qa.inbox(m.COLLEAGUE) == initial,
                "M202 — invitație, mesaj sau acces neașteptat.")

    unchanged()
    c.sign_in(c.TITLE)
    m.open_team()
    m.press("Invită un coleg")
    edit()
    c.step("M202 · anulare la confirmare și revenire din permisiuni")
    m.press("Verifică accesul")
    c.screen("Permisiuni")
    m.press("Trimite invitația")
    nodes = c.screen("Anulează", "Button")
    require(any(n.get("text", "").splitlines() == [m.COLLEAGUE, m.ROLE + " · " + c.TITLE] for n in nodes),
            "Destinatar, rol, eveniment sau excepții neașteptate.")
    c.dialog_button("Anulează")
    c.screen("Trimite invitația", "Button")
    c.back()
    form(m.COLLEAGUE)
    m.capture("M202-return")
    c.back()
    c.screen("Membri")
    unchanged()
    c.back()
    c.screen("Mai mult")
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    m.login.welcome()
    m.login.qa.no_saved_session()
    unchanged()
    c.note("verified", gboard=True, retained=True, cancelled=True, invitations=0, messages=0, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-keyboard.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    # Keep the existing private Nest, Mailpit, APK and account lifecycle.
    m.exercise = exercise
    try:
        m.run()
        print("PASS M202 · Gboard, revenire, anulare fără invitație și deconectare.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M202", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
