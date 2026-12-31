#!/usr/bin/env python3
"""M029 sau M032 localQa — Gata cu Email gol, corectare și întrerupere locală fără răspuns."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import struct
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True

# La import, probele de recreare și Gata M029 folosesc întotdeauna editorul 291.
RESET = False
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reset", action="store_true", help="M032 — Ai uitat parola?")
    args = parser.parse_args()
    RESET = args.reset

source = "android-reset.py" if RESET else "android-magic.py"
spec = spec_from_file_location("address_driver", Path(__file__).with_name(source))
driver = module_from_spec(spec)
spec.loader.exec_module(driver)
form = driver.form if RESET else driver
PAGE, FIELD_ID = ("M032", 321) if RESET else ("M029", 291)
ROUTE = b"password-reset-requests" if RESET else b"magic-link-requests"
entry, login, ui, ime = form.entry, form.login, form.ui, form.ime
qa, roles, privacy, require = form.qa, form.roles, form.privacy, form.require
active_entry = form.active_entry  # android-confirmed-actions.py
ADDRESS, EMAIL = form.ADDRESS, form.EMAIL
INVALID, UNCERTAIN = entry.errors.BAD_EMAIL, entry.errors.UNCERTAIN
stage = "precondiții"


def ready(instance, address):
    # magic.page verifică absența redirecționării. Aici singura destinație este listenerul local.
    scroll, items, _ = form.frame(address)
    require(active_entry() == instance and items.keys() == form.EXPECTED
            and ui.bounds(scroll)[3] == entry.keyboard.FULL, f"Formular {PAGE} incomplet sau înlocuit.")
    ime.ime(False)
    return items


def editor(instance, address, *, invalid=False):
    nodes = ui.snapshot()
    field = login.control(nodes, "EditText", EMAIL)
    require(active_entry() == instance and qa.rotation.fields(nodes) == [field]
            and field["focused"] == "true" and field["password"] == "false"
            and field["text"] == address and ime.reachable(nodes, field),
            f"Editorul Email, focusul sau instanța {PAGE} nu corespund.")
    allowed = {"", address, form.TITLE, form.INFO, EMAIL, form.SEND, form.USE}
    if invalid:
        allowed.add(INVALID)
    require(all(" ".join(n["text"].split()) in allowed and n["content-desc"].strip() in
                {"", "Sarbato", form.BACK, EMAIL, form.SEND, form.USE} for n in nodes),
            f"Conținut neașteptat în formularul {PAGE}.")
    messages = [n for n in nodes if n["class"] == "android.widget.TextView" and n["text"] == INVALID]
    require(len(messages) == int(invalid), "Mesajul inline lipsește, este duplicat sau a rămas după corectare.")
    viewport = ui.bounds(ui.find(nodes, "ScrollView"))
    require(roles.inside(field, viewport) and 0 < ime.ime_top() == viewport[3] < entry.keyboard.FULL - ime.TARGET,
            "Editor decupat sau Gboard nealiniat.")
    if invalid:
        message = messages[0]
        send = ui.find(nodes, "Button", form.SEND)
        require(roles.inside(message, viewport) and ui.bounds(field)[3] < ui.bounds(message)[1]
                and (not send or ui.bounds(message)[3] < ui.bounds(send)[1]),
                "Mesajul inline este tăiat sau suprapus.")
    state = ime.ime(True)
    require(form.GBOARD in state, "Gboard nu este activ.")
    number = r"(0x[\da-fA-F]+|\d+)"
    for block in state.split("imeOptions=")[1:]:
        options = re.match(number, block)
        package = re.search(r"\bpackageName=(\S+)", block)
        target = re.search(r"\bfieldId=" + number, block)
        if options and package and target and package[1] == ui.PKG:
            require(int(target[1], 0) == FIELD_ID and int(options[1], 0) & 255 == 6,
                    f"Editorul activ nu este Email {FIELD_ID} cu Gata.")
            return nodes
    raise RuntimeError(f"EditorInfo {PAGE} indisponibil.")


def capture_invalid(listener, path, instance):
    def checked():
        nodes = editor(instance, "", invalid=True)
        return tuple(ui.bounds(ui.find(nodes, kind, label)) for kind, label in
                     (("ScrollView", None), ("EditText", EMAIL), ("TextView", INVALID)))

    qa.quiet(listener)
    before = checked()
    data = ime.adb("exec-out", "screencap", "-p")
    require(data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", data[16:24]) == form.SIZE
            and checked() == before, "Captură refuzată — cadru nevalid sau geometrie instabilă.")
    qa.no_saved_session()
    qa.quiet(listener)
    with path.open("xb") as file:
        file.write(data)
    print(f"PASS {PAGE} — Gata pe Email gol, mesaj inline la {before[2]}, zero conexiuni.", flush=True)


def interrupt(listener):
    listener.settimeout(8)
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        # Citim exclusiv în memorie. Niciun socket de ieșire și niciun răspuns HTTP.
        header, payload = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        require(header.startswith(b"POST /api/v1/auth/" + ROUTE + b" HTTP/")
                and b"\r\ncookie:" not in header.lower() and b"\r\nauthorization:" not in header.lower()
                and payload == {"email": ADDRESS}, f"Cererea {PAGE} nu corespunde contractului.")
    qa.quiet(listener)


def exercise(listener, path):
    global stage
    stage = f"M002 → M018 → {PAGE} fără adresă"
    nodes, _ = entry.open_login()
    origin = active_entry()
    qa.quiet(listener)
    if RESET:
        instance, items = driver.open_reset(login.control(nodes, "Button", login.RESET), "", origin)
    else:
        roles.click(login.control(nodes, "Button", login.MAGIC))
        instance = active_entry()
        require(instance != origin, "M029 nu a deschis o instanță nouă.")
        items = ready(instance, "")
    require(items[EMAIL]["focused"] == "false", "Email a primit focus automat.")
    stage = "Gata cu Email gol"
    roles.click(items[EMAIL])
    ime.wait_for_ime(entry.keyboard.FULL)
    entry.tap_key(listener, editor(instance, ""))
    capture_invalid(listener, path, instance)

    stage = "corectare și Gata"
    entry.keyboard.enter(ADDRESS)
    entry.tap_key(listener, editor(instance, ADDRESS))
    stage = "întrerupere POST"
    interrupt(listener)
    stage = "dialog de rezultat incert"
    message, dialog = qa.intents.wait_for(qa.local, "TextView", UNCERTAIN)
    require(active_entry() == instance and message.get("text") == UNCERTAIN
            and not qa.rotation.fields(dialog), f"Rezultatul incert nu a apărut în dialogul {PAGE}.")
    dismiss = qa.rotation.label(dialog, "Am înțeles")
    require(dismiss.get("class") == "android.widget.Button", "Lipsește acțiunea dialogului.")
    qa.quiet(listener)
    qa.rotation.tap(dismiss)
    stage = f"revenire {PAGE} → M018"
    qa.intents.wait_for(qa.local, "TextView", EMAIL)
    if 0 < ime.ime_top() < entry.keyboard.FULL - ime.TARGET:
        require(active_entry() == instance and form.GBOARD in ime.ime(True),
                "Fereastră neașteptată după închiderea dialogului.")
        roles.key("BACK")
    items = ready(instance, ADDRESS)
    qa.quiet(listener)
    if RESET:
        roles.click(items[form.USE])
        driver.returned(origin, ADDRESS)
    else:
        form.leave(items, form.USE, ADDRESS)
        require(active_entry() == origin, "Folosește parola nu a revenit în instanța inițială M018.")
    qa.no_saved_session()
    qa.quiet(listener)


def run(out):
    require(not os.getenv("ADB_TRACE") and ui.PKG == ime.PKG == qa.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == ime.SERIAL == qa.local.SERIAL == "emulator-5580"
            and ADDRESS == entry.keyboard.login.ADDRESS == "ana@example.com", "Configurare localQa incorectă.")
    privacy.preflight()
    require(ui.display() == login.draft.BASE and not form.access.bound()
            and form.access.get("secure", "default_input_method").startswith(form.GBOARD),
            "Profil incorect, TalkBack activ sau Gboard indisponibil.")
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    path = out / "invalid.png"
    require(not path.exists() and not path.is_symlink(), "Captura există deja.")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            qa.rotation.reverse(listener.getsockname()[1]), login.draft.setting("secure", ime.SETTING, "1"):
        try:
            exercise(listener, path)
        finally:
            ime.shell("am", "force-stop", ui.PKG)
        qa.quiet(listener)
    privacy.offline()
    qa.no_saved_session()
    print(f"PASS {PAGE} — un POST întrerupt local, fără repetare, dialog exact și revenire "
          "la M018 cu adresa corectată și parola goală.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(args.out)
    except (RuntimeError, privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL {PAGE} — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL {PAGE} — {stage} — {type(error).__name__}")
