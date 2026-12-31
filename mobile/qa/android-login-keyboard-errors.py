#!/usr/bin/env python3
"""M019 localQa — Gata cu parola goală, corectare și un POST fără răspuns, strict offline."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import secrets
import signal
import socket
import struct
import sys
from time import sleep
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("errors", Path(__file__).with_name("android-login-errors.py"))
errors = module_from_spec(spec)
spec.loader.exec_module(errors)
keyboard = errors.load("login-keyboard")
login, ui, ime, roles = errors.login, errors.ui, errors.ime, errors.roles
privacy, qa, require = errors.privacy, errors.qa, errors.require
EMAIL, PASSWORD, ADDRESS = errors.EMAIL, errors.PASSWORD, errors.ADDRESS
access = keyboard.layout._access
stage = "precondiții"


def action_key(listener, nodes, label):
    # EditorInfo confirms Next on Email (201) or Done on Password (202).
    keyboard.editor(nodes, label)
    tap_key(listener, nodes)


def tap_key(listener, nodes):
    qa.quiet(listener)
    require(0 < ime.ime_top() == ime.bottom(nodes) < keyboard.FULL - ime.TARGET,
            "Gboard nu mai este andocat.")
    ime.shell("input", "tap", "460", str(keyboard.FULL - 36))


def empty_error(original):
    nodes = ui.snapshot()
    require(qa.rotation.activity() == original and access.get("system", "show_password") == "0",
            "Activitate sau setări schimbate înainte de captură.")
    email, password = (login.control(nodes, "EditText", label) for label in (EMAIL, PASSWORD))
    require(qa.rotation.fields(nodes) == [email, password] and email["text"] == ADDRESS
            and email["password"] == email["focused"] == "false" and password["password"] == "true"
            and not password["text"], "Captură refuzată — adresă, editor sau mască incorectă.")
    allowed = login.LABELS | {ADDRESS, errors.MISSING}
    require(all(n[key].strip() in allowed for n in nodes for key in ("text", "content-desc")),
            "Captură refuzată — conținut neașteptat.")
    keyboard.editor(nodes, PASSWORD)
    eye = login.control(nodes, "ImageButton", keyboard.EYE)
    remember = login.control(nodes, "CheckBox", login.REMEMBER)
    require(remember["checked"] == "true" and ime.reachable(nodes, eye),
            "Bifa sau ochiul parolei nu corespunde.")
    messages = [n for n in nodes if n["class"] == "android.widget.TextView" and n["text"] == errors.MISSING]
    require(len(messages) == 1, "Lipsește mesajul inline exact pentru parola goală.")
    message = messages[0]
    viewport = ui.bounds(ui.find(nodes, "ScrollView"))
    require(all(roles.inside(n, viewport) for n in (password, eye, message, remember)),
            "Parola sau mesajul nu este vizibil integral deasupra Gboard.")
    errors.inline_spacing(nodes, message, email, password, remember, eye)
    button = ui.bounds(login.control(nodes, "Button", ui.LOGIN))
    require(button[3] - button[1] == 70 and button[3] <= viewport[3] - 12,
            f"Buton tăiat de Gboard după eroare — {button}.")
    return viewport, ui.bounds(password), ui.bounds(message), button


def capture_empty(listener, path, original):
    # The only capture precedes even the generation of the temporary password.
    before = empty_error(original)
    qa.no_saved_session()
    qa.quiet(listener)
    data = ime.adb("exec-out", "screencap", "-p")
    require(data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", data[16:24]) == (500, 1055),
            "Captură PNG invalidă sau rezoluție incorectă.")
    require(empty_error(original) == before, "Geometria mesajului s-a schimbat în timpul capturii.")
    qa.quiet(listener)
    with path.open("xb") as file:
        file.write(data)
    print(f"PASS M019 — Gata cu parola goală, focus Parolă, «{errors.MISSING}» la {before[2]}, "
          f"buton la {before[3]}, Gboard la y={before[0][3]}, zero conexiuni.", flush=True)
    return before


def repeat_done(listener, original, label, before, out=None):
    viewport, field, message, button = before
    error = errors.MISSING if label == PASSWORD else errors.BAD_EMAIL

    def frame():
        nodes = ui.snapshot()
        scroll = ui.find(nodes, "ScrollView")
        require(qa.rotation.activity() == original and scroll and ui.bounds(scroll) == viewport
                and keyboard.layout.GBOARD in ime.ime(True) and ime.ime_top() == viewport[3],
                "Activitatea sau Gboard s-a schimbat la derulare.")
        return nodes, scroll, ui.bounds(login.control(nodes, "Button", ui.LOGIN))

    def move(scroll, up=False):
        # draft.swipe folosește marginea stângă, la 1/32 din lățimea formularului.
        require(scroll["scrollable"] == "true", "Formularul nu permite derularea.")
        login.draft.swipe(scroll, up=up)

    def clipped(node, rect):
        projected = rect[1] - offset
        if node is None:
            require(rect[3] - offset <= viewport[1], "Element dispărut în interiorul formularului.")
            return True
        _, y, _, b = ui.bounds(node)
        require(y == max(viewport[1], projected) and b == rect[3] - offset,
                "Limitele elementului nu corespund derulării măsurate.")
        return b - y < rect[3] - rect[1]

    nodes, scroll, anchor = frame()
    keyboard.editor(nodes, PASSWORD)
    require(anchor == button, "Poziția inițială a butonului s-a schimbat.")
    for _ in range(5):
        move(scroll)
        nodes, scroll, current = frame()
        offset = button[1] - current[1]
        require(offset > 0 and current[3] == button[3] - offset, "Derulare efectivă neconfirmată.")
        cut_field = clipped(ui.find(nodes, "EditText", label), field)
        cut_message = clipped(ui.find(nodes, "TextView", error), message)
        if cut_message or (current == anchor and roles.inside(ui.find(nodes, "Button", ui.SIGNUP), viewport)):
            break
        anchor = current
    else:
        raise RuntimeError("Nu s-a confirmat nici tăierea mesajului, nici capătul formularului.")

    print(f"M019 — {label}, deplasare {offset} px, editor tăiat={cut_field}, "
          f"mesaj tăiat={cut_message}.", flush=True)
    password = ui.find(nodes, "EditText", PASSWORD)
    if password is not None:
        require(password["focused"] == password["password"] == "true" and not password["text"],
                "Parola nu mai este goală, focalizată și mascată.")
    if ime.reachable(nodes, password):
        action_key(listener, nodes, PASSWORD)
    else:
        # UI Automator poate omite editorul derulat în afara ecranului.
        require(label == PASSWORD and cut_field and not any(n["focused"] == "true"
                for n in qa.rotation.fields(nodes) if n != password), "Focus pierdut la derulare.")
        tap_key(listener, nodes)
    qa.quiet(listener)
    nodes, scroll, current = frame()
    keyboard.editor(nodes, label)
    if label == EMAIL:
        require(all(not n["text"] for n in qa.rotation.fields(nodes))
                and all(n[key].strip() in login.LABELS | {errors.BAD_EMAIL}
                        for n in nodes for key in ("text", "content-desc")), "Formular neașteptat.")
        ui.capture(out / "email-repeat.png", 500, 1055)
    for node, rect in ((login.control(nodes, "EditText", label), field),
                       (ui.find(nodes, "TextView", error), message)):
        print(f"M019 — {label} înainte {rect}, după Gata {ui.bounds(node) if node else None}.", flush=True)
        require(roles.inside(node, viewport) and ui.bounds(node)[3] - ui.bounds(node)[1] == rect[3] - rect[1],
                f"Gata repetat — editorul sau mesajul nu a revenit integral la {label}.")
    qa.quiet(listener)
    if label == PASSWORD:
        for _ in range(5):
            if current == button:
                break
            move(scroll, up=True)
            nodes, scroll, current = frame()
        require(current == button and empty_error(original) == before,
                "Poziția inițială nu a fost restabilită înainte de corectare.")
    else:
        require(cut_field and not login.control(nodes, "EditText", EMAIL)["text"],
                "Proba separată nu a recuperat editorul Email gol după decupare.")
    qa.quiet(listener)
    print(f"PASS M019 — Gata repetat, focus {label}, mesaj integral, zero conexiuni.", flush=True)
    return cut_field or cut_message


def interrupt(listener, secret):
    # No upstream socket. Read exactly this request in RAM and close without a reply.
    listener.settimeout(8)
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        header, payload = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        require(header.startswith(b"POST /api/v1/auth/sessions HTTP/")
                and b"\r\ncookie:" not in header.lower() and b"\r\nauthorization:" not in header.lower()
                and payload == {"email": ADDRESS, "password": secret, "remember": True}
                and payload["remember"] is True, "Cerere diferită de formularul corectat.")
    qa.quiet(listener)


def open_login():
    require("Status: ok" in ime.shell("am", "start", "-S", "-W", *roles.LAUNCH), "Pornire eșuată.")
    sleep(1.7)
    ime.tap(ime.welcome(), "Button", ui.LOGIN)
    sleep(.7)
    return errors.inspect("", 0), qa.rotation.activity()


def empty_email(listener, out):
    # Probă independentă, cu ambele câmpuri goale. Gata validează întâi Email.
    initial, original = open_login()
    ime.tap(initial, "EditText", PASSWORD)
    ime.wait_for_ime(keyboard.FULL)
    action_key(listener, keyboard.form(original, filled=False, address=""), PASSWORD)
    qa.quiet(listener)
    nodes = ui.snapshot()
    require(ui.find(nodes, "TextView", errors.BAD_EMAIL), "Lipsește eroarea pentru Email gol.")
    action_key(listener, nodes, EMAIL)
    sleep(.7)
    nodes = ui.snapshot()
    viewport = ui.bounds(ui.find(nodes, "ScrollView"))
    field = login.control(nodes, "EditText", EMAIL)
    message = ui.find(nodes, "TextView", errors.BAD_EMAIL)
    require(not field["text"] and all(roles.inside(n, viewport) for n in (field, message)),
            "Editorul Email sau eroarea nu sunt vizibile înainte de derulare.")
    repeat_done(listener, original, EMAIL, (viewport, ui.bounds(field), ui.bounds(message),
                                            ui.bounds(login.control(nodes, "Button", ui.LOGIN))), out)
    qa.no_saved_session()


def exercise(listener, path):
    global stage
    stage = "M002 → M018"
    initial, original = open_login()
    stage = "Email și Următor"
    ime.tap(initial, "EditText", EMAIL)
    ime.wait_for_ime(keyboard.FULL)
    keyboard.editor(keyboard.form(original, filled=False, address=""), EMAIL)
    keyboard.enter(ADDRESS)
    action_key(listener, keyboard.form(original, filled=False), EMAIL)
    sleep(.7)
    stage = "Gata cu parola goală"
    action_key(listener, keyboard.form(original, filled=False), PASSWORD)
    qa.quiet(listener)
    before = capture_empty(listener, path, original)
    stage = "derulare și Gata repetat cu parola goală"
    clipped = repeat_done(listener, original, PASSWORD, before)

    stage = "corectare prin stdin și mascare"
    secret = "Qa7" + secrets.token_hex(4)
    keyboard.enter(secret)
    sleep(1.7)
    corrected = keyboard.form(original)
    require(not ui.find(corrected, "TextView", errors.MISSING), "Eroarea nu a dispărut la editare.")
    stage = "Gata și întrerupere înainte de API"
    action_key(listener, corrected, PASSWORD)
    interrupt(listener, secret)
    del secret
    stage = "dialog de rezultat incert"
    message, dialog = qa.intents.wait_for(qa.local, "TextView", errors.UNCERTAIN)
    require(message.get("text") == errors.UNCERTAIN and not qa.rotation.fields(dialog),
            "Dialogul explicativ nu corespunde.")
    dismiss = qa.rotation.label(dialog, "Am înțeles")
    require(dismiss.get("class") == "android.widget.Button", "Lipsește butonul dialogului.")
    qa.quiet(listener)
    qa.rotation.tap(dismiss)
    stage = "revenire la formularul mascat"
    qa.intents.wait_for(qa.local, "TextView", login.confirmed_ui.TITLE)
    keyboard.form(original)
    errors.inspect(ADDRESS, 11)
    qa.no_saved_session()
    qa.quiet(listener)
    if not clipped:
        stage = "probă separată cu Email gol și Gata repetat"
        empty_email(listener, path.parent)


def run(out, email_only):
    global stage
    require(not os.getenv("ADB_TRACE") and ui.PKG == qa.local.PKG == ime.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == qa.local.SERIAL == ime.SERIAL == "emulator-5580"
            and ADDRESS == keyboard.login.ADDRESS == "ana@example.com", "Configurare localQa incorectă.")
    privacy.preflight()
    require(ui.display() == login.draft.BASE and not access.bound()
            and access.get("secure", "default_input_method").startswith(keyboard.layout.GBOARD),
            "Profil incorect, TalkBack activ sau Gboard indisponibil.")
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    path = out / "keyboard-password-empty.png"
    require(not path.exists() and not path.is_symlink(), "Captura există deja.")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            qa.rotation.reverse(listener.getsockname()[1]), login.draft.setting("system", "show_password", "0"), \
            login.draft.setting("secure", ime.SETTING, "1"):
        try:
            if email_only:
                stage = "Gata repetat cu Email gol"
                empty_email(listener, out)
            else:
                exercise(listener, path)
        finally:
            ime.shell("am", "force-stop", ui.PKG)
        qa.quiet(listener)
    privacy.offline()
    qa.no_saved_session()
    if email_only:
        print("PASS M019 — revenire la eroarea de email după derulare.")
        return
    print("PASS M019 — corectare, Gata, un POST întrerupt local, dialog exact, revenire cu parola "
          "mascată, fără repetare sau sesiune salvată, setări restaurate.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--email-only", action="store_true")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(**vars(parser.parse_args()))
    except (RuntimeError, privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL M019 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M019 — {stage} — {type(error).__name__}")
