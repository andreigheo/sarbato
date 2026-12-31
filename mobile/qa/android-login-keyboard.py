#!/usr/bin/env python3
"""M019 — conectare offline cu Gboard real, fără Done sau trimitere."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import os
from pathlib import Path
import re
import secrets
import signal
import string
import struct
import subprocess
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


login, layout = load("login"), load("login-layout")
ui, ime, roles, privacy = login.ui, login.ime, login.roles, login.privacy
draft, rotation, require = login.draft, login.qa.rotation, login.require
EMAIL, PASSWORD, EYE = layout.EMAIL, layout.PASSWORD, layout.EYE
FULL = 1025
stage = "precondiții"


def enter(value):
    # Editorul este deja focalizat. Nu mai atingem ecranul și nu închidem IME.
    require(value == login.ADDRESS or re.fullmatch(r"[a-zA-Z0-9]{11}", value), "Date sintetice invalide.")
    subprocess.run(["adb", "-s", ui.SERIAL, "shell", "-T", "sh"],
                   input=f"input text {value}\n".encode("ascii"), check=True, timeout=15,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def editor(nodes, label):
    field = login.control(nodes, "EditText", label)
    top = ime.ime_top()
    require(ime.reachable(nodes, field) and field["focused"] == "true"
            and 0 < top == ime.bottom(nodes) < FULL - ime.TARGET,
            f"Focus sau geometrie Gboard incorectă la {label}, IME y={top}.")
    state = ime.ime(True)
    field_id, action = (201, 5) if label == EMAIL else (202, 6)
    number = r"(0x[\da-fA-F]+|\d+)"
    for block in state.split("imeOptions=")[1:]:
        options = re.match(number, block)
        target = re.search(r"\bfieldId=" + number, block)
        package = re.search(r"\bpackageName=(\S+)", block)
        if options and target and package and package[1] == ui.PKG and int(target[1], 0) == field_id:
            require(layout.GBOARD in state and int(options[1], 0) & 255 == action,
                    f"Gboard sau acțiune IME incorectă la {label}.")
            return
    raise RuntimeError(f"EditorInfo indisponibil la {label}.")


def form(original, *, filled=True, address=login.ADDRESS):
    nodes = ui.snapshot()
    require(rotation.activity() == original, "Procesul sau instanța EntryActivity s-a schimbat.")
    email, password = (login.control(nodes, "EditText", label) for label in (EMAIL, PASSWORD))
    require(rotation.fields(nodes) == [email, password] and email["text"] == address
            and email["password"] == "false" and password["password"] == "true"
            and (password["text"] in draft.MASKS if filled else not password["text"])
            and layout._access.get("system", "show_password") == "0",
            "Adresă, editor sau mască incorectă. Captură refuzată.")
    login.control(nodes, "ImageButton", EYE)
    require(login.control(nodes, "CheckBox", login.REMEMBER)["checked"] == "true",
            "Ține-mă conectat nu mai este bifat.")
    allowed = login.LABELS | draft.MASKS | {login.ADDRESS}
    require(all(n[k].strip() in allowed for n in nodes for k in ("text", "content-desc")),
            "Captură refuzată — etichetă sau date neașteptate.")
    return nodes


def cursor_area(nodes):
    left, top, right, bottom = ui.bounds(login.control(nodes, "EditText", PASSWORD))
    eye_left, eye_top, eye_right, eye_bottom = ui.bounds(login.control(nodes, "ImageButton", EYE))
    # Omit the outline, its rounded corners and the entire visibility button.
    # The field can retain its 48 dp minimum even when the text gets smaller.
    inset = max(4, (bottom - top) // 10)
    require(left + inset < eye_left < eye_right <= right and top <= eye_top < eye_bottom <= bottom
            and bottom - top - 2 * inset >= 18, "Zona textului nu încape în editorul parolei.")
    return left + inset, top + inset, eye_left, bottom - inset


def native_cursor(data, area):
    from PIL import Image

    left, top, right, bottom = area
    with Image.open(BytesIO(data)) as image:
        pixels = image.crop(area).convert("L")
    # O coloană continuă prin mijlocul editorului, mult mai înaltă decât
    # punctele măștii. Coordonatele raportate includ ambii pixeli extremi.
    mid = pixels.height // 2
    columns = []
    for x in range(pixels.width):
        start, end = mid, mid
        while start > 0 and pixels.getpixel((x, start - 1)) < 175:
            start -= 1
        while end < pixels.height and pixels.getpixel((x, end)) < 175:
            end += 1
        if start < mid < end and end - start >= 18:
            columns.append((left + x, top + start, top + end - 1))
    if not columns or len(columns) > 5 or columns[-1][0] - columns[0][0] + 1 != len(columns):
        return None
    # Identify the eleven dots in the field itself. Reject a tall stroke before,
    # between or far beyond the dots, even if it has the right height and width.
    first, last = columns[0][0] - left, columns[-1][0] - left
    dots = []
    for x in range(pixels.width):
        if first <= x <= last or not any(pixels.getpixel((x, y)) < 175 for y in range(mid - 4, mid + 5)):
            continue
        if x > last:
            return None
        if not dots or x > dots[-1][1] + 1:
            dots.append([x, x])
        else:
            dots[-1][1] = x
    if len(dots) != 11:
        return None
    centers = [(a + b) / 2 for a, b in dots]
    pitch = (centers[-1] - centers[0]) / (len(centers) - 1)
    if any(abs(b - a - pitch) > 2 for a, b in zip(centers, centers[1:])):
        return None
    if abs((first + last) / 2 - centers[-1] - pitch / 2) > 2:
        return None
    return columns[0][0], min(c[1] for c in columns), columns[-1][0], max(c[2] for c in columns)


def capture(path, original, initial, *, keyboard=True):
    def checked():
        nodes = form(original)
        if keyboard:
            editor(nodes, PASSWORD)
        else:
            ime.ime(False)
            require(ime.bottom(nodes) == FULL and not 0 < ime.ime_top() < FULL
                    and ui.find(nodes, "TextView", layout.TITLE), "M018 nu a revenit integral.")
            for label in (login.MAGIC, ui.SIGNUP, "Înapoi"):
                login.control(nodes, layout.CONTROLS[label], label)
        return nodes

    privacy.offline()
    nodes = checked()
    if keyboard:
        area = cursor_area(nodes)
    deadline = monotonic() + 1.8
    while True:
        data = ime.adb("exec-out", "screencap", "-p")
        require(data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", data[16:24]) == layout.SIZE,
                "Captură PNG invalidă sau rezoluție diferită de 500×1055.")
        if not keyboard:
            break
        cursor = native_cursor(data, area)
        if cursor or monotonic() >= deadline:
            break
        del data
        sleep(.09)
    after = checked()
    with path.open("xb") as file:
        file.write(data)
    if keyboard:
        print(f"M019 — {path.name}, cursor={int(bool(cursor))}, "
              f"bounds={cursor}, căutare x={area[0]}..{area[2] - 1} y={area[1]}..{area[3] - 1}", flush=True)
    # Păstrăm PNG-ul sigur și când o țintă este decupată, pentru diagnostic vizual.
    for label in (EMAIL, PASSWORD, EYE, login.REMEMBER, login.RESET, ui.LOGIN):
        kind = layout.CONTROLS[label]
        node = login.control(nodes, kind, label)
        rect = ui.bounds(node)
        x, y, r, b = ui.bounds(initial[label])
        gap = ime.bottom(nodes) - rect[3]
        require(rect == ui.bounds(login.control(after, kind, label)) and ime.reachable(nodes, node)
                and roles.inside(node, ui.bounds(ui.find(nodes, "ScrollView")))
                and (rect[2] - rect[0], rect[3] - rect[1]) == (r - x, b - y)
                and (label != ui.LOGIN or not keyboard or gap >= 12),
                f"{label} instabil sau incomplet — bounds={rect}, spațiu jos={gap} px.")
    print(f"PASS geometrie M019 — {path.name}, buton {rect}, spațiu jos {gap} px.", flush=True)
    return not keyboard or bool(cursor)


def exercise(out):
    global stage
    stage = "pornire M002 → M018"
    require("Status: ok" in ime.shell("am", "start", "-S", "-W", *roles.LAUNCH), "Pornire eșuată.")
    sleep(1.7)
    roles.click(login.control(ime.welcome(), "Button", ui.LOGIN))
    scroll, initial = layout.reference()
    require(ui.bounds(scroll)[3] == FULL, "Înălțime inițială incorectă.")
    original = rotation.activity()
    stage = "Email → Next"
    roles.click(initial[EMAIL])
    ime.wait_for_ime(FULL)
    editor(form(original, filled=False, address=""), EMAIL)
    enter(login.ADDRESS)
    editor(form(original, filled=False), EMAIL)
    ime.shell("input", "tap", "460", str(FULL - 36))
    sleep(.7)
    stage = "Parolă după Next"
    editor(form(original, filled=False), PASSWORD)
    enter("".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(11)))
    sleep(1.7)
    stage = "android.png"
    cursors = {stage: capture(out / stage, original, initial)}

    stage = "HOME și relansare"
    roles.key("HOME")
    require(b"mResumed=false" in roles.shell("dumpsys", "activity", roles.ENTRY), "Fundal neconfirmat.")
    require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    sleep(.7)
    nodes = form(original)
    if not 0 < ime.ime_top() < FULL - ime.TARGET:
        ime.tap(nodes, "EditText", PASSWORD)
        print("M019 — Gboard redeschis după HOME.", flush=True)
    ime.wait_for_ime(FULL)
    stage = "resumed.png"
    cursors[stage] = capture(out / stage, original, initial)
    stage = "Înapoi → closed.png"
    roles.key("BACK")
    capture(out / "closed.png", original, initial, keyboard=False)
    stage = "Înapoi → M002"
    roles.key("BACK")
    require(not rotation.fields(ime.welcome()), "Formular încă prezent după Înapoi.")
    ime.ime(False)
    privacy.offline()
    login.qa.no_saved_session()
    # O clipire ratată nu trebuie să întrerupă probele HOME și Înapoi.
    stage = "cursor nativ"
    missing = [name for name, seen in cursors.items() if not seen]
    require(not missing, f"Cursor neobservat după cele 11 puncte. Probe păstrate — {', '.join(missing)}.")


def run(out):
    require(not os.getenv("ADB_TRACE") and ui.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == "emulator-5580", "Trasare activă sau țintă incorectă.")
    draft.form.preflight()
    privacy.offline()
    login.qa.no_saved_session()
    require(ui.display() == draft.BASE and not layout._access.bound()
            and layout._access.get("secure", "default_input_method").startswith(layout.GBOARD),
            "Profil incorect, TalkBack activ sau Gboard indisponibil.")
    out.mkdir(parents=True, exist_ok=True)
    require(not any((out / name).exists() for name in ("android.png", "resumed.png", "closed.png")),
            "Folosește un director fără capturi anterioare.")
    with draft.setting("system", "show_password", "0"), draft.setting("secure", ime.SETTING, "1"):
        try:
            exercise(out)
        finally:
            ime.shell("am", "force-stop", ui.PKG)
    print("PASS M019 — revenire M002, fără trimitere, setări restaurate.", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    try:
        run(parser.parse_args().out)
    except (RuntimeError, privacy.Failure, rotation.Failure) as error:
        sys.exit(f"FAIL M019 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M019 — {stage} — {type(error).__name__}")
