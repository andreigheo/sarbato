#!/usr/bin/env python3
"""M036 localQa — adresă incompletă și parole diferite, numai validare locală."""
import argparse
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
import re
import secrets
import signal
import sys
from time import sleep
from xml.etree import ElementTree

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui, _load, profile, talkback

form, roles, privacy = map(_load, ("errors", "roles", "privacy"))
ime, require = form.ui, ui.require
FIRST, LAST, EMAIL, PASSWORD, CONFIRM = ime.FIELDS
IDENTITY = {FIRST: "Ana", LAST: "Dumitrescu", EMAIL: "ana@"}
MASKS = {glyph * 11 for glyph in "•●*"}
OLD = "Introdu o adresă de email validă."
ADDRESS_ERROR = "Introdu o adresă completă."
MISMATCH = "Parolele nu coincid."
TITLE, ROLE = "Creează un cont", "Organizez un eveniment"
EYE, OTHER = "Arată parola", "Arată confirmarea parolei"
RULES = {"8 caractere", "Litere mici și mari", "O cifră"}
HINT = "Minimum 8 caractere, o literă mică, o majusculă și o cifră."
COMMON = {"", TITLE, ROLE, *ime.FIELDS, ui.CONSENT, ui.CONSENT + ".", ui.SUBMIT}
BEFORE = {OLD, HINT, *RULES, "Ai cont?", ui.LOGIN}
BASE = ("500x1055", "200", "1.0", "no", False)
ORDER = tuple(label for _, label in _access.ORDER if label not in (OTHER, ui.SUBMIT, ui.LOGIN))
ERRORS = {EMAIL: ADDRESS_ERROR, CONFIRM: MISMATCH}
EXPECTED = {*ORDER, TITLE, ADDRESS_ERROR, MISMATCH, ui.SUBMIT}
GBOARD = "com.google.android.inputmethod.latin/"


@contextmanager
def setting(namespace, key, value):
    saved = _access.get(namespace, key)
    try:
        _access.put(namespace, key, value)
        require(_access.get(namespace, key) == value, f"Setare neaplicată — {key}")
        yield
    finally:
        _access.put(namespace, key, saved)
        require(_access.get(namespace, key) == saved, f"Setare nerestaurată — {key}")


def safe(nodes, *, invalid=False, full=True):
    allowed = COMMON | ({ADDRESS_ERROR, MISMATCH, "!"} if invalid else BEFORE)
    fields = {}
    for node in nodes:
        if node["class"] != "android.widget.EditText":
            require(node["text"].strip() in allowed, "Text neașteptat. Captură refuzată.")
            continue
        label = node["content-desc"]
        require(label in ime.FIELDS and label not in fields, "Editor necunoscut sau duplicat.")
        if label in IDENTITY:
            require(node["text"] == IDENTITY[label] and node["password"] == "false",
                    "Identitate sintetică incorectă.")
        else:
            require(node["password"] == "true" and node["text"] in MASKS,
                    "Parolă nemascată sau lungime incorectă. Captură refuzată.")
        fields[label] = node
    require(not full or len(fields) == 5, "Lipsesc câmpuri M036.")
    consent = ui.find(nodes, "CheckBox")
    require((not full and not consent) or (consent and consent["checked"] == "true"),
            "Acordul nu este activ.")
    return fields


def prepare():
    nodes = form.open_form()
    for label, value in IDENTITY.items():
        form.enter(nodes, label, value)
    # Confirmarea se completează înainte ca regulile M005 să deplaseze câmpul.
    form.enter(nodes, CONFIRM, "Qa7" + secrets.token_hex(4))
    form.enter(nodes, PASSWORD, "Rb8" + secrets.token_hex(4))
    sleep(1.7)
    nodes = form.without_keyboard()
    form.check_form(nodes)
    roles.click(ui.find(nodes, "CheckBox"))
    nodes = ui.snapshot()
    fields = safe(nodes)
    require(fields[EMAIL]["focused"] != "true", "Email avea deja focus înainte de validare.")
    privacy.offline()
    ime.ime(False)
    require(ui.find(nodes, "Button", ui.SUBMIT)["enabled"] == "true", "CTA inițial dezactivat.")
    ime.tap(nodes, "Button", ui.SUBMIT)
    sleep(.6)


def baseline(out):
    # Popup-ul Android EditText.error este o fereastră separată.
    for _ in range(3):
        data = ime.adb("exec-out", "uiautomator dump --windows /dev/stdout | cat")
        xml = re.search(rb"<displays\b.*?</displays>", data, re.S)
        if xml:
            nodes = [n.attrib for n in ElementTree.fromstring(xml[0]).iter("node")
                     if n.get("package") == ui.PKG]
            message = ui.find(nodes, "TextView", OLD)
            if message and ui.find(nodes, "EditText", EMAIL):
                fields = safe(nodes)
                l, t, r, b = ui.bounds(message)
                require(fields[EMAIL]["focused"] == "true" and 0 <= l < r <= 500 and 0 <= t < b <= 1055,
                        "Popup sau focus Email incorect.")
                ime.ime(False)
                ui.capture(out / "android.png", 500, 1055)
                print("PASS M036 baseline — popup Email, acord activ, două parole mascate.", flush=True)
                return
        sleep(.3)
    raise RuntimeError("Popup-ul Email inițial nu a fost găsit.")


def inspect(*, full=False, focus=None):
    nodes = ui.snapshot()  # Inclusiv CTA dezactivat.
    fields = safe(nodes, invalid=True, full=full)
    scroll = ui.find(nodes, "ScrollView")
    require(scroll, "Formular M036 absent.")
    rect = ui.bounds(scroll)
    minimum = 60 if rect[2] - rect[0] == 500 else 96
    items = dict(fields)
    for node in nodes:
        kind = node["class"].split(".")[-1]
        text = node["text"].strip()
        if kind in ("ImageButton", "CheckBox"):
            key = node["content-desc"]
            require(key in ("Înapoi", EYE, ui.CONSENT), "Ochiul confirmării sau control neașteptat.")
        elif kind == "Button":
            key = text
            require(key in (ROLE, ui.SUBMIT), "Buton secundar neașteptat.")
        elif kind == "TextView" and text in (TITLE, ADDRESS_ERROR, MISMATCH, ui.CONSENT + "."):
            key = text
        else:
            continue
        require(key not in items, "Etichetă M036 duplicată.")
        items[key] = node
    visible = {}
    for key, node in items.items():
        if key == ui.SUBMIT:
            require(node["enabled"] == "false", "CTA activ după validare.")
        if key in ORDER:
            require(node["enabled"] == node["focusable"] == "true"
                    and (key == ui.CONSENT + "." or node["clickable"] == "true"),
                    f"Control inaccesibil — {key}")
        if not roles.inside(node, rect):
            continue
        l, t, r, b = ui.bounds(node)
        if (key in ORDER and key != ui.CONSENT + ".") or key == ui.SUBMIT:
            require(min(r-l, b-t) >= minimum, f"Țintă sub 48 dp — {key} {node['bounds']}")
        visible[key] = node
    for label, message in ERRORS.items():
        if label in visible and message in visible:
            require(ui.bounds(visible[label])[3] <= ui.bounds(visible[message])[1],
                    f"Mesaj suprapus peste {label}.")
    if focus:
        require(focus in visible and visible[focus]["focused"] == "true",
                f"Focus absent sau câmp acoperit — {focus}")
    if full:
        missing = EXPECTED - visible.keys()
        require(not missing, "M036 incomplet — " + ", ".join(sorted(missing)))
    return scroll, visible


def warning(image, node):
    # Căutăm cercul și cele două segmente centrale ale lui !, fără a număra conturul câmpului.
    l, t, r, b = ui.bounds(node)
    pixels = image.load()
    def red(x, y):
        cr, cg, cb = pixels[x, y][:3]
        return cr > max(cg, cb) + 60

    for x in range(r - 47, r - 14):
        runs = []
        for y in range(t + 8, b - 8):
            if red(x, y):
                if not runs or runs[-1][1] < y - 1:
                    runs.append([y, y])
                else:
                    runs[-1][1] = y
        if len(runs) != 4:
            continue
        # FormIssue centers an 18 px glyph within a 30 px box at 200 dpi.
        # Check both sides of the ring and distinguish the stem from the dot.
        diameter = runs[3][1] - runs[0][0] + 1
        mid = (runs[0][0] + runs[3][1]) // 2
        stem = runs[1][1] - runs[1][0] + 1
        dot = runs[2][1] - runs[2][0] + 1
        if (17 <= diameter <= 30 and abs(x - (r - 31)) <= 2 and
                abs(mid - (t + b) // 2) <= 3 and stem >= 6 and 1 <= dot < stem and
                all(any(red(x + side * dx, mid) for dx in range(diameter // 2 - 2, diameter // 2 + 2))
                    for side in (-1, 1))):
            return True
    return False


def reference(out):
    from PIL import Image
    ime.ime(False)
    scroll, items = inspect(full=True, focus=EMAIL)
    path = out / "android.png"
    ui.capture(path, 500, 1055)
    with Image.open(path) as image:
        for label in ERRORS:
            require(warning(image, items[label]), f"Avertizare roșie ! neconfirmată — {label}")
    for key in (*ime.FIELDS, *ERRORS.values(), ui.CONSENT, ui.SUBMIT):
        print(key, items[key]["bounds"], flush=True)
    print("PASS M036 — două erori, focus Email, acord activ și CTA dezactivat.", flush=True)
    return scroll, items


def swipe(scroll, up=False):
    l, t, r, b = ui.bounds(scroll)
    delta = (b - t) // 3
    start, end = b - delta, t + delta
    if up:
        start, end = end, start
    x = str(l + (r-l) // 32)
    ui.shell("input", "swipe", x, str(start), x, str(end), "600")
    sleep(.5)


def traverse(out, name, size, keyboard=False):
    # Începem din poziția focalizată după eroare, apoi acoperim întregul formular.
    seen = set()
    needed = {MISMATCH, ui.SUBMIT} if keyboard else EXPECTED
    going_up = not keyboard
    previous = None
    for step in range(40):
        scroll, items = inspect()
        rect = ui.bounds(scroll)
        if keyboard:
            ime.ime(True)
            require(rect[3] == ime.ime_top(), "Gboard nu mai este aliniat cu formularul.")
        if name == "tall":
            require(rect[1] > 0, "Lipsește spațiul pentru decupaj.")
        geometry = {k: v["bounds"] for k, v in items.items()}
        if "Înapoi" in items:
            going_up = False
        end = not going_up and ui.SUBMIT in items and (
            scroll["scrollable"] != "true" or geometry == previous)
        if items.keys() - seen or end:
            ui.capture(out / f"{name}-{step:02d}.png", *size)
        seen.update(items)
        if end:
            require(needed <= seen, f"{name} — lipsă sau tăiate — " + ", ".join(sorted(needed - seen)))
            print(f"PASS {name} — final, CTA dezactivat {geometry[ui.SUBMIT]}", flush=True)
            return
        require(scroll["scrollable"] == "true" and previous != geometry,
                f"{name} — derulare blocată înainte de final.")
        previous = geometry
        swipe(scroll, going_up)
    raise RuntimeError(f"{name} — final inaccesibil.")


def seek(kind, label, *, up=False):
    for _ in range(16):
        nodes = ui.snapshot()
        scroll = ui.find(nodes, "ScrollView")
        require(scroll, "Formular indisponibil după recreare.")
        target = ui.find(nodes, kind, label)
        if roles.inside(target, ui.bounds(scroll)) and ui.reachable(target, ui.bounds(scroll)):
            return nodes, target
        swipe(scroll, up)
    raise RuntimeError(f"Control inaccesibil după recreare — {label}")


def refill():
    # Android nu restaurează parolele. Nu rescriem numele, adresa sau acordul.
    seek("ImageButton", "Înapoi", up=True)
    for label, prefix in ((PASSWORD, "Rb8"), (CONFIRM, "Qa7")):
        _, field = seek("EditText", label)
        require(field["password"] == "true" and not field["text"],
                "Editorul recreat nu este gol și protejat.")
        roles.click(field)
        current = ui.snapshot()
        focused = ui.find(current, "EditText", label)
        require(focused and focused["focused"] == focused["password"] == "true"
                and not focused["text"], "Editor protejat fără focus.")
        # roles.click(..., value) folosește local.type_at: atinge centrul actual
        # și transmite valoarea pe stdin. Nu reutilizăm coordonatele dinainte de focus.
        scroll = ui.find(current, "ScrollView")
        require(scroll and roles.inside(focused, ui.bounds(scroll)) and ui.reachable(focused, ui.bounds(scroll)),
                "Editor inaccesibil după focalizare.")
        roles.click(focused, prefix + secrets.token_hex(4))
        sleep(1.7)
        field = ui.find(ui.snapshot(), "EditText", label)
        require(field and field["password"] == "true" and field["text"] in MASKS,
                "Mascare incorectă la reintroducere.")
    # registrationReview supraviețuiește recreării. Eroarea reapare automat,
    # deci nu apăsăm un CTA dezactivat și nu cerem mutarea focusului la Email.
    privacy.offline()
    ime.ime(False)
    for _ in range(16):
        scroll, items = inspect()
        if ui.SUBMIT in items:  # inspect verifică enabled=false și întreaga țintă.
            break
        swipe(scroll)
    else:
        raise RuntimeError("CTA dezactivat inaccesibil după recreare.")
    seek("ImageButton", "Înapoi", up=True)


def layouts(out):
    for name in ("compact", "tall", "landscape"):
        with profile(name):
            refill()
            size = tuple(map(int, ui.PROFILES[name][0].split("x")))
            traverse(out, name, size)
        ime.ime(False)
        privacy.offline()


def keyboard(out, initial):
    require(_access.get("secure", "default_input_method").startswith(GBOARD), "Este necesar Gboard.")
    full = ui.bounds(initial[0])[3]
    with setting("secure", ime.SETTING, "1"):
        roles.click(initial[1][EMAIL])
        ime.wait_for_ime(full)
        for label, name in ((EMAIL, "email"), (PASSWORD, "password"), (CONFIRM, "confirm")):
            scroll, items = inspect(focus=label)
            state = ime.ime(True)
            top = ime.ime_top()
            require(GBOARD in state and ui.bounds(scroll)[3] == top and 0 < top < full - 60,
                    f"Gboard nealiniat la {label}.")
            ime.check_action(label, state)
            if label == PASSWORD:
                require(EYE in items, "Ochiul parolei este acoperit.")
            if label == EMAIL:
                require(ADDRESS_ERROR in items, "Eroarea Email este acoperită.")
            ui.capture(out / f"ime-{name}.png", 500, 1055)
            print(f"{label} {items[label]['bounds']}, IME y={top}", flush=True)
            if label != CONFIRM:
                ui.shell("input", "tap", "460", str(full - 36))
                sleep(.7)
        # Nu apăsăm Done sau butonul dezactivat.
        traverse(out, "ime", (500, 1055), keyboard=True)
        roles.key("BACK")
        ime.ime(False)
    return inspect(full=True)


def native_focus(reader):
    # Citim doar clasele și flagurile de focus. UI Automator ar suspenda TalkBack.
    dump = reader.shell("dumpsys", "activity", roles.ENTRY)
    require("mResumed=true" in dump and "View Hierarchy:" in dump, "M036 nu este în prim-plan.")
    # View.toString descrie vizibilitatea proprie. Copiii unui părinte GONE
    # sau INVISIBLE pot avea în continuare flagul V (inclusiv butonul de login).
    rows = re.finditer(r"^([ \t]*)([\w.$]+)\{[\da-fA-F]+[ \t]+([VIG]\S*)[ \t]+(\S+)",
                       dump.split("View Hierarchy:", 1)[1], re.M)
    controls = []
    hidden_depth = None
    for row in rows:
        indent, name, flags, state = row.groups()
        depth = len(indent.expandtabs())
        if hidden_depth is not None:
            if depth > hidden_depth:
                continue
            hidden_depth = None
        if flags[0] != "V":
            hidden_depth = depth
            continue
        if not name.startswith("android.widget."):
            continue
        kind = name.rsplit(".", 1)[-1]
        if kind in ("Button", "ImageButton", "CheckBox", "EditText") or (
                kind == "TextView" and flags.startswith("VF")):
            controls.append((kind, flags, state))

    def diagnostic():
        # Niciun text, identificator, coordonată sau fragment brut din dumpsys.
        def flag(value):
            return value if re.fullmatch(r"[A-Z.]{1,16}", value) else "?"
        return " | ".join(f"{kind} {flag(flags)} {flag(state)}" for kind, flags, state in controls)

    kinds = [kind for kind, label in _access.ORDER if label in ORDER]
    if [kind for kind, _, _ in controls] != [*kinds, "Button"]:
        raise RuntimeError("Structura nativă M036 diferă — " + diagnostic())
    focused = [i for i, (_, _, state) in enumerate(controls) if state[1:2] == "F"]
    if len(focused) > 1 or len(ORDER) in focused:
        raise RuntimeError("Focus ambiguu sau pe CTA dezactivat — " + diagnostic())
    return ORDER[focused[0]] if focused else None


def accessibility(out, initial):
    from PIL import Image
    bounds = {key: ui.bounds(initial[1][key]) for key in ORDER}
    seen, captures = [], []
    with talkback() as reader:
        for _ in range(len(ORDER) + 6):
            reader.tab()
            label = native_focus(reader)
            if "mInputShown=true" in reader.shell("dumpsys", "input_method"):
                roles.key("BACK")
                ime.ime(False)
                require(native_focus(reader) == label, "Închiderea IME a mutat focusul.")
            reader.check()
            if label is None and (not seen or seen[-1] == ORDER[-1]):
                continue
            require(label is not None, "Oprire Tab neașteptată.")
            duplicate = seen and label == seen[-1] == ui.CONSENT + "."
            if seen and not duplicate:
                require(label == ORDER[(ORDER.index(seen[-1]) + 1) % len(ORDER)],
                        f"Ordine Tab incorectă după {seen[-1]}.")
            png = reader.adb("exec-out", "screencap", "-p")
            with Image.open(BytesIO(png)) as image:
                require(image.format == "PNG" and image.size == (500, 1055), "Cadru TalkBack incorect.")
                l, t, r, b = bounds[label]
                def green(x):
                    cr, cg, cb = image.getpixel((x, (t + b) // 2))[:3]
                    return cg > max(cr, cb) + 45
                require(all(any(green(x + d) for d in range(5)) for x in (l, r-5)),
                        f"Inel TalkBack neconfirmat — {label}")
            captures.append(png)
            if not duplicate:
                seen.append(label)
            print(f"TalkBack {len(captures)} — {label}", flush=True)
            if set(seen) == set(ORDER):
                break
        require(set(seen) == set(ORDER), "Traseu TalkBack incomplet.")
    require(not _access.bound(), "TalkBack a rămas activ.")
    ime.ime(False)
    inspect(full=True)
    for index, png in enumerate(captures, 1):
        with (out / f"tab-{index:02d}.png").open("xb") as file:
            file.write(png)


def exercise(out, check):
    prepare()
    if check == "baseline":
        return baseline(out)
    if check in ("all", "reference"):
        initial = reference(out)
        if check == "reference":
            return
        roles.key("HOME")
        require(b"mResumed=false" in roles.shell("dumpsys", "activity", roles.ENTRY), "Fundal neconfirmat.")
        require("Status: ok" in ui.shell("am", "start", "-W", "-n", ui.PKG + "/ro.sarbato.mobile.LaunchActivity"),
                "Reluare eșuată.")
        ime.ime(False)
        initial = inspect(full=True, focus=EMAIL)
        ui.capture(out / "resumed.png", 500, 1055)
    else:
        initial = inspect(full=True, focus=EMAIL)
    if check in ("all", "ime"):
        initial = keyboard(out, initial)
    if check in ("all", "accessibility"):
        accessibility(out, initial)
    if check in ("all", "layout"):
        layouts(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", choices=("baseline", "reference", "layout", "accessibility", "ime", "all"),
                        required=True)
    args = parser.parse_args()
    form.preflight()
    privacy.offline()
    require(ui.display() == BASE and not _access.bound(), "Profil inițial incorect sau TalkBack activ.")
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        with setting("system", "show_password", "0"):
            exercise(args.output, args.check)
        privacy.offline()
        require(ui.display() == BASE, "Profilul inițial nu a fost restaurat.")
        print(f"PASS M036 {args.check} — localQa offline, profil restaurat.", flush=True)
    finally:
        ime.shell("am", "force-stop", ui.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, privacy.Failure) as error:
        sys.exit(f"FAIL M036 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M036 — {type(error).__name__}")
