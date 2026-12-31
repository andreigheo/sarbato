#!/usr/bin/env python3
"""M019 — Gboard, direct tap, scroll and return on three physical-size profiles."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("layout", Path(__file__).with_name("android-login-layout.py"))
layout = module_from_spec(spec)
spec.loader.exec_module(layout)
ui, roles, ime, access = layout.ui, layout.roles, layout.ime, layout._access
require = ui.require


def keyboard_top(size):
    w, h = size
    rect = re.search(rf"type=ime frame=\[0,(\d+)\]\[{w},{h}\].*?visible=true", ime.shell("dumpsys", "window"))
    return int(rect[1]) if rect else 0


def inspect(name, size, target, *, keyboard=False, direct=False):
    for _ in range(34):
        scroll, items, observed = layout.frame(size, tall=name == "tall")
        left, top, right, bottom = ui.bounds(scroll)
        if keyboard:
            require(layout.GBOARD in ime.ime(True) and keyboard_top(size) == bottom,
                    f"{name} — limite Gboard incorecte, {bottom}.")
        if all(label in items for label in target):
            return bottom, items
        if direct or scroll["scrollable"] != "true":
            break
        x, step = str(left + (right-left)//32), (bottom-top)//3
        if keyboard and bottom - top < 250:
            # Move faster between buttons, then avoid skipping a fully visible position.
            step = 71 if target[0] in observed else 44
        ui.shell("input", "swipe", x, str(bottom-step), x, str(top+step), "420")
        sleep(.42)
    raise RuntimeError(f"{name} — {target} inaccesibil, zona {top}–{bottom}, {observed}")


def exercise(name, out):
    with layout.profile(name):
        size = tuple(map(int, ui.PROFILES[name][0].split("x")))
        if name == "compact":
            access.put("system", "font_scale", "2.0")
            sleep(1.6)
            require(ui.display()[2] == "2.0", "Font 200% indisponibil.")
        target = (layout.PASSWORD, layout.EYE)
        full, before = inspect(name, size, target)
        roles.click(before[layout.PASSWORD])
        for _ in range(40):
            if 0 < keyboard_top(size) < full - 96:
                break
            sleep(.25)
        else:
            visible = re.search(r"type=ime frame=(\[[0-9,]+\]\[[0-9,]+\]).*?visible=true", ime.shell("dumpsys", "window"))
            raise RuntimeError(f"{name} — limită Gboard indisponibilă, IME {visible[1] if visible else None}, zona inițială {full}.")
        sleep(.8)
        bottom, items = inspect(name, size, target, keyboard=True, direct=True)
        for label in target:
            x,y,r,b = ui.bounds(items[label])
            x0,y0,r0,b0 = ui.bounds(before[label])
            require((x, r, b-y) == (x0, r0, b0-y0), f"{name} — {label} decupat.")
        require(items[layout.PASSWORD]["focused"] == "true", f"{name} — focus pierdut.")
        ui.capture(out / f"{name}-password.png", *size)
        print(f"PASS {name} — Parolă {items[layout.PASSWORD]['bounds']}, ochi {items[layout.EYE]['bounds']}, IME y={bottom}.", flush=True)
        for what, key in (("login", ui.LOGIN), ("signup", ui.SIGNUP)):
            edge, items = inspect(name, size, (key,), keyboard=True)
            require(edge == bottom, f"{name} — Gboard deplasat.")
            ui.capture(out / f"{name}-{what}.png", *size)
            if key == ui.LOGIN:
                # UI Automator can include pixels clipped by ScrollView's bottom padding.
                from PIL import Image
                l, t, r, b = ui.bounds(items[key])
                with Image.open(out / f"{name}-{what}.png") as capture:
                    require(all(capture.getpixel((x, y))[1] < 100
                                for x in (l+55, r-55) for y in (t+2, b-3)),
                            f"{name} — butonul este decupat la margine.")
            print(f"PASS {name} — {key} {items[key]['bounds']} deasupra Gboard.", flush=True)
        roles.key("BACK")
        sleep(.45)
        ime.ime(False)
        roles.instance()


def run(output):
    layout.privacy.preflight()
    layout.qa.no_saved_session()
    require(access.get("secure", "default_input_method").startswith(layout.GBOARD)
            and not access.bound(), "Este necesar Gboard implicit fără TalkBack.")
    output.mkdir(parents=True, exist_ok=True)
    saved = access.get("secure", ime.SETTING)
    try:
        require("Status: ok" in ui.shell("am", "start", "-S", "-W", *roles.LAUNCH), "Pornire eșuată.")
        sleep(2)
        ime.tap(ime.welcome(), "Button", ui.LOGIN)
        sleep(.7)
        layout.reference()
        access.put("secure", ime.SETTING, "1")
        for name in ("compact", "tall", "landscape"):
            try:
                exercise(name, output)
            finally:
                print("Restaurare", name, ui.display(), flush=True)
            layout.reference()
    finally:
        roles.shell("am", "force-stop", ui.PKG)
        access.put("secure", ime.SETTING, saved)
        require(access.get("secure", ime.SETTING) == saved, "Setarea Gboard nu a fost restaurată.")
    layout.qa.no_saved_session()
    layout.privacy.offline()
    print("PASS M019 — profiluri cu tastatură, revenire și restaurare, fără sesiune.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("output", type=Path)
    try:
        run(parser.parse_args().output)
    except (RuntimeError, layout.privacy.Failure, layout.qa.rotation.Failure, layout.qa.local.VerificationError) as error:
        sys.exit(f"FAIL M019 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M019 — {type(error).__name__}")
