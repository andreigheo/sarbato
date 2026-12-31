#!/usr/bin/env python3
"""M004 offline, după pregătirea AVD-ului din android-registration.sh."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import signal
import sys
from time import sleep

from android_profiles import _layout as ui, profile, talkback

spec = spec_from_file_location("local", Path(__file__).with_name("android-local.py"))
local = module_from_spec(spec)
spec.loader.exec_module(local)
shell, require = local.shell, ui.require
ROLES = ("Organizez un eveniment", "Ofer servicii", "Intru într-o echipă")
FIELDS = {"Prenume": "Ana", "Nume": "Dumitrescu", "Email": "", "Parolă": "", "Confirmă parola": ""}
TITLE = "Cum folosești Sarbato?"
NOTE = "Poți avea mai multe roluri."
ENTRY = local.PKG + "/ro.sarbato.mobile.EntryActivity"
LAUNCH = ("-f", "0x10200000", "-a", "android.intent.action.MAIN",
          "-c", "android.intent.category.LAUNCHER", "-n", local.PKG + "/ro.sarbato.mobile.LaunchActivity")


def click(node, value=None):
    require(node and node["clickable"] == "true", "Control inaccesibil.")
    x, y, r, b = ui.bounds(node)
    point = ((x + r) // 2, (y + b) // 2)
    if value is None:
        local.tap(*point)
        sleep(.6)
    else:
        local.type_at(*point, value)


def key(name):
    shell("input", "keyevent", "KEYCODE_" + name)
    sleep(.7)


def diagnostic(nodes, path):
    fields = [n for n in nodes if n["class"] == "android.widget.EditText"]
    scroll = ui.find(nodes, "ScrollView")
    consent = ui.find(nodes, "CheckBox")
    role = next((i for i, label in enumerate(ROLES) if ui.find(nodes, "Button", label)), None)
    states = {}
    for label, expected in FIELDS.items():
        field = ui.find(nodes, "EditText", label)
        states[label] = ("absent" if not field else "ok" if field["text"] == expected
                         else "gol" if not field["text"] else "neașteptat")
    print(f"{path.stem} — câmpuri={len(fields)}/5 {states}, rol={role}, "
          f"acord={consent and consent['checked']}, formular={scroll and ui.bounds(scroll)}, "
          f"dialog={bool(ui.find(nodes, 'RadioButton'))}, "
          f"IME={b'mInputShown=true' in shell('dumpsys', 'input_method')}", flush=True)
    # Păstrăm dovada și când lipsesc valori, fără a expune date neașteptate.
    require(all(not n["text"] or (n["content-desc"] in ("Prenume", "Nume")
                and n["text"] in ("Ana", "Dumitrescu")) for n in fields),
            "Captură refuzată — conținut nesintetic.")
    ui.capture(path, 500, 1055)


def registration(index, path=None):
    nodes = ui.snapshot()
    if path:
        diagnostic(nodes, path)
    fields = [n["text"] for n in nodes if n["class"] == "android.widget.EditText"]
    require(fields == list(FIELDS.values()), "Date M003 incorecte.")
    consent = ui.find(nodes, "CheckBox")
    require(consent and consent["checked"] == "false", "Acord lipsă sau bifat în M003.")
    require(ui.find(nodes, "Button", ROLES[index]) and not ui.find(nodes, "RadioButton"),
            f"M003 nu afișează rolul — {ROLES[index]}")
    return nodes


def start():
    require(b"Status: ok" in shell("am", "start", "-S", "-W", *LAUNCH), "Lansare eșuată.")
    sleep(2)
    local.expect("Creează un cont", True)
    sleep(.7)
    for label, value in (("Prenume", "Ana"), ("Nume", "Dumitrescu")):
        click(ui.find(ui.snapshot(), "EditText", label), value)
    registration(0)


def dialog(index):
    nodes = ui.snapshot()
    require(all(ui.find(nodes, "TextView", text) for text in (TITLE, NOTE)),
            "Lipsește titlul sau nota M004.")
    rows = [n for n in nodes if n["class"] == "android.widget.RadioButton"]
    require(tuple(n["text"] for n in rows) == ROLES, "Etichete sau ordine M004 incorecte.")
    for i, row in enumerate(rows):
        require(all(row[k] == "true" for k in ("checkable", "focusable", "clickable"))
                and row["checked"] == str(i == index).lower(), f"Stare incorectă — {ROLES[i]}")
    require(not ui.find(nodes, "EditText"), "Formular accesibil în spatele dialogului.")
    return rows


def open_roles(index):
    click(ui.find(registration(index), "Button", ROLES[index]))
    return dialog(index)


def instance():
    dump = shell("dumpsys", "activity", ENTRY)
    token = re.search(rb"Local Activity ([0-9a-fA-F]+) State:", dump)
    require(token and b"mResumed=true" in dump, "EntryActivity nu este activă.")
    return token[1]


def ime_geometry(nodes, phase):
    scroll = ui.find(nodes, "ScrollView")
    role = ui.find(nodes, "Button", ROLES[2])
    frame = re.search(rb"type=ime frame=\[0,(\d+)\]\[500,1055\].*?visible=true",
                      shell("dumpsys", "window"))
    top = int(frame[1]) if frame else 0
    require(scroll, "Lipsește formularul M003.")
    geometry = ui.bounds(scroll), role and ui.bounds(role), top
    print(f"IME {phase} — formular, rol, y tastatură {geometry}", flush=True)
    return geometry


def open_from_ime(nodes, out):
    full = ime_geometry(nodes, "înainte")[0][3]
    click(ui.find(nodes, "EditText", "Prenume"))
    previous = None
    samples = 0
    for _ in range(25):
        sleep(.4)
        if b"mInputShown=true" not in shell("dumpsys", "input_method"):
            previous = None
            continue
        nodes = ui.snapshot()
        samples += 1
        geometry = ime_geometry(nodes, "după")
        rect, role, top = geometry
        if (geometry == previous and role and rect[3] == top and 0 < top < full - 60
                and rect[1] <= role[1] < role[3] <= top and role[3] - role[1] >= 60):
            diagnostic(nodes, out / "ime-open.png")
            click(ui.find(nodes, "Button", ROLES[2]))
            return
        previous = geometry
        if samples >= 6:
            break
    diagnostic(ui.snapshot(), out / "ime-failed.png")
    raise RuntimeError("IME și formularul redus nu s-au stabilizat cu selectorul vizibil.")


def form(out):
    start()
    rows = open_roles(0)
    ui.capture(out / "android.png", 500, 1055)
    for row in rows:
        print(row["text"], ui.bounds(row), "checked=" + row["checked"], flush=True)
    click(rows[1])
    open_roles(1)
    key("BACK")
    open_roles(1)
    local.tap(250, 130)  # Fundalul estompat, deasupra panoului.
    sleep(.6)
    open_roles(1)
    shell("input", "swipe", "250", "550", "250", "800", "410")
    sleep(.6)
    open_roles(1)
    print("PASS M004 — anulare prin tragerea mânerului", flush=True)
    key("HOME")
    require(b"mResumed=false" in shell("dumpsys", "activity", ENTRY), "Aplicația nu a trecut în fundal.")
    shell("am", "start", "-W", *LAUNCH)
    sleep(.7)
    dialog(1)
    before = instance()
    try:
        shell("cmd", "uimode", "night", "yes")
        sleep(1)
        require(instance() != before, "EntryActivity nu s-a recreat.")
        dialog(1)
        ui.capture(out / "restored.png", 500, 1055)
    finally:
        shell("cmd", "uimode", "night", "no")
        sleep(1)
    click(dialog(1)[2])
    nodes = registration(2)
    print("PASS M004 — selecție, Înapoi, anulare, fundal și recreare", flush=True)

    setting = ("secure", "show_ime_with_hard_keyboard")
    try:
        shell("settings", "put", *setting, "1")
        open_from_ime(nodes, out)
        rows = dialog(2)
        require(b"mInputShown=false" in shell("dumpsys", "input_method"), "IME peste M004.")
        print("După deschidere M004 — IME închis, roluri", [ui.bounds(n) for n in rows], flush=True)
        ui.capture(out / "from-ime.png", 500, 1055)
        click(rows[0])
        registration(0)
    finally:
        shell("settings", "put", *setting, "0")
    print("PASS M004 — intrare cu IME activ și revenire la organizator", flush=True)


def swipe(scroll, toward_top=False):
    require(scroll and scroll["scrollable"] == "true", "Conținut inaccesibil și nederulabil.")
    left, top, right, bottom = ui.bounds(scroll)
    margin = (bottom - top) // 3
    start_y, end_y = bottom - margin, top + margin
    if toward_top:
        start_y, end_y = end_y, start_y
    x = str((left + right) // 2)
    shell("input", "swipe", x, str(start_y), x, str(end_y), "650")
    sleep(.6)


def inside(node, rect):
    if not node:
        return False
    x, y, r, b = ui.bounds(node)
    return rect[0] <= x < r <= rect[2] and rect[1] < y < b < rect[3]


def selector(index):
    # În orizontal la 200%, butonul poate începe sub titlu sau deasupra
    # zonei vizibile dacă Android a restaurat derularea la câmpul activ.
    for _ in range(8):
        nodes = ui.snapshot()
        scroll = ui.find(nodes, "ScrollView")
        require(scroll and not ui.find(nodes, "RadioButton"), "M003 nu este în prim-plan.")
        rect = ui.bounds(scroll)
        button = ui.find(nodes, "Button", ROLES[index])
        if inside(button, rect) and ui.reachable(button, rect):
            return button, rect
        above = (ui.bounds(button)[1] <= rect[1] if button else
                 not ui.find(nodes, "TextView", "Creează un cont"))
        swipe(scroll, toward_top=above)
    raise RuntimeError(f"Selectorul M003 nu este accesibil — {ROLES[index]}")


def layout_case(out, name):
    start()
    with profile(name.split("-")[0]) as layout:
        if name == "tall-large":
            size, dpi, _, night, cutout = layout.PROFILES["tall"]
            layout.configure((size, dpi, "1.5", night, cutout))
        w, h = map(int, layout.display()[0].split("x"))
        button, safe = selector(0)
        click(button)
        reached = set()
        for step in range(12):
            nodes = layout.snapshot()
            scroll = layout.find(nodes, "ScrollView")
            require(scroll, "Lipsește zona derulabilă M004.")
            # Dialogul se extinde sub bara de gesturi. Folosim limita sigură din M003.
            l, t, r, b = layout.bounds(scroll)
            rect = max(l, safe[0]), max(t, safe[1]), min(r, safe[2]), min(b, safe[3])
            rows = [layout.find(nodes, "RadioButton", label) for label in ROLES]
            note = layout.find(nodes, "TextView", NOTE)
            layout.capture(out / f"{name}-{step:02d}.png", w, h)
            visible = {i for i, row in enumerate(rows) if inside(row, rect) and layout.reachable(row, rect)}
            for i in sorted(visible - reached):
                require(rows[i]["checked"] == str(i == 0).lower(), "Selecție inițială greșită.")
                print(name, ROLES[i], layout.bounds(rows[i]), flush=True)
            reached.update(visible)
            if len(reached) == 3 and 2 in visible and inside(note, rect):
                require(layout.bounds(rows[-1])[3] <= layout.bounds(note)[1], "Nota suprapune ultimul rol.")
                print(name, NOTE, layout.bounds(note), "zonă vizibilă", rect, flush=True)
                click(rows[-1])
                break
            swipe(scroll)
        else:
            raise RuntimeError(f"{name} — derulare incompletă, țintă sub 48 dp sau notă tăiată.")
        selector(2)
    registration(2, out / f"{name}-return.png")
    print(f"PASS {name} — trei ținte ≥48 dp, notă vizibilă și ultimul rol selectat", flush=True)


def layouts(out, check):
    original = ui.display()
    failed = []
    for name in ("compact", "tall", "tall-large", "landscape"):
        if check not in ("layout", name.split("-")[0]):
            continue
        try:
            layout_case(out, name)
        except RuntimeError as error:
            print(f"FAIL {name} — {error}", file=sys.stderr, flush=True)
            require(ui.display() == original, "Profilul inițial nu a fost restaurat.")
            path = out / f"{name}-return.png"
            if not path.exists():
                try:
                    diagnostic(ui.snapshot(), path)
                except RuntimeError as detail:
                    print(f"Diagnostic {name} — {detail}", file=sys.stderr, flush=True)
            failed.append(name)
    require(not failed, "Profiluri eșuate — " + ", ".join(failed))


def accessibility(out):
    from PIL import Image

    start()
    targets = [ui.bounds(row) for row in open_roles(0)]
    with talkback() as reader:
        # UI Automator suspendă TalkBack. Verificăm inelul verde din PNG pe
        # ambele laturi ale fiecărei opțiuni, inclusiv în fereastra Dialog.
        expected = 0
        for step in range(7):
            if step:
                reader.tab()
            path = out / f"tab-{step:02d}.png"
            ui.capture(path, 500, 1055)
            with Image.open(path) as image:
                def green(x, y):
                    r, g, b = image.getpixel((x, y))[:3]
                    return g > max(r, b) + 45

                active = [i for i, (l, t, r, b) in enumerate(targets)
                          if all(any(green(x + d, (t + b) // 2) for d in range(5))
                                 for x in (l, r - 5))]
            if not step or (not active and not expected):
                continue
            require(active == [expected], f"Focus Tab incorect — {ROLES[expected]}")
            print(f"PASS Tab {step} — {ROLES[expected]}", flush=True)
            expected += 1
            if expected == len(ROLES):
                break
        require(expected == 3, "Ordine Tab incompletă.")
        key("BACK")
        reader.check()
        ui.capture(out / "back.png", 500, 1055)
    registration(0)
    print("PASS TalkBack — Înapoi păstrează rolul", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    checks = {"form": form, "accessibility": accessibility}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", choices=(*checks, "layout", "compact", "tall", "landscape"), default="form")
    args = parser.parse_args()
    try:
        require(local.adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"]
                and b"tcp:4000" not in local.adb("reverse", "--list").split(), "AVD sau API neizolat.")
        apk = re.search(rb"^package:(/data/app/[\w./=+~-]+/base\.apk)$", shell("pm", "path", local.PKG), re.M)
        require(apk, "Lipsește localQa.")
        print("M004", args.check, "SHA-256", shell("sha256sum", apk[1].decode())[:64].decode(), flush=True)
        require(ui.display()[:4] == ("500x1055", "200", "1.0", "no")
                and shell("settings", "get", "secure", "show_ime_with_hard_keyboard").strip() == b"0",
                "Este necesar profilul inițial din android-registration.sh.")
        args.output.mkdir(parents=True, exist_ok=True)
        if args.check in checks:
            checks[args.check](args.output)
        else:
            layouts(args.output, args.check)
    except (RuntimeError, OSError, KeyboardInterrupt) as error:
        sys.exit(f"FAIL — {error or 'test întrerupt'}")
