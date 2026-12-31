#!/usr/bin/env python3
"""M018 localQa — validări locale și un singur POST întrerupt, fără server extern."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import struct
import sys
from time import sleep
from types import SimpleNamespace

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


login, password_ui = load("login"), load("password")
ui, ime, roles, privacy = login.ui, login.ime, login.roles, login.privacy
form, qa, require = login.draft.form, login.qa, login.require
EMAIL, PASSWORD = form.EMAIL, form.PASSWORD
ADDRESS, INVALID = login.ADDRESS, "ana@"
BAD_EMAIL = "Introdu o adresă de email validă."
MISSING = "Introdu parola."
TOO_LONG = "Folosește cel mult 128 de caractere."
UNCERTAIN = "Nu am putut confirma rezultatul. Verifică internetul și încearcă din nou."
stage = "precondiții"


def full_form(*, after_png=False):
    # Gboard poate menține mInputShown=true numai pentru bara de sub y=1025.
    # Nu trimitem Back în acest caz și nu intervenim între PNG și reverificare.
    dismissed, previous = False, None
    for _ in range(6):
        nodes = ui.snapshot()
        bottom, top = ime.bottom(nodes), ime.ime_top()
        flag = re.search(r"\bmInputShown=(true|false)\b", ime.shell("dumpsys", "input_method"))
        require(flag, "Starea IME nu este disponibilă.")
        shown = flag[1] == "true"
        geometry = (bottom, top, shown)
        covered = 0 < top < password_ui.FORM_BOTTOM
        if bottom == password_ui.FORM_BOTTOM and not covered:
            if not shown or previous == geometry:
                return nodes
        elif after_png:
            break
        elif shown and not dismissed and (covered or bottom < password_ui.FORM_BOTTOM):
            instance = roles.instance()
            ime.shell("input", "keyevent", "KEYCODE_BACK")
            dismissed = True
            sleep(.5)
            require(roles.instance() == instance, "Înapoi a schimbat activitatea la închiderea IME.")
        previous = geometry
        sleep(.2)
    raise RuntimeError(f"Formular instabil — jos={bottom}, IME y={top}, mInputShown={shown}, Back={dismissed}.")


def inline_spacing(nodes, message, email, password, remember, eye):
    # Măsurăm distanța până la primul element următor, inclusiv eticheta Parolă.
    if message["text"] == BAD_EMAIL:
        field = EMAIL
        label = ui.find(nodes, "TextView", PASSWORD)
        require(label and label["text"] == PASSWORD, "Lipsește eticheta Parolă după eroarea Email.")
        above = ui.bounds(email)[3]
        below = ui.bounds(label)[1]
    else:
        field = PASSWORD
        reset = login.control(nodes, "Button", login.RESET)
        above = max(ui.bounds(password)[3], ui.bounds(eye)[3])
        below = min(ui.bounds(remember)[1], ui.bounds(reset)[1])
    l, t, r, b = ui.bounds(message)
    gaps = t - above, below - b
    require(0 <= l < r <= 500 and 0 <= above < t < b < below <= password_ui.FORM_BOTTOM,
            f"{field} — mesaj inline tăiat sau fără spațiu, bounds={message['bounds']}, "
            f"sus/jos={gaps} px.")
    return gaps


def inspect(address, length, focus=None, error=None, *, after_png=False):
    nodes = full_form(after_png=after_png)
    fields = qa.rotation.fields(nodes)
    require([n["content-desc"] for n in fields] == [EMAIL, PASSWORD]
            and all(n["enabled"] == "true" and ime.reachable(nodes, n) for n in fields),
            "Editorii M018 nu sunt accesibili.")
    email, password = fields
    require(email["text"] == address and email["password"] == "false"
            and password["password"] == "true"
            and password["text"] in {glyph * length for glyph in "•●*"},
            "Adresă, lungime sau mască incorectă.")
    if focus:
        require([n["content-desc"] for n in fields if n["focused"] == "true"] == [focus],
                f"Focus incorect — {focus}")
    allowed = login.LABELS | {address, password["text"]}
    if error:
        allowed.add(error)
    require(all(n["text"].strip() in allowed and n["content-desc"].strip() in allowed for n in nodes)
            and ui.find(nodes, "TextView", login.confirmed_ui.TITLE) and ime.bottom(nodes) == 1025,
            "Ecran, mesaj sau conținut neașteptat.")
    remember = login.control(nodes, "CheckBox", login.REMEMBER)
    eye = login.control(nodes, "ImageButton", "Arată parola")
    require(ime.reachable(nodes, eye), "Ochiul parolei este inaccesibil sau sub 48 dp.")
    require(remember["checked"] == "true" and ime.reachable(nodes, login.control(nodes, "Button", ui.LOGIN)),
            "Opțiunea de memorare sau butonul de conectare s-a schimbat.")
    messages = [n for n in nodes if n["class"] == "android.widget.TextView"
                and n["text"] in (BAD_EMAIL, MISSING, TOO_LONG)]
    require([n["text"] for n in messages] == ([error] if error else []),
            f"Mesaj de validare incorect — {error or 'eroarea trebuia să dispară'}")
    if error:
        above, below = inline_spacing(nodes, messages[0], email, password, remember, eye)
        if not after_png:
            print(f"M018 — {error} bounds={messages[0]['bounds']}, sus={above} px, jos={below} px.",
                  flush=True)
    return nodes


def capture(path, error):
    global stage
    # Doar cele două stări aprobate. Nu capturăm parola de la limita de lungime.
    args = {BAD_EMAIL: (INVALID, 11, EMAIL), MISSING: (ADDRESS, 0, PASSWORD)}[error]
    stage = f"{path.name} — înainte de captură"
    original = roles.instance()
    before = inspect(*args, error)
    stage = f"{path.name} — captură"
    png = ime.adb("exec-out", "screencap", "-p")
    require(png.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", png[16:24]) == (500, 1055),
            "PNG invalid sau dimensiuni greșite.")
    stage = f"{path.name} — reverificare"
    after = inspect(*args, error, after_png=True)
    require(roles.instance() == original and ui.bounds(ui.find(before, "TextView", error))
            == ui.bounds(ui.find(after, "TextView", error)), "Ecran schimbat în timpul capturii.")
    stage = f"{path.name} — salvare"
    with path.open("xb") as file:
        file.write(png)
    return after


def underline(path, nodes):
    from PIL import Image

    button = ui.find(nodes, "Button", ui.SIGNUP)
    if not button:
        return None
    _, top, _, bottom = ui.bounds(button)
    # La 500×1055 sublinierea ocupă x=227..396. Poziția verticală depinde
    # de mesajul inline. Excludem bara de gesturi și identificăm întâi literele.
    xs = range(227, 397)
    with Image.open(path) as image:
        green = image.convert("RGB").getchannel("G")
        rows = {y: sum(green.getpixel((x, y)) < 155 for x in xs)
                for y in range(max(0, top), min(bottom, password_ui.FORM_BOTTOM))}
    letters = [y for y, count in rows.items() if 0 < count < len(xs) * .8]
    if not letters:
        return None
    return next((y for y, count in rows.items() if y > letters[-1] and count == len(xs)), None)


def invalid(listener, out):
    global stage
    stage = "pornire M002 → M018"
    require("Status: ok" in ime.shell("am", "start", "-S", "-W", *roles.LAUNCH), "Pornire eșuată.")
    sleep(2)
    ime.tap(ime.welcome(), "Button", ui.LOGIN)
    sleep(.7)
    stage = "formular gol"
    nodes = inspect("", 0)
    # M005 verifică geometria după focus și trimite valoarea prin stdin.
    stage = "introducere email invalid"
    password_ui.enter(nodes, EMAIL, INVALID)
    nodes = inspect(INVALID, 0, EMAIL)
    stage = "introducere parolă temporară"
    password_ui.enter(nodes, PASSWORD, "Qa7" + secrets.token_hex(4))
    sleep(1.7)
    stage = "conectare cu email invalid"
    ime.tap(inspect(INVALID, 11, PASSWORD), "Button", ui.LOGIN)
    qa.quiet(listener)
    email_path = out / "email-invalid.png"
    email_nodes = capture(email_path, BAD_EMAIL)

    # Corectarea în editorul focalizat trebuie să elimine eroarea inline și să golească parola.
    stage = "corectare email și golire parolă"
    ime.shell("input", "keyevent", "KEYCODE_MOVE_END")
    ime.shell("input", "text", ADDRESS[len(INVALID):])
    nodes = inspect(ADDRESS, 0, EMAIL)
    qa.quiet(listener)
    print("PASS M018 — email invalid, focus Email, corectare și parolă golită.", flush=True)
    stage = "conectare cu parola goală"
    ime.tap(nodes, "Button", ui.LOGIN)
    qa.quiet(listener)
    password_path = out / "password-empty.png"
    nodes = capture(password_path, MISSING)

    # Verificăm după salvarea ambelor probe, inclusiv dacă prima este tăiată.
    stage = "subliniere Creează un cont"
    missing = []
    for path, tree in ((email_path, email_nodes), (password_path, nodes)):
        y = underline(path, tree)
        if y is None:
            missing.append(path.name)
        else:
            print(f"PASS M018 — {path.name}, subliniere de 170 px la y={y}.", flush=True)
    require(not missing, "Sublinierea „Creează un cont” lipsește sau este incompletă sub litere "
            "(x=227..396). Capturi păstrate pe disc — " + ", ".join(missing))

    # Introducere prin stdin. La 129 verificăm și transferul focusului din Email.
    stage = "introducere 129 de caractere"
    secret = "Qa7x" + secrets.token_hex(62)
    password_ui.enter(nodes, PASSWORD, secret + "X")
    sleep(1.7)
    stage = "mutare focus din Parolă la Email"
    ime.tap(inspect(ADDRESS, 129, PASSWORD), "EditText", EMAIL)
    stage = "conectare cu 129 de caractere"
    ime.tap(inspect(ADDRESS, 129, EMAIL), "Button", ui.LOGIN)
    qa.quiet(listener)
    stage = "mesaj și focus la 129 de caractere"
    inspect(ADDRESS, 129, PASSWORD, TOO_LONG)
    stage = "corectare la 128 de caractere"
    ime.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL")
    nodes = inspect(ADDRESS, 128, PASSWORD)
    qa.quiet(listener)
    print("PASS M018 — parolă goală, 129 caractere, corectare la 128, zero conexiuni.", flush=True)
    return nodes, secret


def interrupted(listener, nodes, secret):
    global stage
    stage = "conectare la 128 de caractere și întrerupere POST"
    ime.tap(nodes, "Button", ui.LOGIN)
    listener.settimeout(8)
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        # Consumăm cererea în RAM, fără upstream și fără a scrie vreun octet în socket.
        header, payload = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        require(header.startswith(b"POST /api/v1/auth/sessions HTTP/")
                and b"\r\ncookie:" not in header.lower()
                and payload == {"email": ADDRESS, "password": secret, "remember": True},
                "Cererea de conectare nu corespunde formularului.")
    del payload, header, secret
    stage = "dialog de rezultat incert"
    _, dialog = qa.intents.wait_for(qa.local, "TextView", UNCERTAIN)
    require(any(n.get("text") == UNCERTAIN for n in dialog) and not qa.rotation.fields(dialog),
            "Mesajul exact de rezultat incert lipsește din dialog.")
    button = qa.rotation.label(dialog, "Am înțeles")
    require(button.get("class") == "android.widget.Button", "Lipsește acțiunea dialogului.")
    stage = "revenire după dialog"
    qa.rotation.tap(button)
    qa.intents.wait_for(qa.local, "TextView", login.confirmed_ui.TITLE)
    qa.quiet(listener)
    qa.no_saved_session()
    print("PASS M018 — un POST local închis fără răspuns, dialog incert, fără sesiune sau repetare.")


def run(out):
    global stage
    require(not os.getenv("ADB_TRACE") and ui.PKG == qa.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == qa.local.SERIAL == "emulator-5580" and ADDRESS == "ana@example.com",
            "Țintă, adresă sau configurare de diagnostic incorectă.")
    privacy.preflight()
    require(ui.display() == login.draft.BASE, "Profilul inițial M018 este incorect.")
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    with socket.create_server(("127.0.0.1", 0), backlog=2) as listener, \
            qa.rotation.reverse(listener.getsockname()[1]), login.draft.setting("system", "show_password", "0"):
        try:
            interrupted(listener, *invalid(listener, out))
            stage = "oprire și restaurare"
        finally:
            ime.shell("am", "force-stop", ui.PKG)
        qa.quiet(listener)
    privacy.offline()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(parser.parse_args().out)
    except (RuntimeError, privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL M018 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M018 — {stage} — {type(error).__name__}")
