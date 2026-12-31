#!/usr/bin/env python3
"""M008 localQa după confirmarea prin cod. Nu autentifică și nu cere alt email."""
import argparse
from pathlib import Path
import re
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui, _load, profile, talkback
from confirmed_ui import open_confirmed, ADDRESS, BANNER, REMEMBER, TITLE, qa

roles, ime, privacy = map(_load, ("roles", "ime", "privacy"))
require = ui.require
EMAIL, PASSWORD, EYE = "Email", "Parolă", "Arată parola"
RESET, LOGIN, MAGIC = "Ai uitat parola?", "Conectează-te", "Primește un link pe email"
CONTROLS = {"Înapoi": "ImageButton", EMAIL: "EditText", PASSWORD: "EditText", EYE: "ImageButton",
            REMEMBER: "CheckBox", RESET: "Button", LOGIN: "Button", MAGIC: "Button"}
ORDER = tuple(CONTROLS)
EXPECTED = {*ORDER, TITLE, BANNER, "sau", "label-email", "label-password"}
ALLOWED = {*ORDER, "", ADDRESS, TITLE, BANNER, "sau"}


def details(labels, observed):
    return ", ".join(f"{key} bounds={observed.get(key, 'absent din arbore')}" for key in sorted(labels))


def frame(nodes=None, *, large=False, observed=None):
    """În timpul derulării, cerem valori sigure chiar și pentru câmpurile tăiate."""
    nodes = ui.snapshot() if nodes is None else nodes
    scroll = ui.find(nodes, "ScrollView")
    require(scroll and all(n["text"].strip() in ALLOWED for n in nodes),
            "Captură refuzată — ecran sau text neașteptat.")
    rect = ui.bounds(scroll)
    if observed is None:
        observed = {}
    observed["ScrollView"] = scroll["bounds"]
    visible = {}
    for node in nodes:
        kind = node["class"].split(".")[-1]
        if kind == "EditText":
            label = node["content-desc"]
            require((label == EMAIL and node["text"] == ADDRESS and node["password"] == "false")
                    or (label == PASSWORD and node["text"] == "" and node["password"] == "true"),
                    "Captură refuzată — identitate sau parolă incorectă.")
        if kind == "CheckBox":
            require(node["checkable"] == node["checked"] == "true", "Opțiunea de conectare nu este bifată.")
        if kind == "TextView":
            text = node["text"].strip()
            key = {EMAIL: "label-email", PASSWORD: "label-password"}.get(text, text)
            if key in (TITLE, BANNER, "sau", "label-email", "label-password"):
                observed[key] = node["bounds"]
                if roles.inside(node, rect):
                    require(key not in visible, "Text M008 duplicat.")
                    visible[key] = node
        if kind not in CONTROLS.values():
            continue
        attr = "content-desc" if kind in ("ImageButton", "EditText") else "text"
        label = node[attr].strip()
        require(CONTROLS.get(label) == kind and label not in visible,
                "Control M008 necunoscut sau duplicat.")
        observed[label] = node["bounds"]
        target = details((label, "ScrollView"), observed)
        require(node["focusable"] == node["clickable"] == node["enabled"] == "true",
                f"Control inactiv sau fără focus — {target}")
        if roles.inside(node, rect):
            require(ui.reachable(node, rect) if large else ime.reachable(nodes, node),
                    f"Țintă sub 48 dp — {target}")
            visible[label] = node
    boxes = [(key, ui.bounds(n)) for key, n in visible.items()]
    for i, (key, (x, y, r, b)) in enumerate(boxes):
        for other, (ox, oy, right, bottom) in boxes[:i]:
            if {key, other} != {PASSWORD, EYE}:
                require(r <= ox or right <= x or b <= oy or bottom <= y,
                        "Suprapunere M008 — " + details((key, other), observed))
    return scroll, visible


def reference(nodes=None):
    ime.ime(False)
    observed = {}
    scroll, items = frame(nodes, observed=observed)
    missing = EXPECTED - items.keys()
    require(not missing, "M008 incomplet — " + details(missing | {"ScrollView"}, observed))
    return scroll, items


def restored(stage):
    current = reference()
    qa.no_saved_session()
    privacy.offline()
    print(f"PASS revenire {stage} — M008 complet, fără sesiune, offline.", flush=True)
    return current


def to_bottom(out, name, size, keyboard=False):
    seen, previous, captured = set(), None, None
    bounds = {}
    needed = {LOGIN, MAGIC} if keyboard else EXPECTED
    observed = {}

    def fail(reason):
        labels = (needed - seen) | {"ScrollView"}
        if MAGIC not in items:
            labels.add(MAGIC)
        raise RuntimeError(f"{name} — {reason}. Ultimele poziții observate — " + details(labels, observed))

    for step in range(24):
        scroll, items = frame(large=not keyboard, observed=observed)
        l, top, r, bottom = ui.bounds(scroll)
        if keyboard:
            ime.ime(True)
            require(bottom == ime.ime_top(), "Formularul nu mai este aliniat cu Gboard.")
        if name == "tall":
            require(top > 0, "Decupajul nu are spațiu rezervat.")
        geometry = {key: ui.bounds(n) for key, n in items.items()}
        for key in items.keys() & CONTROLS.keys():
            bounds.setdefault(key, items[key]["bounds"])
        end = MAGIC in items and (geometry == previous or scroll["scrollable"] != "true")
        if items.keys() - seen or (end and geometry != captured):
            ui.capture(out / f"{name}-{step:02d}.png", *size)
            captured = geometry
        seen.update(items)
        if end:
            if not needed <= seen:
                fail("elemente tăiate sau lipsă")
            print(f"{name} — " + details(bounds.keys(), bounds), flush=True)
            print(f"PASS {name} — ultima acțiune vizibilă, țintă ≥48 dp", geometry[MAGIC], flush=True)
            return
        if scroll["scrollable"] != "true":
            fail("ultima acțiune este inaccesibilă")
        previous = geometry
        # Glisăm pe margine, în afara butoanelor și a editorului de parolă.
        x, delta = str(l + (r - l) // 32), (bottom - top) // 3
        ui.shell("input", "swipe", x, str(bottom - delta), x, str(top + delta), "650")
        sleep(.6)
    fail("derulare fără final stabil")


def layout(out, initial):
    print("M008 — " + details(ORDER, {k: initial[1][k]["bounds"] for k in ORDER}), flush=True)
    ui.capture(out / "reference.png", 500, 1055)
    roles.key("HOME")
    require(b"mResumed=false" in roles.shell("dumpsys", "activity", roles.ENTRY), "Fundal neconfirmat.")
    require("Status: ok" in ui.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    roles.instance()
    restored("HOME")
    ui.capture(out / "resumed.png", 500, 1055)
    for name in ("compact", "tall", "landscape"):
        with profile(name):
            print(name, *ui.display(), "animator_duration_scale",
                  ui.shell("settings", "get", "global", "animator_duration_scale").strip(), flush=True)
            size = tuple(map(int, ui.PROFILES[name][0].split("x")))
            to_bottom(out, name, size)
        current = restored(name)
    return current


def accessibility(out, initial):
    from PIL import Image

    targets = {label: ui.bounds(initial[1][label]) for label in ORDER}
    positions = {label: initial[1][label]["bounds"] for label in ORDER}
    # Doar Tab și închiderea IME. UI Automator ar suspenda TalkBack.
    with talkback() as reader:
        seen = []
        for step in range(1, len(ORDER) + 5):
            reader.tab()
            if "mInputShown=true" in reader.shell("dumpsys", "input_method"):
                roles.key("BACK")
                ime.ime(False)
            reader.check()
            path = out / f"tab-{step:02d}.png"
            ui.capture(path, 500, 1055)
            with Image.open(path) as image:
                def green(x, y):
                    r, g, b = image.getpixel((x, y))[:3]
                    return g > max(r, b) + 45

                active = [label for label, (l, t, r, b) in targets.items()
                          if all(any(green(x + d, (t + b) // 2) for d in range(5))
                                 for x in (l, r - 5))]
            if not active and not seen:
                continue
            expected = ORDER[(ORDER.index(seen[-1]) + 1) % len(ORDER)] if seen else None
            require(len(active) == 1, "Inel TalkBack absent sau ambiguu — "
                    + details(active or ([expected] if expected else ORDER), positions))
            if seen:
                require(active[0] == expected, f"Ordine Tab incorectă după {seen[-1]} — "
                        + details((expected, active[0]), positions))
            seen.extend(active)
            print(f"TalkBack {step} — {seen[-1]}", flush=True)
            if len(seen) == len(ORDER):
                break
        require(set(seen) == set(ORDER), "Fără focus TalkBack — " + details(set(ORDER) - set(seen), positions))
    require(not _access.bound(), "TalkBack a rămas activ.")
    return restored("TalkBack")


def keyboard(out, initial):
    scroll, items = initial
    full = ui.bounds(scroll)[3]
    saved = _access.get("secure", ime.SETTING)
    gboard = "com.google.android.inputmethod.latin/"
    require(_access.get("secure", "default_input_method").startswith(gboard), "Gboard nu este implicit.")
    try:
        _access.put("secure", ime.SETTING, "1")
        roles.click(items[EMAIL])
        ime.wait_for_ime(full)
        for label, field_id, action, name in ((EMAIL, 201, 5, "email"), (PASSWORD, 202, 6, "password")):
            observed = {}
            scroll, items = frame(observed=observed)
            top = ime.ime_top()
            require(label in items and items[label]["focused"] == "true" and ui.bounds(scroll)[3] == top
                    and 0 < top < full - 60, f"Editor acoperit sau fără focus, IME y={top} — "
                    + details((label, "ScrollView"), observed))
            state = ime.ime(True)
            number = r"(0x[\da-fA-F]+|\d+)"
            for block in state.split("imeOptions=")[1:]:
                options = re.match(number, block)
                field = re.search(r"\bfieldId=" + number, block)
                if options and field and f"packageName={ui.PKG}" in block and int(field[1], 0) == field_id:
                    require(gboard in state and int(options[1], 0) & 255 == action,
                            f"Gboard sau acțiune IME incorectă — {label}")
                    break
            else:
                raise RuntimeError(f"EditorInfo indisponibil — {label}")
            if label == PASSWORD:
                require(EYE in items, "Control acoperit — " + details((EYE, "ScrollView"), observed))
            ui.capture(out / f"ime-{name}.png", 500, 1055)
            if label == EMAIL:
                # Aceeași tastă Next ca în M003 la 500×1055. Nu apăsăm Done.
                ui.shell("input", "tap", "460", str(full - 36))
                sleep(.7)
        to_bottom(out, "ime", (500, 1055), keyboard=True)
        roles.key("BACK")
        ime.ime(False)  # Verificăm efectul Back înainte să dezactivăm tastatura virtuală.
    finally:
        _access.put("secure", ime.SETTING, saved)
        require(_access.get("secure", ime.SETTING) == saved, "Setarea IME nu a fost restaurată.")
    current = restored("Gboard")
    require(ui.bounds(current[0])[3] == full, "Formularul nu și-a recăpătat înălțimea.")
    print("PASS Gboard — Email → Parolă, Done neapăsat, Înapoi închide tastatura.")
    return current


def combined(out, initial):
    def focus(state):
        return [label for label in ORDER if state[1][label]["focused"] == "true"]

    current = layout(out, initial)
    current = keyboard(out, current)
    # Back închide Gboard, dar poate păstra focusul pe Parolă. Recreăm numai atunci.
    if focus(current) != focus(initial):
        before = roles.instance()
        try:
            ui.shell("cmd", "uimode", "night", "yes")
            sleep(1)
            dark = roles.instance()
            require(dark != before, "EntryActivity nu s-a recreat înainte de TalkBack.")
        finally:
            ui.shell("cmd", "uimode", "night", "no")
            sleep(1)
        require(roles.instance() != dark and ui.display() == ("500x1055", "200", "1.0", "no", False),
                "Nu s-a restaurat profilul inițial înainte de TalkBack.")
        current = restored("recreare")
        require(focus(current) == focus(initial), f"Focus diferit de cel inițial — {focus(current)}.")
    accessibility(out, current)
    print("PASS M008 — layout, IME și TalkBack cu o singură confirmare.", flush=True)


def main():
    checks = {"layout": layout, "accessibility": accessibility, "ime": keyboard, "all": combined}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", choices=checks, default="layout")
    args = parser.parse_args()
    privacy.preflight()
    require(ui.display() == ("500x1055", "200", "1.0", "no", False) and not _access.bound(),
            "Este necesar profilul inițial 500×1055 fără TalkBack.")
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        nodes = open_confirmed()
        privacy.offline()
        initial = reference([n.attrib for n in nodes if n.get("package") == ui.PKG])
        checks[args.check](args.output, initial)
    finally:
        roles.shell("am", "force-stop", ui.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL M008 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M008 — test întrerupt sau infrastructură indisponibilă.")
