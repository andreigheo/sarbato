#!/usr/bin/env python3
"""M018 localQa — conectare normală, offline, fără cont, date introduse sau trimitere."""
import argparse
from pathlib import Path
import re
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui, _load, profile, talkback
from confirmed_ui import REMEMBER, TITLE, qa

roles, ime, privacy = map(_load, ("roles", "ime", "privacy"))
require = ui.require
SIZE = (500, 1055)
EMAIL, PASSWORD, EYE = "Email", "Parolă", "Arată parola"
RESET, MAGIC, PREFIX = "Ai uitat parola?", "Primește un link pe email", "Nu ai cont?"
CONTROLS = {"Înapoi": "ImageButton", EMAIL: "EditText", PASSWORD: "EditText", EYE: "ImageButton",
            REMEMBER: "CheckBox", RESET: "Button", ui.LOGIN: "Button", MAGIC: "Button", ui.SIGNUP: "Button"}
ORDER = tuple(CONTROLS)
TEXTS = {TITLE, EMAIL, PASSWORD, "sau", PREFIX}
EXPECTED = {*ORDER, *("text-" + label for label in TEXTS)}
GBOARD = "com.google.android.inputmethod.latin/"


def frame(size=SIZE, *, keyboard=False, tall=False):
    nodes = ui.snapshot()
    scroll = ui.find(nodes, "ScrollView")
    require(scroll and all(n["text"].strip() in {"", *TEXTS, *ORDER}
                           and n["content-desc"].strip() in ("", "Sarbato", "Înapoi", EMAIL, PASSWORD, EYE)
                           for n in nodes), "Captură refuzată — banner, date sau ecran neașteptat.")
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1]
            and (not tall or top > 0), f"Zona sigură M018 este incorectă — {rect}")
    if keyboard:
        require(ime.ime_top() == bottom, "Formularul nu se termină deasupra Gboard.")
    visible, observed = {}, {}
    for node in nodes:
        kind = node["class"].split(".")[-1]
        text = node["text"].strip()
        if kind == "TextView":
            require(text in TEXTS, "Text M018 neașteptat.")
            label = "text-" + text
        elif kind in CONTROLS.values():
            label = node["content-desc"] if kind in ("EditText", "ImageButton") else text
            require(CONTROLS.get(label) == kind and all(node[k] == "true" for k in
                    ("focusable", "enabled", "clickable")), "Control necunoscut, inactiv sau fără focus.")
            if kind == "EditText":
                require(node["text"] == "" and node["password"] == str(label == PASSWORD).lower(),
                        "Captură refuzată — editor completat sau mască incorectă.")
            if kind == "CheckBox":
                require(node["checkable"] == node["checked"] == "true", "Ține-mă conectat trebuie bifat.")
        else:
            continue
        require(label not in observed, f"Element duplicat — {label}")
        observed[label] = node["bounds"]
        if not roles.inside(node, rect):
            continue
        if label in CONTROLS:
            require(ime.reachable(nodes, node) if size == SIZE else ui.reachable(node, rect),
                    f"Țintă sub 48 dp — {label} {node['bounds']}")
        x, y, r, b = ui.bounds(node)
        for key, other in visible.items():
            ox, oy, end, lower = ui.bounds(other)
            require({key, label} == {PASSWORD, EYE} or r <= ox or end <= x or b <= oy or lower <= y,
                    f"Suprapunere — {label} {node['bounds']} și {key} {other['bounds']}")
        visible[label] = node
    return scroll, visible, observed


def reference():
    roles.instance()
    ime.ime(False)
    privacy.offline()
    qa.no_saved_session()
    scroll, items, observed = frame()
    missing = EXPECTED - items.keys()
    require(not missing, f"M018 incomplet — {sorted(missing)}, bounds={observed}")
    return scroll, items


def to_bottom(out, name, size, *, keyboard=False):
    needed = {ui.LOGIN, MAGIC, "text-" + PREFIX, ui.SIGNUP} if keyboard else EXPECTED
    seen, previous, captured = set(), None, None
    bounds = {}
    for step in range(24):
        scroll, items, observed = frame(size, keyboard=keyboard, tall=name == "tall")
        bounds.update(observed)
        geometry = {key: ui.bounds(node) for key, node in items.items()}
        if name == "landscape" and size == (1136, 640) and "text-sau" in geometry:
            # La 200% un rând are circa 100 px. UI Automator păstrează „sau” și la ruperea pe două rânduri.
            _, y, _, bottom = geometry["text-sau"]
            require(bottom - y <= 120, f"Landscape 200% — „sau” depășește un rând, {geometry['text-sau']}")
        end = scroll["scrollable"] != "true" or (ui.SIGNUP in items and geometry == previous)
        if items.keys() - seen or (end and geometry != captured):
            ime.ime(keyboard)
            ui.capture(out / f"{name}-{step:02d}.png", *size)
            captured = geometry
        seen.update(items)
        if end:
            require(needed <= seen and {ui.SIGNUP, "text-" + PREFIX} <= items.keys(),
                    f"{name} — final incomplet, lipsesc {sorted(needed - seen)}, bounds={bounds}")
            print(f"PASS {name} — ținte ≥48 dp, {ui.SIGNUP} {geometry[ui.SIGNUP]}", flush=True)
            return
        previous = geometry
        # Pe margine, în afara comenzilor de autentificare și înregistrare.
        l, top, r, bottom = ui.bounds(scroll)
        x, delta = str(l + (r - l) // 32), (bottom - top) // 3
        ui.shell("input", "swipe", x, str(bottom - delta), x, str(top + delta), "650")
        sleep(.6)
    raise RuntimeError(f"{name} — final instabil, bounds={bounds}")


def layout(out, initial):
    print("M018 —", {key: initial[1][key]["bounds"] for key in ORDER}, flush=True)
    ui.capture(out / "reference.png", *SIZE)
    instance = roles.instance()
    roles.key("HOME")
    require(b"mResumed=false" in roles.shell("dumpsys", "activity", roles.ENTRY), "Fundal neconfirmat.")
    require("Status: ok" in ui.shell("am", "start", "-W", *roles.LAUNCH)
            and roles.instance() == instance, "M018 nu a revenit în aceeași instanță.")
    reference()
    ui.capture(out / "empty-resumed.png", *SIZE)
    for name in ("compact", "tall", "landscape"):
        with profile(name):
            print(name, *ui.PROFILES[name], flush=True)
            to_bottom(out, name, tuple(map(int, ui.PROFILES[name][0].split("x"))))
        reference()


def keyboard(out, initial):
    full = ui.bounds(initial[0])[3]
    _, button_top, _, button_bottom = ui.bounds(initial[1][ui.LOGIN])
    # Pe profilul 500×1055, revealLogin rezervă 12 px deasupra editorului și 12 px sub buton.
    email_span = button_bottom - ui.bounds(initial[1][EMAIL])[1] + 24
    saved = _access.get("secure", ime.SETTING)
    require(_access.get("secure", "default_input_method").startswith(GBOARD), "Gboard nu este implicit.")
    try:
        _access.put("secure", ime.SETTING, "1")
        roles.click(initial[1][EMAIL])
        ime.wait_for_ime(full)
        for label, field_id, action, name in ((EMAIL, 201, 5, "email"), (PASSWORD, 202, 6, "password")):
            scroll, items, observed = frame(keyboard=True)
            _, viewport_top, _, top = ui.bounds(scroll)
            require(0 < top < full - 60 and label in items and items[label]["focused"] == "true"
                    and (label == EMAIL or EYE in items), f"Editor sau ochi acoperit, IME y={top} — {observed}")
            if label == PASSWORD or top - viewport_top >= email_span:
                require(ui.LOGIN in items, f"Gboard {label} — buton incomplet, IME y={top} — {observed}")
                button = ui.bounds(items[ui.LOGIN])
                require(button[3] - button[1] == button_bottom - button_top and button[3] <= top - 12,
                        f"Gboard {label} — buton decupat sau prea aproape de IME, {button}, IME y={top}")
                print(f"PASS Gboard {label} — buton {button}, tastatură la y {top}.", flush=True)
            state = ime.ime(True)
            number = r"(0x[\da-fA-F]+|\d+)"
            for block in state.split("imeOptions=")[1:]:
                options = re.match(number, block)
                field = re.search(r"\bfieldId=" + number, block)
                package = re.search(r"\bpackageName=(\S+)", block)
                if options and field and package and package[1] == ui.PKG and int(field[1], 0) == field_id:
                    require(GBOARD in state and int(options[1], 0) & 255 == action,
                            f"Gboard sau acțiune greșită — {label}")
                    break
            else:
                raise RuntimeError(f"EditorInfo indisponibil — {label}")
            ui.capture(out / f"ime-{name}.png", *SIZE)
            if label == EMAIL:
                require(ime.ime_top() == top < full - 36, "Tasta Next nu este în zona Gboard.")
                ui.shell("input", "tap", "460", str(full - 36))
                sleep(.7)
        to_bottom(out, "ime", SIZE, keyboard=True)
        roles.key("BACK")
        ime.ime(False)
    finally:
        _access.put("secure", ime.SETTING, saved)
        require(_access.get("secure", ime.SETTING) == saved, "Setarea IME nu a fost restaurată.")
    require(ui.bounds(reference()[0])[3] == full, "Formularul nu și-a recăpătat înălțimea.")
    print("PASS Gboard — Next, Parolă, Done neapăsat, Înapoi închide tastatura.")


def accessibility(out, initial):
    from PIL import Image

    targets = {label: ui.bounds(initial[1][label]) for label in ORDER}
    seen = []
    # UI Automator ar întrerupe TalkBack. Doar Tab, fără Enter sau activarea acțiunilor.
    with talkback() as reader:
        for step in range(1, len(ORDER) + 5):
            reader.tab()
            if "mInputShown=true" in reader.shell("dumpsys", "input_method"):
                roles.key("BACK")
                ime.ime(False)
            reader.check()
            path = out / f"tab-{step:02d}.png"
            ui.capture(path, *SIZE)
            with Image.open(path) as image:
                def green(x, y):
                    r, g, b = image.getpixel((x, y))[:3]
                    return g > max(r, b) + 45

                active = [label for label, (l, t, r, b) in targets.items()
                          if all(any(green(x + d, (t + b) // 2) for d in range(5))
                                 for x in (l, r - 5))]
            if not active and not seen:
                continue
            require(len(active) == 1, f"Inel TalkBack absent sau ambiguu la Tab {step} — {active}")
            if seen:
                expected = ORDER[(ORDER.index(seen[-1]) + 1) % len(ORDER)]
                require(active[0] == expected, f"Tab {step} — așteptat {expected}, primit {active[0]}")
            seen.extend(active)
            print(f"TalkBack {step} — {seen[-1]} {targets[seen[-1]]}", flush=True)
            if len(seen) == len(ORDER):
                break
        require(set(seen) == set(ORDER), f"Fără focus TalkBack — {sorted(set(ORDER) - set(seen))}")
    require(not _access.bound(), "TalkBack a rămas activ.")
    reference()


def main():
    checks = {"layout": layout, "ime": keyboard, "accessibility": accessibility}
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--check", choices=checks, required=True)
    args = parser.parse_args()
    privacy.preflight()
    require(ui.display() == ("500x1055", "200", "1.0", "no", False) and not _access.bound(),
            "Este necesar profilul inițial 500×1055 fără TalkBack.")
    qa.no_saved_session()
    args.out.mkdir(parents=True, exist_ok=True)
    try:
        require("Status: ok" in ui.shell("am", "start", "-S", "-W", *roles.LAUNCH), "Lansare eșuată.")
        sleep(2)
        ime.tap(ime.welcome(), "Button", ui.LOGIN)
        sleep(.7)
        checks[args.check](args.out, reference())
        print(f"PASS M018 {args.check} — offline, formular gol, fără banner sau sesiune.", flush=True)
    finally:
        roles.shell("am", "force-stop", ui.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, privacy.Failure, qa.rotation.Failure, qa.local.VerificationError) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M018 — test întrerupt sau infrastructură indisponibilă.")
