#!/usr/bin/env python3
"""M007 offline pe Sarbato localQa. Numai codul sintetic din referință, fără trimitere."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui, profile, talkback
from verification_ui import ADDRESS, open_page, roles

spec = spec_from_file_location("verification_layout", Path(__file__).with_name("android-verification-layout.py"))
m6 = module_from_spec(spec)
spec.loader.exec_module(m6)
require, ime = ui.require, m6.ime
VALUE = "482615"
PROMPT = f"Introdu codul primit la\n{ADDRESS}."
ORDER = (m6.BACK, m6.CODE, m6.CONFIRM, m6.RESEND)
PAGE = (m6.BACK, m6.TITLE, PROMPT, m6.CODE, m6.CONFIRM, m6.RESEND)


def keys(*names):
    ui.shell("input", "keyevent", *("KEYCODE_" + name for name in names))
    sleep(.35)


def editing(value=VALUE, minimum=60, complete=True, *, nodes=None):
    if nodes is None:
        nodes = ui.snapshot()
    scrolls = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    require(len(scrolls) == 1, "M007 fără zonă de derulare unică.")
    rect = ui.bounds(scrolls[0])
    require(not any({n["content-desc"], n["text"]} & {m6.MAIL, m6.CHANGE} for n in nodes),
            "Plicul sau schimbarea adresei este încă accesibilă în M007.")
    fields = [n for n in nodes if n["class"] == "android.widget.EditText"]
    require(len(fields) <= 1 and all(n["text"] == value and n["content-desc"] == m6.CODE
                                    for n in fields), "Editor, etichetă sau valoare incorectă.")
    visible = {}
    for label in PAGE:
        kind = m6.CONTROLS.get(label, "TextView")
        if not ui.find(nodes, kind, label):
            continue
        node = _access.labelled(nodes, kind, label)
        if label in ORDER:
            enabled = label != m6.CONFIRM or len(value) == 6
            require(node["enabled"] == str(enabled).lower()
                    and (not enabled or node["focusable"] == node["clickable"] == "true"),
                    f"Stare sau focus incorect — {label}")
            l, t, r, b = ui.bounds(node)
            if min(r - l, b - t) < minimum:
                if scrolls[0]["scrollable"] != "true":
                    raise RuntimeError(f"Țintă sub {minimum} px — {label} {ui.bounds(node)}")
                continue
        if roles.inside(node, rect):
            visible[label] = node
    bounds = list(map(ui.bounds, visible.values()))
    require(all(a[3] <= b[1] for a, b in zip(bounds, bounds[1:])), "Elemente M007 suprapuse sau inversate.")
    if complete:
        require(len(visible) == len(PAGE), "M007 incomplet — " + ", ".join(
            "instrucțiune" if label == PROMPT else label for label in PAGE if label not in visible))
    return scrolls[0], visible


def reference_frame():
    scroll, controls = m6.frame()
    require(m6.ALL <= controls.keys(), "M006 incomplet la 500×1055.")
    return scroll, controls


def focus(minimum=60, keyboard=False, initial=None):
    for step in range(16):
        scroll, controls = initial if step == 0 and initial is not None else m6.frame(minimum=minimum)
        if m6.CODE in controls:
            break
        require(scroll["scrollable"] == "true", "Editor M006 inaccesibil înainte de tastare.")
        roles.swipe(scroll, toward_top=m6.CONFIRM in controls or m6.RESEND in controls)
    else:
        raise RuntimeError("Editorul M006 nu este accesibil la 48 dp.")
    roles.click(controls[m6.CODE])
    full = ui.bounds(scroll)[3]
    if keyboard:
        ime.wait_for_ime(full)
    elif "mInputShown=true" in ime.shell("dumpsys", "input_method"):
        roles.key("BACK")
    _, controls = m6.frame(minimum=minimum)
    require(m6.CODE in controls and controls[m6.CODE]["focused"] == "true",
            "Editorul gol nu a primit focus.")
    m6.privacy.offline()
    return full


def layout(out):
    for name in ("compact", "tall", "landscape"):
        with profile(name):
            size = tuple(map(int, ui.PROFILES[name][0].split("x")))
            # Recrearea golește editorul. Tastăm numai după schimbarea profilului.
            focus(ui.MIN_PX)
            keys(*VALUE)
            seen, previous = set(), None
            for step in range(24):
                scroll, items = editing(minimum=ui.MIN_PX, complete=False)
                if not seen and m6.BACK not in items:
                    roles.swipe(scroll, toward_top=True)
                    continue
                geometry = {label: ui.bounds(node) for label, node in items.items()}
                if m6.BACK in items and m6.BACK not in seen:
                    print(f"{name} — Înapoi", geometry[m6.BACK], flush=True)
                end = m6.RESEND in items and (geometry == previous or scroll["scrollable"] != "true")
                if items.keys() - seen or end:
                    ui.capture(out / f"{name}-{'bottom' if end else step}.png", *size)
                seen.update(items)
                if end:
                    require(seen == set(PAGE), f"{name} — control, titlu sau instrucțiune tăiată.")
                    print(f"PASS {name} — cod complet, ținte ≥48 dp, final stabil", geometry[m6.RESEND], flush=True)
                    break
                previous = geometry
                roles.swipe(scroll)
            else:
                raise RuntimeError(f"{name} — final M007 inaccesibil.")
        restored = reference_frame()
    return restored


def actions(out, initial=None):
    initial = initial or reference_frame()
    original = initial[1][ADDRESS]["text"]
    focus(initial=initial)

    def check(value):
        _, items = editing(value)
        require(items[m6.CODE]["focused"] == "true", "Editorul a pierdut focusul.")

    for length, digit in enumerate(VALUE, 1):
        keys(digit)
        check(VALUE[:length])
    keys("7")
    check(VALUE)
    print("PASS M007 — confirmare activă numai la șase cifre, a șaptea ignorată.")
    ui.capture(out / "entered.png", 500, 1055)
    roles.key("HOME")
    require(b"mResumed=false" in roles.shell("dumpsys", "activity", roles.ENTRY), "Fundal neconfirmat.")
    ui.shell("am", "start", "-W", *roles.LAUNCH)
    m6.links.wait_window(False)
    check(VALUE)
    ui.capture(out / "resumed.png", 500, 1055)
    print("PASS M007 — revenire în același editor, valoare și focus păstrate.")
    keys("DPAD_LEFT", "DEL")
    check(VALUE[:4] + VALUE[-1])
    keys(VALUE[4])
    check(VALUE)
    ui.capture(out / "corrected.png", 500, 1055)
    keys("MOVE_END")
    for length in range(5, -1, -1):
        keys("DEL")
        if length:
            check(VALUE[:length])
    require(m6.reference()[ADDRESS]["text"] == original, "Instrucțiunea M006 nu a revenit după golire.")
    ui.capture(out / "cleared.png", 500, 1055)
    print("PASS M007 — corectare în interior, ștergere până la M006, plic și schimbare adresă restabilite.")
    return gboard(out, after_done=done(out))


def done(out):
    saved = _access.get("secure", ime.SETTING)
    try:
        _access.put("secure", ime.SETTING, "1")
        full = focus(keyboard=True)
        keys(*VALUE[:3])
        editing(VALUE[:3])
        for value, label, name in [
                (VALUE[:3], "Introdu toate cele 6 cifre.", "incomplete"),
                (VALUE, "Verifică internetul și încearcă din nou.", "offline")]:
            m6.privacy.offline()
            require("com.google.android.inputmethod.latin/" in ime.ime(True)
                    and 710 <= ime.ime_top() <= 740, "Geometria tastaturii numerice s-a schimbat.")
            ui.shell("input", "tap", "435", "985")
            sleep(.8)
            ime.ime(False)
            nodes = ui.snapshot()
            scroll, controls = editing(value, nodes=nodes)
            require(ui.find(nodes, "TextView", label), f"Lipsește mesajul — {label}")
            ui.capture(out / (name + ".png"), 500, 1055)
            if name == "incomplete":
                roles.click(controls[m6.CODE])
                ime.wait_for_ime(full)
                keys("MOVE_END", *VALUE[3:])
                nodes = ui.snapshot()
                editing(nodes=nodes)
                require(not ui.find(nodes, "TextView", label), "Mesajul nu s-a șters la corectare.")
        print("PASS M007 — Gata la 3 cifre, completare și Gata la 6 cifre fără rețea, reîncercare posibilă.")
        return scroll, controls
    finally:
        _access.put("secure", ime.SETTING, saved)


def gboard(out, *, after_done=None, initial=None):
    saved = _access.get("secure", ime.SETTING)
    try:
        _access.put("secure", ime.SETTING, "1")
        if after_done:
            # Gata offline a lăsat codul complet în M007. Revenim în același editor.
            ime.ime(False)
            scroll, items = after_done
            full = ui.bounds(scroll)[3]
            roles.click(items[m6.CODE])
            ime.wait_for_ime(full)
            keys("MOVE_END")
            for length in range(5, 0, -1):
                keys("DEL")
                scroll, items = editing(VALUE[:length])
                require(items[m6.CODE]["focused"] == "true" and ui.bounds(scroll)[3] == ime.ime_top()
                        and "com.google.android.inputmethod.latin/" in ime.ime(True),
                        "Focus sau Gboard pierdut în timpul ștergerii.")
            keys("DEL")
            # Plicul reapare și mută editorul în jos. Așteptăm două cadre stabile
            # fără tap sau derulare manuală care ar putea ascunde o regresie.
            previous = None
            for _ in range(5):
                scroll, items = m6.frame()
                field = items.get(m6.CODE)
                top = ime.ime_top()
                geometry = ui.bounds(scroll), field and ui.bounds(field), top
                if geometry == previous and field and geometry[0][3] == top and 0 < top < full - 60:
                    break
                previous = geometry
                sleep(.25)
            else:
                raise RuntimeError("Editorul gol M006 nu s-a stabilizat deasupra Gboard.")
            require(field["focused"] == "true" and ui.bounds(field)[3] <= top - 12
                    and {m6.MAIL, m6.TITLE, ADDRESS} <= items.keys()
                    and "com.google.android.inputmethod.latin/" in ime.ime(True),
                    "După ultima ștergere lipsesc focusul, spațiul IME sau conținutul M006.")
            ui.capture(out / "gboard-cleared.png", 500, 1055)
            print("PASS M007 → M006 — ștergere cu Gboard activ, editor gol și focalizat, "
                  f"spațiu deasupra tastaturii {top - ui.bounds(field)[3]} px.")
        else:
            full = focus(keyboard=True, initial=initial)
        keys(*VALUE)
        scroll, items = editing()
        state = ime.ime(True)
        top = ime.ime_top()
        require(items[m6.CODE]["focused"] == "true" and ui.bounds(scroll)[3] == top < full - 60
                and ui.bounds(items[m6.CONFIRM])[3] <= top - 12, "Gboard acoperă M007 sau focusul s-a pierdut.")
        number = r"(0x[\da-fA-F]+|\d+)"

        def editor(block):
            kind = re.match(number, block)
            options = re.search(r"\bimeOptions=" + number, block)
            field = re.search(r"\bfieldId=" + number, block)
            return (kind and options and field and f"packageName={ui.PKG}" in block
                    and int(kind[1], 0) & 15 == 2 and int(options[1], 0) & 255 == 6
                    and int(field[1], 0) == 106)

        require(_access.get("secure", "default_input_method").startswith("com.google.android.inputmethod.latin/")
                and "com.google.android.inputmethod.latin/" in state
                and any(editor(b) for b in state.split("inputType=")[1:]), "Gboard numeric sau editor 106 incorect.")
        ui.capture(out / ("gboard-retyped.png" if after_done else "gboard.png"), 500, 1055)
        roles.key("BACK")
        ime.ime(False)
        scroll, items = editing()
        require(items[m6.CODE]["focused"] == "true" and ui.bounds(scroll)[3] == full,
                "Primul Înapoi nu a păstrat focusul sau nu a restabilit înălțimea M007.")
        print("PASS M007 — primul Înapoi închide Gboard, păstrează codul complet și focusul.")
        if after_done:
            # Traseul TalkBack pornește din M007. Numai actions iese din dialog.
            roles.key("BACK")
            nodes = ui.snapshot()
            email = ui.find(nodes, "EditText", "Email")
            resume = ui.find(nodes, "Button", roles.local.REOPEN)
            require(email and email["text"] == ADDRESS and resume and resume["enabled"] == "true"
                    and not ui.find(nodes, "EditText", m6.CODE) and not ui.find(nodes, "TextView", m6.TITLE),
                    "Al doilea Înapoi nu a revenit la M003 cu adresa păstrată.")
            print("PASS M007 → M003 — al doilea Înapoi închide dialogul și permite reluarea.")
            return resume
        return items
    finally:
        _access.put("secure", ime.SETTING, saved)
        require(_access.get("secure", ime.SETTING) == saved, "Setarea IME nu a fost restaurată.")


def accessibility(out, initial=None):
    from PIL import Image

    items = gboard(out, initial=initial)
    targets = {label: ui.bounds(items[label]) for label in ORDER}
    # UI Automator suspendă cititorul. În Dialog verificăm inelul real pe ambele laturi.
    with talkback() as reader:
        seen = []
        for step in range(1, 10):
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
            require(len(active) == 1, "Focus TalkBack absent sau ambiguu.")
            if seen:
                require(active[0] == ORDER[(ORDER.index(seen[-1]) + 1) % len(ORDER)],
                        f"Ordine Tab incorectă după {seen[-1]}.")
            seen.extend(active)
            print(f"TalkBack {step} — {seen[-1]}", flush=True)
            if len(seen) == len(ORDER):
                break
        require(set(seen) == set(ORDER), "Traseu Tab incomplet.")
    editing()


def combined(out):
    restored = layout(out)
    m6.privacy.offline()
    resume = actions(out, restored)
    # Dublul Back a fost verificat în actions. Redeschidem doar dialogul existent.
    m6.privacy.offline()
    ime.ime(False)
    roles.click(resume)
    accessibility(out, reference_frame())
    print("PASS M007 — layout, actions și accessibility în aceeași sesiune.", flush=True)


def main():
    checks = {"layout": layout, "accessibility": accessibility, "actions": actions, "all": combined}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", choices=checks, default="layout")
    args = parser.parse_args()
    m6.privacy.preflight()
    m6.links.offline()
    require(ui.display() == ("500x1055", "200", "1.0", "no", False) and not _access.bound(),
            "Este necesar profilul inițial M003 fără TalkBack.")
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        open_page()
        initial = reference_frame()
        if args.check in ("actions", "accessibility"):
            checks[args.check](args.output, initial)
        else:
            checks[args.check](args.output)
        m6.privacy.offline()
    finally:
        roles.shell("am", "force-stop", ui.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, m6.privacy.Failure) as error:
        sys.exit(f"FAIL M007 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M007 — test întrerupt sau infrastructură indisponibilă.")
