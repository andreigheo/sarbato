#!/usr/bin/env python3
"""M005 pe localQa instalat. Doar capturi mascate, fără trimitere."""
import argparse
from contextlib import contextmanager, nullcontext, redirect_stdout
from pathlib import Path
import secrets
import signal
import string
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui, _load, profile, talkback

roles, form = _load("roles"), _load("errors")
local, ime, require = roles.local, form.ui, ui.require
RULES = {"8 caractere": "îndeplinită", "Litere mici și mari": "îndeplinită", "O cifră": "lipsește"}
MASKS = {glyph * 10 for glyph in "•●*"}
IDENTITY = {**roles.FIELDS, form.EMAIL: "ana@example.com"}


@contextmanager
def setting(namespace, key, value):
    original = _access.get(namespace, key)
    try:
        _access.put(namespace, key, value)
        require(_access.get(namespace, key) == value, f"Setare neaplicată — {key}")
        yield
    finally:
        _access.put(namespace, key, original)
        require(_access.get(namespace, key) == original, f"Setare nerestaurată — {key}")


def viewport(nodes):
    scroll = ui.find(nodes, "ScrollView")
    require(scroll, "Formular M003 absent.")
    return ui.bounds(scroll)


def target(nodes, node, rect):
    return roles.inside(node, rect) and node["enabled"] == "true" and (
        ime.reachable(nodes, node) if rect[2] == 500 else ui.reachable(node, rect))


def enter_password():
    for _ in range(14):
        nodes = ui.snapshot()
        rect = viewport(nodes)
        field = ui.find(nodes, "EditText", form.PASSWORD)
        if target(nodes, field, rect):
            break
        above = (ui.bounds(field)[1] <= rect[1] if field else
                 ui.find(nodes, "EditText", form.CONFIRM) or ui.find(nodes, "CheckBox"))
        roles.swipe(ui.find(nodes, "ScrollView"), toward_top=bool(above))
    else:
        raise RuntimeError("Câmpul Parolă nu este accesibil la 48 dp.")
    roles.click(field)
    nodes = form.without_keyboard()
    field = _access.labelled(nodes, "EditText", form.PASSWORD)
    require(target(nodes, field, viewport(nodes)) and not field["text"]
            and field["password"] == field["focused"] == "true", "Editor protejat fără focus.")
    # android-local transmite valoarea pe stdin. Nu activăm niciodată afișarea.
    roles.click(field, secrets.choice(string.ascii_uppercase) +
                "".join(secrets.choice(string.ascii_lowercase) for _ in range(9)))
    sleep(2)
    ime.ime(False)
    return inspect(focused=True)


def inspect(focused=False):
    nodes = ui.snapshot()  # Include și butonul dezactivat.
    rect = viewport(nodes)
    for node in nodes:
        if node["class"] == "android.widget.EditText":
            label = node["content-desc"]
            safe = (node["password"] == "true" and node["text"] in MASKS
                    if label == form.PASSWORD else node["text"] == IDENTITY.get(label))
            require(safe, "Mască, lungime sau conținut incorect. Captură refuzată.")
    if focused:
        field = _access.labelled(nodes, "EditText", form.PASSWORD)
        eye = _access.labelled(nodes, "ImageButton", "Arată parola")
        require(field["focused"] == "true" and target(nodes, field, rect)
                and target(nodes, eye, rect), "Focus sau vizibilitate incorectă la Parolă.")
    consent = ui.find(nodes, "CheckBox")
    require(not consent or consent["checked"] == "false", "Acord bifat.")
    submit = ui.find(nodes, "Button", ui.SUBMIT)
    require(not submit or submit["enabled"] == "false", "Creează contul este activ.")
    visible = set()
    for label, status in RULES.items():
        if ui.find(nodes, "TextView", label):
            rule = _access.labelled(nodes, "TextView", label)
            require(rule["text"] == label and rule["content-desc"] == f"{label}, {status}",
                    f"Text sau descriere incorectă — {label}")
            if roles.inside(rule, rect):
                visible.add(label)
    return nodes, visible


def layout(out, name, nodes, visible):
    size = tuple(map(int, ui.display()[0].split("x")))
    seen = set()
    for step in range(20):
        rect = viewport(nodes)
        submit = ui.find(nodes, "Button", ui.SUBMIT)
        login = ui.find(nodes, "Button", ui.LOGIN)
        end = target(nodes, login, rect) and roles.inside(submit, rect)
        if not step or visible - seen or end:
            ui.capture(out / f"{name}-{step:02d}.png", *size)
        seen.update(visible)
        if end:
            require(seen == RULES.keys(), "Reguli lipsă sau tăiate.")
            require(ui.bounds(submit)[3] <= ui.bounds(login)[1], "Butoane suprapuse.")
            return
        roles.swipe(ui.find(nodes, "ScrollView"))
        nodes, visible = inspect()
    raise RuntimeError("Final inaccesibil — Creează contul și Conectează-te.")


def check_gboard(full):
    ime.wait_for_ime(full)
    state = ime.ime(True)
    ime.check_action(form.PASSWORD, state)
    top = ime.ime_top()
    require("com.google.android.inputmethod.latin/" in state and 0 < top < full - ime.TARGET,
            "Gboard nu este activ pe Parolă.")
    return top


def accessibility(out, nodes, visible):
    from PIL import Image

    local.shell("input", "swipe", "18", "270", "18", "700", "450")
    sleep(.6)
    nodes, visible = inspect(focused=True)
    ui.capture(out / "before-ime.png", 500, 1055)
    local.shell("input", "keyevent", "KEYCODE_HOME")
    sleep(.8)
    require(b"mResumed=false" in local.shell("dumpsys", "activity", roles.ENTRY),
            "Formularul nu a trecut în fundal.")
    require(b"Status: ok" in local.shell("am", "start", "-W", *roles.LAUNCH),
            "Revenirea din fundal a eșuat.")
    sleep(.6)
    nodes, visible = inspect(focused=True)
    ui.capture(out / "resume.png", 500, 1055)
    require(visible == RULES.keys() and ui.find(nodes, "Button", ui.SUBMIT),
            "Reguli sau buton absente la 500×1055.")
    _access.labelled(nodes, "TextView", form.PASSWORD)
    full = ime.bottom(nodes)
    gboard = "com.google.android.inputmethod.latin/"
    require(_access.get("secure", "default_input_method").startswith(gboard), "Gboard nu este implicit.")
    with setting("secure", ime.SETTING, "1"):
        roles.click(ui.find(nodes, "EditText", form.PASSWORD))
        keyboard_top = check_gboard(full)
        nodes, visible = inspect(focused=True)
        require(ime.bottom(nodes) == keyboard_top == ime.ime_top() and visible == RULES.keys(),
                "Formular nealiniat la Gboard sau reguli acoperite.")
        ui.capture(out / "gboard.png", 500, 1055)

        # Trecerea Email → Parolă nu introduce text. În timpul TalkBack,
        # UI Automator ar suspenda serviciul, deci verificăm focusul nativ și inelul.
        left, top, right, bottom = ui.bounds(ui.find(nodes, "EditText", form.PASSWORD))
        email = _access.labelled(nodes, "EditText", form.EMAIL)
        require(target(nodes, email, viewport(nodes)), "Email inaccesibil deasupra Gboard.")
        roles.click(email)
        with talkback() as reader:
            def focus():
                return _access.keyboard_focus(reader.shell("dumpsys", "activity", roles.ENTRY))

            require(focus() == _access.ORDER.index(("EditText", form.EMAIL)), "Focus inițial diferit de Email.")
            reader.tab()
            check_gboard(full)
            require(focus() == _access.ORDER.index(("EditText", form.PASSWORD)), "Tab nu a ajuns la Parolă.")
            path = out / "talkback.png"
            ui.capture(path, 500, 1055)
            reader.check()
            with Image.open(path) as image:
                def green(x):
                    r, g, b = image.getpixel((x, (top + bottom) // 2))[:3]
                    return g > max(r, b) + 45

                require(all(any(green(x + d) for d in range(5)) for x in (left, right - 5)),
                        "Inelul TalkBack nu încadrează Parolă.")
    inspect(focused=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", choices=("layout", "accessibility"), default="layout")
    args = parser.parse_args()
    form.preflight()
    require(ui.display() == ("500x1055", "200", "1.0", "no", False) and not _access.bound(),
            "Este necesar profilul inițial fără TalkBack din android-registration.sh.")
    args.output.mkdir(parents=True, exist_ok=True)
    names = ("reference", "compact", "tall", "landscape") if args.check == "layout" else ("accessibility",)
    with setting("system", "show_password", "0"):
        for name in names:
            try:
                roles.start()
                roles.click(ui.find(ui.snapshot(), "EditText", form.EMAIL), IDENTITY[form.EMAIL])
                # Recrearea schimbă configurația și golește parolele.
                with profile(name) if name in ui.PROFILES else nullcontext():
                    nodes, visible = enter_password()
                    if name == "accessibility":
                        accessibility(args.output, nodes, visible)
                    else:
                        layout(args.output, name, nodes, visible)
            except RuntimeError as error:
                raise RuntimeError(f"{name} — {error}") from None
            finally:
                local.shell("am", "force-stop", local.PKG)
            print(f"PASS M005 — {name}, parolă mascată, trei reguli, buton inactiv, profil restaurat",
                  file=sys.stderr, flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        with redirect_stdout(None):
            main()
    except RuntimeError as error:
        sys.exit(f"FAIL M005 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M005 — test întrerupt sau infrastructură indisponibilă.")
