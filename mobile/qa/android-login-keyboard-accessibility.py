#!/usr/bin/env python3
"""M019 localQa — TalkBack și Tab peste formularul gol cu Gboard, fără text sau trimitere."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import os
from pathlib import Path
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access as access, talkback

spec = spec_from_file_location("login_layout", Path(__file__).with_name("android-login-layout.py"))
layout = module_from_spec(spec)
spec.loader.exec_module(layout)
ui, roles, ime, require = layout.ui, layout.roles, layout.ime, layout.require
ORDER = (layout.PASSWORD, layout.EYE, layout.REMEMBER, layout.RESET, ui.LOGIN)
BASE = ("500x1055", "200", "1.0", "no", False)


def prepare():
    require("Status: ok" in ime.shell("am", "start", "-S", "-W", *roles.LAUNCH), "Pornire eșuată.")
    sleep(2)
    ime.tap(ime.welcome(), "Button", ui.LOGIN)
    sleep(.7)
    scroll, initial = layout.reference()
    full = ui.bounds(scroll)[3]
    original = roles.instance()
    access.put("secure", ime.SETTING, "1")
    require(access.get("secure", ime.SETTING) == "1", "Activarea Gboard a eșuat.")
    # Pornim din Email pentru ca primul Tab să focalizeze Parolă.
    roles.click(initial[layout.EMAIL])
    ime.wait_for_ime(full)
    scroll, items, _ = layout.frame(keyboard=True)
    top = ui.bounds(scroll)[3]
    require(0 < top < full - ime.TARGET and layout.GBOARD in ime.ime(True)
            and layout.EMAIL in items and items[layout.EMAIL]["focused"] == "true",
            "Email fără focus sau Gboard nu este andocat.")
    targets = {}
    for label in (layout.EMAIL, *ORDER):
        require(label in items, f"Control acoperit de Gboard — {label}.")
        x, y, r, b = targets[label] = ui.bounds(items[label])
        x0, y0, r0, b0 = ui.bounds(initial[label])
        require((x, r, b - y) == (x0, r0, b0 - y0), f"Control decupat — {label}.")
    require(targets[ui.LOGIN][3] <= top - 12, "Buton prea aproape de Gboard.")
    return original, full, top, targets


def inspect_png(data, targets, expected):
    from PIL import Image

    with Image.open(BytesIO(data)) as image:
        require(image.format == "PNG" and image.size == layout.SIZE, "Captură 500×1055 invalidă.")

        def green(x, y):
            r, g, b = image.getpixel((x, y))[:3]
            return g > max(r, b) + 45

        active = [label for label, (l, t, r, b) in targets.items()
                  if all(any(green(x + d, (t + b) // 2) for d in range(5)) for x in (l, r - 5))]
        require(active == [expected], f"Inel TalkBack așteptat pe {expected}, observat {active}.")
        # Verificăm și suprafața butonului în cadrul curent, inclusiv la focusul pe editor.
        l, t, r, b = targets[ui.LOGIN]
        require(all(image.getpixel((x, y))[1] < 100
                    for x in (l + 30, r - 30) for y in (t + 8, b - 9)),
                f"Buton deplasat sau acoperit la focus pe {expected}.")


def docked(reader, original, full, top, phase):
    reader.check()
    require(roles.instance() == original, "Instanța M018 s-a schimbat în explorare.")
    state = reader.shell("dumpsys", "input_method")
    edge = ime.ime_top()
    if "mInputShown=false" in state or edge >= full - ime.TARGET:
        print(f"M019 — Gboard s-a închis în timpul explorării TalkBack ({phase}).", flush=True)
        return False
    require("mInputShown=true" in state and layout.GBOARD in state and edge == top,
            f"Gboard nu mai este confirmat la y={top} în etapa {phase}, y observat={edge}.")
    return True


def exercise(out):
    original, full, top, targets = prepare()
    pictures = {}
    layout.privacy.offline()
    layout.qa.no_saved_session()
    # UI Automator poate suspenda TalkBack. În acest bloc trimitem exclusiv Tab.
    with talkback() as reader:
        if docked(reader, original, full, top, "activare"):
            for label in ORDER:
                reader.tab()
                if not docked(reader, original, full, top, label):
                    break
                data = reader.adb("exec-out", "screencap", "-p")
                if not docked(reader, original, full, top, label):
                    break
                inspect_png(data, targets, label)
                step = layout.ORDER.index(label) + 1
                pictures[f"tab-{step:02d}.png"] = data
                print(f"M019 Tab — {label} {targets[label]}, buton {targets[ui.LOGIN]}, Gboard y={top}.",
                      flush=True)

    require(not access.bound(), "TalkBack a rămas activ.")
    if 0 < ime.ime_top() < full - ime.TARGET:
        roles.key("BACK")
    # Scriem doar cadre cu tastatura vizibilă, după reconfirmarea formularului gol.
    require(ui.bounds(layout.reference()[0])[3] == full, "Formularul nu și-a recăpătat înălțimea.")
    for name, data in pictures.items():
        with (out / name).open("xb") as file:
            file.write(data)
    require(len(pictures) == len(ORDER), "Gboard închis în explorare. Proba simultană este incompletă.")


def run(out):
    require(not os.getenv("ADB_TRACE") and ui.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == "emulator-5580", "Trasare activă sau țintă greșită.")
    layout.privacy.preflight()
    layout.qa.no_saved_session()
    require(ui.display() == BASE and not access.bound()
            and access.get("secure", "default_input_method").startswith(layout.GBOARD),
            "Este necesar profilul inițial M018 cu Gboard implicit și TalkBack oprit.")
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.glob("tab-*.png")), "Există deja capturi Tab în director.")
    saved = access.get("secure", ime.SETTING)
    try:
        exercise(out)
    finally:
        try:
            roles.shell("am", "force-stop", ui.PKG)
        finally:
            access.put("secure", ime.SETTING, saved)
            require(access.get("secure", ime.SETTING) == saved and ui.display() == BASE
                    and not access.bound(), "Restaurarea IME, temei sau TalkBack nu este confirmată.")
    print("PASS M019 — TalkBack cu Gboard, Tab de la Email până la Conectează-te, formular gol.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    try:
        run(parser.parse_args().out)
    except (RuntimeError, layout.privacy.Failure, layout.qa.rotation.Failure,
            layout.qa.local.VerificationError) as error:
        sys.exit(f"FAIL M019 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M019 — probă întreruptă sau infrastructură indisponibilă.")
