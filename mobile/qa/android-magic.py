#!/usr/bin/env python3
"""M029 localQa — M002 → M018 → conectare prin link, offline, fără trimitere."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import os
from pathlib import Path
import re
import secrets
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import profile, talkback

spec = spec_from_file_location("entry", Path(__file__).with_name("android-login-keyboard-errors.py"))
entry = module_from_spec(spec)
spec.loader.exec_module(entry)
ui, ime, roles, login = entry.ui, entry.ime, entry.roles, entry.login
qa, privacy, access, require = entry.qa, entry.privacy, entry.access, entry.require
active_entry = entry.errors.load("confirmed-actions").active_entry
SIZE, GBOARD = entry.keyboard.layout.SIZE, entry.keyboard.layout.GBOARD
ADDRESS, EMAIL = login.ADDRESS, entry.EMAIL
BACK, SEND, USE = "Înapoi", "Trimite linkul", "Folosește parola"
TITLE, INFO = "Conectare fără parolă", "Îți trimitem pe email un link de conectare."
LABEL = "Etichetă Email"
CONTROLS = {BACK: "ImageButton", EMAIL: "EditText", SEND: "Button", USE: "Button"}
ORDER = tuple(CONTROLS)
EXPECTED = {*ORDER, TITLE, INFO, LABEL}


def frame(address, size=SIZE, *, tall=False):
    nodes = ui.snapshot()
    scrolls = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    require(len(scrolls) == 1, "M029 — zona de derulare lipsește sau este ambiguă.")
    scroll = scrolls[0]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1] and (not tall or top > 0),
            f"Zona sigură M029 este incorectă — {rect}.")
    items, observed = {}, {}
    for node in nodes:
        kind = node["class"].split(".")[-1]
        text = " ".join(node["text"].split())
        desc = node["content-desc"].strip()
        require(text in {"", address, TITLE, INFO, EMAIL, SEND, USE}
                and desc in {"", "Sarbato", BACK, EMAIL, SEND, USE},
                "Captură refuzată — conținut neașteptat pe M029.")
        if kind == "TextView":
            require(text in (TITLE, INFO, EMAIL), "Text M029 neașteptat.")
            label = LABEL if text == EMAIL else text
        elif kind in CONTROLS.values():
            label = text if kind == "Button" else desc
            require(CONTROLS.get(label) == kind and all(node[k] == "true" for k in
                    ("enabled", "clickable", "focusable")), "Control M029 necunoscut sau inactiv.")
            if kind == "EditText":
                require(node["text"] == address and node["password"] == "false",
                        "Editorul Email nu corespunde stării așteptate.")
        else:
            require(node["clickable"] != "true", "Control suplimentar pe M029.")
            continue
        require(label not in observed, f"Element duplicat — {label}.")
        observed[label] = node["bounds"]
        if not roles.inside(node, rect):
            continue
        if label in CONTROLS:
            require(ime.reachable(nodes, node) if size == SIZE else ui.reachable(node, rect),
                    f"Țintă sub 48 dp — {label} {node['bounds']}.")
        x, y, r, b = ui.bounds(node)
        for key, other in items.items():
            l2, t2, r2, b2 = ui.bounds(other)
            require(r <= l2 or r2 <= x or b <= t2 or b2 <= y, f"Suprapunere — {label} și {key}.")
        items[label] = node
    require(observed, "Lipsesc elementele M029.")
    return scroll, items, observed


def page(address, *, unfocused=True):
    privacy.offline()
    scroll, items, observed = frame(address)
    require(ui.bounds(scroll)[3] == entry.keyboard.FULL and EXPECTED == items.keys(),
            f"M029 incomplet — lipsesc {sorted(EXPECTED - items.keys())}, limite {observed}.")
    if unfocused:
        require(not any(items[k]["focused"] == "true" for k in ORDER), "Focus automat la intrarea în M029.")
    ime.ime(False)
    roles.instance()
    return items


def open_magic(nodes, address):
    button = login.control(nodes, "Button", login.MAGIC)
    require(ime.reachable(nodes, button), "Acțiunea de intrare în M029 este acoperită.")
    roles.click(button)
    return page(address)


def leave(items, action, address):
    require(action in (BACK, USE), "Acțiune de întoarcere nepermisă.")
    roles.click(items[action])
    nodes = entry.errors.inspect(address, 0)
    login.control(nodes, "Button", login.MAGIC)
    return nodes


def reference(out, items):
    original = active_entry()
    ui.capture(out / "android.png", *SIZE)
    roles.key("HOME")
    require(b"mResumed=false" in roles.shell("dumpsys", "activity", roles.ENTRY),
            "HOME nu a trecut activitatea în fundal.")
    require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    sleep(.7)
    resumed = page(ADDRESS)
    require(active_entry() == original and all(ui.bounds(items[k]) == ui.bounds(resumed[k])
            for k in EXPECTED), "Instanța sau geometria M029 s-a schimbat după HOME.")
    ui.capture(out / "resumed.png", *SIZE)
    nodes = leave(resumed, USE, ADDRESS)
    leave(open_magic(nodes, ADDRESS), BACK, ADDRESS)
    print("PASS M029 — HOME, adresă păstrată, parolă eliminată, redeschidere și săgeată Înapoi.")


def traverse(out, name, size, *, keyboard=False):
    seen, previous, captured = set(), None, None
    for step in range(24):
        scroll, items, observed = frame(ADDRESS, size, tall=name == "tall")
        if keyboard:
            require(GBOARD in ime.ime(True) and ime.ime_top() == ui.bounds(scroll)[3],
                    "Gboard s-a închis sau a acoperit formularul.")
        else:
            ime.ime(False)
        geometry = {key: ui.bounds(node) for key, node in items.items()}
        end = scroll["scrollable"] != "true" or (USE in items and geometry == previous)
        if items.keys() - seen or (end and geometry != captured):
            ui.capture(out / f"{name}-{'bottom' if end else step}.png", *size)
            captured = geometry
        seen.update(items)
        if end:
            needed = {SEND, USE} if keyboard else EXPECTED
            require(needed <= seen and USE in items,
                    f"{name} — elemente lipsă {sorted(needed - seen)}, limite {observed}.")
            print(f"PASS {name} — ținte ≥48 dp, final {USE} {geometry[USE]}.", flush=True)
            return
        previous = geometry
        login.draft.swipe(scroll)
    raise RuntimeError(f"{name} — nu s-a ajuns la finalul formularului.")


def layout(out, items):
    for name in ("compact", "tall", "landscape"):
        with profile(name):
            size, density, _, night, cutout = ui.PROFILES[name]
            if ui.display()[2] != "2.0":
                access.put("system", "font_scale", "2.0")
                sleep(2)
            require(ui.display() == (size, density, "2.0", night, cutout), f"Profil {name} incorect.")
            traverse(out, name, tuple(map(int, size.split("x"))))
        page(ADDRESS)


def gboard(out, items):
    require(access.get("secure", "default_input_method").startswith(GBOARD), "Gboard nu este implicit.")
    with login.draft.setting("secure", ime.SETTING, "1"):
        roles.click(items[EMAIL])
        ime.wait_for_ime(entry.keyboard.FULL)
        scroll, visible, _ = frame(ADDRESS)
        top = ime.ime_top()
        require(0 < top == ui.bounds(scroll)[3] < entry.keyboard.FULL - ime.TARGET
                and EMAIL in visible and visible[EMAIL]["focused"] == "true",
                "Email nu are focus sau este acoperit de Gboard.")
        state = ime.ime(True)
        # EditorInfo pentru aplicația curentă. Nu apăsăm Done.
        options = next((re.search(r"\bimeOptions=(0x[\da-fA-F]+|\d+)", block)
                        for block in re.split(r"\binputType=", state)[1:]
                        if f"packageName={ui.PKG}" in block and re.search(r"\bfieldId=(?:0x0*123|291)\b", block)), None)
        require(GBOARD in state and options and int(options[1], 0) & 255 == 6,
                "Editorul M029 nu oferă Gata în Gboard.")
        ui.capture(out / "gboard.png", *SIZE)
        traverse(out, "ime", SIZE, keyboard=True)
        roles.key("BACK")
        ime.ime(False)
    page(ADDRESS, unfocused=False)
    print(f"PASS M029 — Gboard y={top}, Gata neapăsat, Înapoi închide tastatura.")


def accessibility(out, items):
    from PIL import Image

    targets = {key: ui.bounds(items[key]) for key in ORDER}
    pictures, seen = [], []
    # UI Automator suspendă TalkBack. Între validările formularului folosim numai Tab și dumpsys.
    with talkback() as reader:
        for _ in range(len(ORDER) + 4):
            reader.tab()
            if "mInputShown=true" in reader.shell("dumpsys", "input_method"):
                roles.key("BACK")
                ime.ime(False)
            reader.check()
            png = reader.adb("exec-out", "screencap", "-p")
            reader.check()
            with Image.open(BytesIO(png)) as image:
                require(image.format == "PNG" and image.size == SIZE, "Captură TalkBack invalidă.")

                def green(x, y):
                    r, g, b = image.getpixel((x, y))[:3]
                    return g > max(r, b) + 45

                active = [key for key, (l, t, r, b) in targets.items()
                          if all(any(green(x + d, (t + b) // 2) for d in range(5)) for x in (l, r - 5))]
            if not active and not seen:
                continue
            require(len(active) == 1, "Inel TalkBack absent sau ambiguu.")
            if seen:
                require(active[0] == ORDER[(ORDER.index(seen[-1]) + 1) % len(ORDER)],
                        f"Ordine Tab incorectă după {seen[-1]}.")
            seen.extend(active)
            pictures.append(png)
            print(f"M029 Tab {len(seen)} — {active[0]} {targets[active[0]]}", flush=True)
            if len(seen) == len(ORDER):
                break
    require(not access.bound() and set(seen) == set(ORDER), "Traseu Tab incomplet sau TalkBack nerestaurat.")
    page(ADDRESS, unfocused=False)
    for step, png in enumerate(pictures, 1):
        with (out / f"tab-{step:02d}.png").open("xb") as file:
            file.write(png)


def run(out, check):
    require(not os.getenv("ADB_TRACE") and ui.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == "emulator-5580" and ADDRESS == "ana@example.com", "Configurație incorectă.")
    privacy.preflight()
    require(ui.display() == login.draft.BASE and not access.bound(), "Profil inițial incorect.")
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    with login.draft.setting("system", "show_password", "0"):
        try:
            nodes, _ = entry.open_login()
            # Confirmăm navigarea fără adresă înainte să completăm M018.
            nodes = leave(open_magic(nodes, ""), USE, "")
            print("PASS M029 — intrare și întoarcere fără adresă.", flush=True)
            roles.click(login.control(nodes, "EditText", EMAIL), ADDRESS)
            nodes = entry.errors.inspect(ADDRESS, 0)
            if check == "reference":
                roles.click(login.control(nodes, "EditText", entry.PASSWORD), "Qa7" + secrets.token_hex(4))
                sleep(1.7)
                nodes = entry.errors.inspect(ADDRESS, 11)
            items = open_magic(nodes, ADDRESS)
            checks[check](out, items)
            privacy.offline()
            qa.no_saved_session()
        finally:
            ime.shell("am", "force-stop", ui.PKG)
    require(ui.display() == login.draft.BASE and access.get("secure", ime.SETTING) == "0",
            "Profilul inițial nu a fost restaurat.")
    print(f"PASS M029 — {check}, offline, fără trimitere sau sesiune.")


checks = {"reference": reference, "layout": layout, "ime": gboard, "accessibility": accessibility}

if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--check", choices=checks, required=True)
    args = parser.parse_args()
    try:
        run(args.out, args.check)
    except (RuntimeError, privacy.Failure, qa.rotation.Failure, qa.local.VerificationError) as error:
        sys.exit(f"FAIL M029 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M029 — {type(error).__name__}")
