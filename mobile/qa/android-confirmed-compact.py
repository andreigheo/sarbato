#!/usr/bin/env python3
"""M008 localQa, compact 200%. Next și atingeri directe cu Gboard, fără conectare."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access, profile
from confirmed_ui import open_confirmed

spec = spec_from_file_location("confirmed_layout", Path(__file__).with_name("android-confirmed-layout.py"))
m8 = module_from_spec(spec)
spec.loader.exec_module(m8)
ui, roles, ime, require = m8.ui, m8.roles, m8.ime, m8.require
GBOARD = "com.google.android.inputmethod.latin/"
SIZE = (640, 1136)


def keyboard_top():
    match = re.search(r"type=ime frame=\[0,(\d+)\]\[640,1136\].*?visible=true",
                      ime.shell("dumpsys", "window"))
    return int(match[1]) if match else 0


def seek(targets, top=None):
    """Derulăm pe margine. frame verifică fiecare text, inclusiv câmpurile parțial vizibile."""
    observed = {}
    for step in range(20):
        scroll, items = m8.frame(large=True, observed=observed)
        left, y, right, bottom = ui.bounds(scroll)
        state = ime.ime(top is not None)
        if top is not None:
            require(GBOARD in state and keyboard_top() == bottom == top, "Gboard deplasat la derulare.")
        if all(label in items for label in targets):
            return bottom, items
        if scroll["scrollable"] != "true" or step == 19:
            break
        x, delta = str(left + (right - left) // 32), (bottom - y) // 3
        ui.shell("input", "swipe", x, str(bottom - delta), x, str(y + delta), "650")
        sleep(.6)
    raise RuntimeError("Ținte inaccesibile — " + m8.details((*targets, "ScrollView"), observed))


def check_editor(path, full, before, *targets):
    """Fără atingere sau derulare suplimentară după schimbarea focusului."""
    label = targets[0]
    previous, observed = None, {}
    for _ in range(24):
        sleep(.35)
        top = keyboard_top()
        if not 0 < top < full - ui.MIN_PX:
            previous = None
            continue
        observed = {}
        scroll, items = m8.frame(large=True, observed=observed)
        geometry = (top, ui.bounds(scroll), *(observed.get(key) for key in targets))
        if geometry == previous and ui.bounds(scroll)[3] == top:
            break
        previous = geometry
    else:
        raise RuntimeError("Gboard sau formular instabil — " + m8.details((*targets, "ScrollView"), observed))
    state = ime.ime(True)
    require(GBOARD in state and keyboard_top() == top, "Gboard nu mai este stabil.")
    require(all(key in items for key in targets), f"Țintă tăiată, IME y={top} — "
            + m8.details((*targets, "ScrollView"), observed))
    require(items[label]["focused"] == "true", f"Focus incorect — {label}")
    if label == m8.EMAIL:
        # Atingem tasta de acțiune exclusiv pentru editorul Email cu IME_ACTION_NEXT.
        number = r"(0x[\da-fA-F]+|\d+)"
        for block in state.split("imeOptions=")[1:]:
            options = re.match(number, block)
            field = re.search(r"\bfieldId=" + number, block)
            package = re.search(r"\bpackageName=(\S+)", block)
            if options and field and package and package[1] == ui.PKG and int(field[1], 0) == 201:
                require(int(options[1], 0) & 255 == 5, "Acțiunea Email nu este Next.")
                break
        else:
            raise RuntimeError("EditorInfo indisponibil pentru Email.")
    for key in targets:
        x, y, r, b = ui.bounds(before[key])
        node = items.get(key)
        require(node and ui.bounds(node)[::2] == (x, r)
                and ui.bounds(node)[3] - ui.bounds(node)[1] == b - y,
                f"Țintă acoperită, IME y={top}, inițial {before[key]['bounds']} — "
                + m8.details((key,), observed))
        print(f"{key} bounds={node['bounds']}, distanță IME={top - ui.bounds(node)[3]} px", flush=True)
    ui.capture(path, *SIZE)
    return top


def compact(out):
    with profile("compact"):
        _access.put("system", "font_scale", "2.0")
        sleep(2)
        require(ui.display() == ("640x1136", "320", "2.0", "yes", False), "Profil compact 200% incorect.")
        saved = _access.get("secure", ime.SETTING)
        try:
            _access.put("secure", ime.SETTING, "1")
            password = (m8.PASSWORD, m8.EYE)
            full, before = seek((m8.EMAIL, *password))
            roles.click(before[m8.EMAIL])
            top = check_editor(out / "compact-ime-email.png", full, before, m8.EMAIL)
            # Centrul tastei Next din M005/ime/compact-ime.png la 640×1136.
            require(keyboard_top() == top and top < 1037 < full, "Next în afara tastaturii.")
            ui.shell("input", "tap", "588", "1037")
            check_editor(out / "compact-ime-next.png", full, before, *password)
            print("PASS compact 200% — Email → Next → Parolă și ochi integral vizibile.", flush=True)
            roles.key("BACK")
            ime.ime(False)
            full, before = seek(password)
            roles.click(before[m8.PASSWORD])
            top = check_editor(out / "compact-ime-password.png", full, before, *password)
            _, items = seek((m8.MAGIC,), top)
            ui.capture(out / "compact-ime-last.png", *SIZE)
            print(f"{m8.MAGIC} bounds={items[m8.MAGIC]['bounds']}, IME y={top}", flush=True)
            roles.key("BACK")
            ime.ime(False)
        finally:
            _access.put("secure", ime.SETTING, saved)
            require(_access.get("secure", ime.SETTING) == saved, "Setarea IME nu a fost restaurată.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    out = parser.parse_args().output
    m8.privacy.preflight()
    require(ui.display() == ("500x1055", "200", "1.0", "no", False) and not _access.bound()
            and _access.get("secure", "default_input_method").startswith(GBOARD),
            "Este necesar profilul inițial cu Gboard și fără TalkBack.")
    out.mkdir(parents=True, exist_ok=True)
    try:
        nodes = open_confirmed()
        m8.privacy.offline()
        m8.reference([n.attrib for n in nodes if n.get("package") == ui.PKG])
        compact(out)
        m8.restored("compact 200% cu Gboard")
    finally:
        roles.shell("am", "force-stop", ui.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, m8.privacy.Failure, m8.qa.rotation.Failure, m8.qa.intents.Failure,
            m8.qa.local.VerificationError) as error:
        sys.exit(f"FAIL M008 compact — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M008 compact — test întrerupt sau infrastructură indisponibilă.")
