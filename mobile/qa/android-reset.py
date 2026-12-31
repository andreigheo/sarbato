#!/usr/bin/env python3
"""M032 localQa — formularul de resetare, fără trimitere, cont sau serviciu extern."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import profile, talkback

# Instanță privată, fără înregistrare în sys.modules. Cele două formulare
# folosesc aceleași controale native și aceleași măsurători la derulare.
spec = spec_from_file_location("reset_form", Path(__file__).with_name("android-magic.py"))
form = module_from_spec(spec)
spec.loader.exec_module(form)
entry, login, ui, ime, roles = form.entry, form.login, form.ui, form.ime, form.roles
access, privacy, qa, require = form.access, form.privacy, form.qa, form.require
active_entry = form.active_entry
ADDRESS, EMAIL, BACK, SIZE = form.ADDRESS, form.EMAIL, form.BACK, form.SIZE
form.TITLE, form.INFO = login.RESET, "Introdu adresa de email a contului tău."
form.SEND, form.USE = "Trimite linkul de resetare", "Înapoi la conectare"
form.CONTROLS = {BACK: "ImageButton", EMAIL: "EditText", form.SEND: "Button", form.USE: "Button"}
form.ORDER = tuple(form.CONTROLS)
form.EXPECTED = {*form.ORDER, form.TITLE, form.INFO, form.LABEL}
stage = "precondiții"


def page(address, *, unfocused=True, after_edit=False):
    previous = None
    for _ in range(6 if after_edit else 1):
        scroll, items, observed = form.frame(address)
        bottom = ui.bounds(scroll)[3]
        if after_edit:
            # Ca în android-login-errors.full_form, bara IME poate rămâne activă
            # sub formular. Nu trimitem Back în locul săgeții de anulare.
            top = ime.ime_top()
            flag = re.search(r"\bmInputShown=(true|false)\b", ime.shell("dumpsys", "input_method"))
            require(flag, "Starea IME nu este disponibilă.")
            shown = flag[1] == "true"
            geometry = (bottom, top, shown, observed)
            if (bottom != entry.keyboard.FULL or 0 < top < entry.keyboard.FULL
                    or (shown and geometry != previous)):
                previous = geometry
                sleep(.2)
                continue
        else:
            ime.ime(False)
        require(items.keys() == form.EXPECTED and bottom == entry.keyboard.FULL,
                f"M032 incomplet la 500×1055 — {observed}.")
        if unfocused:
            require(not any(items[key]["focused"] == "true" for key in form.ORDER),
                    "Focus automat la deschiderea M032.")
        return items
    raise RuntimeError(f"M032 instabil sau acoperit — jos={bottom}, IME y={top}, mInputShown={shown}.")


def open_reset(trigger, address, origin):
    require(trigger["text"] == login.RESET and trigger["enabled"] == "true"
            and active_entry() == origin, "Acțiunea de resetare nu aparține formularului M018.")
    roles.click(trigger)
    items = page(address)
    instance = active_entry()
    require(instance != origin, "M032 nu s-a deschis într-o nouă EntryActivity.")
    return instance, items


def returned(origin, address):
    nodes = entry.errors.inspect(address, 0)
    require(active_entry() == origin, "Revenirea nu a păstrat instanța inițială M018.")
    return nodes


def reference(out, listener, origin, nodes):
    global stage
    stage = "M018 gol → M032 și transfer prin Înapoi la conectare"
    instance, items = open_reset(login.control(nodes, "Button", login.RESET), "", origin)
    roles.click(items[EMAIL], ADDRESS)
    edited = page(ADDRESS, unfocused=False, after_edit=True)
    require(active_entry() == instance, "Editarea a înlocuit M032.")
    qa.quiet(listener)
    roles.click(edited[form.USE])
    nodes = returned(origin, ADDRESS)
    ime.ime(False)
    ui.capture(out / "returned.png", *SIZE)

    stage = "intrare precompletată și HOME"
    roles.click(login.control(nodes, "EditText", entry.PASSWORD), "Qa7" + secrets.token_hex(4))
    sleep(1.7)
    nodes = entry.errors.inspect(ADDRESS, 11)
    instance, items = open_reset(login.control(nodes, "Button", login.RESET), ADDRESS, origin)
    brand = ui.find(ui.snapshot(), "ImageView", "Sarbato")
    require(brand and ui.bounds(brand)[3] <= ui.bounds(items[form.TITLE])[1],
            "Sigla Sarbato lipsește sau se suprapune cu titlul.")
    qa.quiet(listener)
    ui.capture(out / "android.png", *SIZE)
    roles.key("HOME")
    dump = roles.shell("dumpsys", "activity", roles.ENTRY)
    require(b"mResumed=true" not in dump and b"Local Activity " + instance + b" State:" in dump,
            "HOME nu a trecut M032 în fundal.")
    require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    sleep(.7)
    resumed = page(ADDRESS)
    require(active_entry() == instance and all(ui.bounds(items[k]) == ui.bounds(resumed[k])
            for k in form.EXPECTED), "Instanță sau geometrie schimbată după HOME.")
    ui.capture(out / "resumed.png", *SIZE)

    # O valoare diferită în copil distinge anularea de transferul adresei.
    for system in (False, True):
        action = "Back Android" if system else "săgeată Înapoi"
        stage = f"{action} — editare în M032"
        if system:
            instance, resumed = open_reset(login.control(nodes, "Button", login.RESET), ADDRESS, origin)
        roles.click(resumed[EMAIL])
        ime.shell("input", "keyevent", "KEYCODE_MOVE_HOME", "KEYCODE_B")
        edited = page("b" + ADDRESS, unfocused=False, after_edit=True)
        require(active_entry() == instance, "Instanță schimbată înainte de anulare.")
        stage = f"{action} — anulare"
        if system:
            bar = "mInputShown=true" in ime.shell("dumpsys", "input_method")
            roles.key("BACK")
            if bar and active_entry() == instance:
                # Primul Back poate închide doar bara. Cerem IME închis,
                # aceeași adresă editată și aceeași instanță înainte de al doilea.
                page("b" + ADDRESS, unfocused=False)
                require(active_entry() == instance, "M032 s-a schimbat după închiderea barei IME.")
                roles.key("BACK")
        else:
            roles.click(edited[BACK])
        stage = f"{action} — revenire M018 și parolă eliminată"
        require(active_entry() == origin, "Anularea nu a readus instanța inițială M018.")
        nodes = returned(origin, ADDRESS)
        qa.quiet(listener)
    print("PASS M032 — transfer, HOME, ambele anulări, parolă eliminată.", flush=True)


def layout(out, items):
    for name in ("compact", "tall", "landscape"):
        with profile(name):
            size, density, font, night, cutout = ui.PROFILES[name]
            if font != "2.0":
                access.put("system", "font_scale", "2.0")
                sleep(2)
            require(ui.display() == (size, density, "2.0", night, cutout), f"Profil {name} incorect.")
            form.traverse(out, name, tuple(map(int, size.split("x"))))
        page(ADDRESS)


def gboard(out, items):
    require(access.get("secure", "default_input_method").startswith(form.GBOARD), "Gboard nu este implicit.")
    instance = active_entry()
    with login.draft.setting("secure", ime.SETTING, "1"):
        roles.click(items[EMAIL])
        ime.wait_for_ime(entry.keyboard.FULL)
        scroll, visible, _ = form.frame(ADDRESS)
        top = ime.ime_top()
        state = ime.ime(True)
        require(form.GBOARD in state and 0 < top == ui.bounds(scroll)[3] < entry.keyboard.FULL - ime.TARGET
                and EMAIL in visible and visible[EMAIL]["focused"] == "true",
                "Email fără focus sau acoperit de Gboard.")
        number = r"(0x[\da-fA-F]+|\d+)"
        for block in state.split("imeOptions=")[1:]:
            options = re.match(number, block)
            package = re.search(r"\bpackageName=(\S+)", block)
            field = re.search(r"\bfieldId=" + number, block)
            if options and package and field and package[1] == ui.PKG:
                require(int(field[1], 0) == 321 and int(options[1], 0) & 255 == 6,
                        "Editorul Email 321 nu oferă Gata.")
                break
        else:
            raise RuntimeError("EditorInfo M032 indisponibil.")
        ui.capture(out / "gboard.png", *SIZE)
        form.traverse(out, "ime", SIZE, keyboard=True)
        roles.key("BACK")
        ime.ime(False)
    page(ADDRESS, unfocused=False)
    require(active_entry() == instance, "Înapoi a închis M032 odată cu tastatura.")
    print(f"PASS M032 — Gboard y={top}, Email 321, Gata neapăsat.", flush=True)


def accessibility(out, items):
    from PIL import Image

    instance = active_entry()
    targets = {label: ui.bounds(items[label]) for label in form.ORDER}
    pictures = []
    with talkback() as reader:
        # În timpul explorării, UI Automator ar suspenda TalkBack.
        for _ in range(len(targets) + 5):
            reader.tab()
            if "mInputShown=true" in reader.shell("dumpsys", "input_method"):
                roles.key("BACK")
                ime.ime(False)
            reader.check()
            require(active_entry() == instance, "Activitatea s-a schimbat în explorarea M032.")
            png = reader.adb("exec-out", "screencap", "-p")
            reader.check()
            with Image.open(BytesIO(png)) as image:
                require(image.format == "PNG" and image.size == SIZE, "Captură TalkBack invalidă.")

                def green(x, y):
                    r, g, b = image.getpixel((x, y))[:3]
                    return g > max(r, b) + 45

                rings = [key for key, (l, t, r, b) in targets.items()
                         if all(any(green(x + d, (t + b) // 2) for d in range(5)) for x in (l, r - 5))]
            if not pictures and rings != [BACK]:
                continue
            require(rings == [form.ORDER[len(pictures)]], "Inel TalkBack absent, ambiguu sau în altă ordine.")
            pictures.append(png)
            if len(pictures) == len(targets):
                break
    require(len(pictures) == len(targets) and not access.bound(), "Traseu Tab incomplet sau TalkBack activ.")
    page(ADDRESS, unfocused=False)
    for index, (label, png) in enumerate(zip(form.ORDER, pictures), 1):
        with (out / f"tab-{index:02d}.png").open("xb") as file:
            file.write(png)
        print(f"PASS M032 Tab {index} — {label} {targets[label]}.", flush=True)


def run(out, check):
    global stage
    require(not os.getenv("ADB_TRACE") and ui.PKG == ime.PKG == qa.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == ime.SERIAL == qa.local.SERIAL == "emulator-5580"
            and ADDRESS == "ana@example.com", "Țintă sau adresă incorectă.")
    privacy.preflight()
    require(ui.display() == login.draft.BASE and not access.bound(), "Profil inițial incorect.")
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    # Santinelă pasivă. Nicio cerere acceptată, citită sau transmisă mai departe.
    with socket.create_server(("127.0.0.1", 0)) as listener, qa.rotation.reverse(listener.getsockname()[1]), \
            login.draft.setting("system", "show_password", "0"):
        try:
            stage = "M002 → M018"
            nodes, _ = entry.open_login()
            origin = active_entry()
            if check == "reference":
                reference(out, listener, origin, nodes)
            else:
                stage = check
                roles.click(login.control(nodes, "EditText", EMAIL), ADDRESS)
                nodes = entry.errors.inspect(ADDRESS, 0)
                _, items = open_reset(login.control(nodes, "Button", login.RESET), ADDRESS, origin)
                qa.quiet(listener)
                checks[check](out, items)
            qa.quiet(listener)
            qa.no_saved_session()
        finally:
            ime.shell("am", "force-stop", ui.PKG)
        qa.quiet(listener)
    privacy.offline()
    require(ui.display() == login.draft.BASE and access.get("secure", ime.SETTING) == "0",
            "Profilul sau tastatura nu au fost restaurate.")
    print(f"PASS M032 — {check}, zero conexiuni API, fără sesiune.")


checks = {"reference": reference, "layout": layout, "accessibility": accessibility, "ime": gboard}

if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--check", choices=checks, required=True)
    args = parser.parse_args()
    try:
        run(args.out, args.check)
    except (RuntimeError, privacy.Failure, qa.rotation.Failure, qa.local.VerificationError) as error:
        sys.exit(f"FAIL M032 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M032 — {stage} — {type(error).__name__}")
