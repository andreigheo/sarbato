#!/usr/bin/env python3
"""M003 pe AVD Sarbato cu tastatura andocată. Director opțional pentru PNG-uri fără date."""
import argparse
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import time
from xml.etree import ElementTree

SERIAL = "emulator-5580"
PKG = "ro.sarbato.mobile.localqa"
SETTING = "show_ime_with_hard_keyboard"
FIELDS = ("Prenume", "Nume", "Email", "Parolă", "Confirmă parola")
WELCOME = ("Creează un cont", "Conectează-te", "Am o invitație")
TARGET = 60  # 48 dp at 200 dpi


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def adb(*args):
    # Never echo command lines, stderr, XML or IME dumps, even on failure.
    try:
        return subprocess.check_output(["adb", "-s", SERIAL, *args], timeout=30,
                                       stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("Comanda ADB a eșuat sau a expirat.") from None


def shell(*args):
    return adb("shell", *args).decode("utf-8", "replace").strip()


def preflight():
    require(adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD greșit.")
    for key, value in (("size", "500x1055"), ("density", "200")):
        actual = re.findall(r": ([0-9x]+)", shell("wm", key))
        require(actual[-1:] == [value], f"Este necesar wm {key} {value}.")
    apk = re.search(r"^package:(/data/app/[\w./=+~-]+/base\.apk)$",
                    shell("pm", "path", PKG), re.M)
    require(apk, "Lipsește APK-ul localQa instalat.")
    digest = shell("sha256sum", apk[1])[:64]
    require(re.fullmatch("[0-9a-f]{64}", digest), "Nu pot identifica APK-ul instalat.")
    print(f"M003 {SERIAL} Sarbato 500x1055 200 dpi {PKG} SHA-256 {digest}", flush=True)


def snapshot():
    # The pipe gives FileWriter a reopenable stdout, without a device-side XML file.
    for _ in range(3):
        data = adb("exec-out", "uiautomator dump /dev/stdout | cat")
        start, end = data.find(b"<hierarchy"), data.find(b"</hierarchy>")
        if 0 <= start < end:
            root = ElementTree.fromstring(data[start:end + len(b"</hierarchy>")])
            nodes = [n.attrib for n in root.iter("node")
                     if n.get("package") == PKG and n.get("enabled") == "true"]
            if nodes:
                return nodes
        time.sleep(.3)
    raise RuntimeError("Ierarhia Android localQa nu este disponibilă.")


def find(nodes, kind, label=None):
    return next((n for n in nodes if n["class"] == "android.widget." + kind
                 and (label is None or label in (n["content-desc"], n["text"]))), None)


def bounds(node):
    return tuple(map(int, re.findall(r"-?\d+", node["bounds"])))


def bottom(nodes):
    scroll = find(nodes, "ScrollView")
    require(scroll, "Lipsește zona derulabilă.")
    return bounds(scroll)[3]


def reachable(nodes, node):
    if not node or node["clickable"] != "true":
        return False
    x, y, r, b = bounds(node)
    return 0 <= x < r <= 500 and 0 <= y < b <= bottom(nodes) and min(r - x, b - y) >= TARGET


def tap(nodes, kind, label):
    node = find(nodes, kind, label)
    require(reachable(nodes, node), f"Control inaccesibil — {label}")
    x, y, r, b = bounds(node)
    shell("input", "tap", str((x + r) // 2), str((y + b) // 2))


def welcome():
    for _ in range(3):
        nodes = snapshot()
        if all(reachable(nodes, find(nodes, "Button", label)) for label in WELCOME):
            return nodes
    raise RuntimeError("Nu sunt vizibile cele trei acțiuni din M002.")


def ime(shown):
    state = shell("dumpsys", "input_method")
    require(f"mInputShown={str(shown).lower()}" in state,
            "Tastatura nu este activă." if shown else "Tastatura a rămas deschisă.")
    return state


def focused(label, full):
    nodes = snapshot()
    field = find(nodes, "EditText", label)
    require(reachable(nodes, field) and field["focused"] == "true",
            f"Focus incorect sau câmp acoperit — {label}")
    require(bottom(nodes) < full - TARGET, "Tastatura nu a redus zona formularului.")
    return nodes


def check_action(label, state):
    # Match the editor for this app and field, not an arbitrary historical entry.
    field_id = 101 + FIELDS.index(label)
    action = 6 if label == FIELDS[-1] else 5
    number = r"(0x[0-9a-fA-F]+|\d+)"
    for block in state.split("imeOptions=")[1:]:
        options = re.match(number, block)
        field = re.search(r"\bfieldId=" + number, block)
        package = re.search(r"\bpackageName=(\S+)", block)
        if options and field and package and package[1] == PKG and int(field[1], 0) == field_id:
            require(int(options[1], 0) & 0xff == action, f"Acțiune IME greșită — {label}")
            return "DONE (neapăsat)" if action == 6 else "NEXT"
    raise RuntimeError(f"EditorInfo indisponibil pentru {label}.")


def masked(field):
    # Some Android versions omit protected text entirely from accessibility.
    return field["password"] == "true" and field["text"] in ("", "••", "●●", "**")


def toggle(label, subject, full):
    # Two ephemeral keystrokes, never a password in argv, screenshots or files.
    keys = [secrets.randbelow(26) + 29 for _ in range(2)]
    shell("input", "keyevent", *map(str, keys))
    time.sleep(1.7)  # Android may briefly reveal the last typed character.
    nodes = focused(label, full)
    field = find(nodes, "EditText", label)
    require(masked(field), f"Masca inițială lipsește — {label}")
    tap(nodes, "ImageButton", "Arată " + subject)
    nodes = focused(label, full)
    field = find(nodes, "EditText", label)
    require(field["password"] == "false" and
            field["text"] == "".join(chr(k - 29 + ord("a")) for k in keys),
            f"Afișare incorectă — {label}")
    tap(nodes, "ImageButton", "Ascunde " + subject)
    nodes = focused(label, full)
    field = find(nodes, "EditText", label)
    require(masked(field) and reachable(nodes, find(nodes, "ImageButton", "Arată " + subject)),
            f"Remascare incorectă — {label}")
    shell("input", "keyevent", "KEYCODE_DEL", "KEYCODE_DEL")
    require(not find(focused(label, full), "EditText", label)["text"],
            f"Câmpul nu s-a golit — {label}")
    print(f"PASS {label} — mascată, vizibilă, remascată, golită", flush=True)


def capture_empty(out, name):
    if out:
        png = adb("exec-out", "screencap", "-p")
        require(png.startswith(b"\x89PNG\r\n\x1a\n"), "Captură PNG invalidă.")
        with (out / name).open("xb") as file:
            file.write(png)


def actions(nodes):
    for _ in range(4):
        buttons = [find(nodes, "Button", label) for label in ("Creează contul", "Conectează-te")]
        if all(reachable(nodes, button) for button in buttons):
            print(f"PASS Creează contul {bounds(buttons[0])}, Conectează-te {bounds(buttons[1])}, "
                  f"formular până la y={bottom(nodes)}", flush=True)
            return nodes
        require(find(nodes, "ScrollView")["scrollable"] == "true", "Formular nederulabil.")
        # Start in the left gutter, outside the controls and above the IME.
        shell("input", "swipe", "18", str(bottom(nodes) - 80), "18", "130", "400")
        time.sleep(.5)
        nodes = snapshot()
    raise RuntimeError("Ultimele acțiuni sunt inaccesibile.")


def require_empty(nodes, *, visible_only=False):
    # With the IME open, Android may omit controls outside the scroll viewport.
    for label in FIELDS:
        field = find(nodes, "EditText", label)
        if visible_only and field is None:
            continue
        require(field and not field["text"], f"Câmp lipsă sau completat — {label}")
    consent = find(nodes, "CheckBox")
    if consent or not visible_only:
        require(consent and consent["checked"] == "false", "Acordul trebuie să fie nebifat.")


def open_empty(welcome_nodes):
    tap(welcome_nodes, "Button", WELCOME[0])
    time.sleep(.6)
    nodes = snapshot()
    ime(False)
    require_empty(nodes)
    return nodes, bottom(nodes)


def ime_top():
    frame = re.search(r"type=ime frame=\[0,(\d+)\]\[500,1055\].*?visible=true",
                      shell("dumpsys", "window"))
    return int(frame[1]) if frame else 0


def wait_for_ime(full):
    # A cold Gboard process can take several seconds after the AVD boots.
    for _ in range(30):
        time.sleep(.35)
        if 0 < ime_top() < full - TARGET:
            break
    else:
        raise RuntimeError("Nu s-a afișat tastatura andocată la marginea de jos.")
    ime(True)
    time.sleep(.65)


def empty_done(out, welcome_nodes):
    # Fresh M003. No keystrokes or consent changes before DONE: the first
    # validation branch in Registration.kt must stop at the empty first name.
    nodes, full = open_empty(welcome_nodes)
    tap(nodes, "EditText", FIELDS[-1])
    wait_for_ime(full)
    previous = None
    for _ in range(4):
        nodes = snapshot()
        field = find(nodes, "EditText", FIELDS[-1])
        eye = find(nodes, "ImageButton", "Arată confirmarea parolei")
        if not field or not eye:
            continue
        geometry = (bounds(field), bounds(eye), bottom(nodes), ime_top())
        print(f"Confirmare directă — câmp, ochi, formular, IME {geometry}", flush=True)
        if geometry == previous and geometry[2] == geometry[3] and 0 < geometry[3] < full - TARGET:
            break
        previous = geometry
    else:
        raise RuntimeError("Poziția confirmării nu s-a stabilizat.")
    capture_empty(out, "m003-ime-direct.png")
    require(field["focused"] == "true" and all(reachable(nodes, control) and
            bounds(control)[3] <= geometry[3] - 12 for control in (field, eye)),
            "Câmpul și butonul trebuie să fie integral vizibile cu 12 px deasupra tastaturii.")
    require_empty(nodes, visible_only=True)
    check_action(FIELDS[-1], ime(True))
    shell("input", "tap", "460", str(full - 36))

    for _ in range(3):
        time.sleep(.4)
        nodes = snapshot()
        require_empty(nodes, visible_only=True)
        first = find(nodes, "EditText", FIELDS[0])
        if reachable(nodes, first) and first["focused"] == "true":
            break
    else:
        raise RuntimeError("După DONE, focusul nu a revenit la Prenume.")
    capture_empty(out, "m003-ime-done.png")

    # Gboard can remain open after local validation. Verify every control
    # again at full height, including the consent checkbox below the fold.
    if "mInputShown=true" in shell("dumpsys", "input_method"):
        shell("input", "keyevent", "KEYCODE_BACK")
        time.sleep(.6)
    ime(False)
    nodes = snapshot()
    require(bottom(nodes) == full, "Formularul nu a revenit la înălțimea inițială.")
    require_empty(nodes)
    print("PASS DONE apăsat → focus Prenume, cinci câmpuri goale și acord nebifat", flush=True)


def run(out, done_only=False):
    start = shell("am", "start", "-S", "-W", "-n", PKG + "/ro.sarbato.mobile.LaunchActivity")
    require("Status: ok" in start, "Lansarea localQa a eșuat.")
    time.sleep(2)
    if done_only:
        return empty_done(out, welcome())
    nodes, full = open_empty(welcome())
    capture_empty(out, "m003-empty.png")
    tap(nodes, "EditText", FIELDS[0])
    wait_for_ime(full)
    capture_empty(out, "m003-ime.png")
    for label in FIELDS:
        time.sleep(.6)
        nodes = focused(label, full)
        action = check_action(label, ime(True))
        print(f"PASS {label} — IME activ, {action}, formular până la y={bottom(nodes)}", flush=True)
        if label in FIELDS[-2:]:
            toggle(label, "parola" if label == FIELDS[-2] else "confirmarea parolei", full)
        if label != FIELDS[-1]:
            # Reserve DONE for a fresh form after returning to M002.
            check_action(label, ime(True))
            shell("input", "tap", "460", str(full - 36))

    nodes = actions(snapshot())
    ime(True)
    capture_empty(out, "m003-ime-actions.png")
    require(bottom(nodes) < full - TARGET, "Tastatura s-a închis la derulare.")
    print("PASS Ultima acțiune accesibilă cu IME activ", flush=True)
    shell("input", "keyevent", "KEYCODE_BACK")
    time.sleep(.6)
    nodes = snapshot()
    ime(False)
    require(bottom(nodes) == full and find(nodes, "EditText", FIELDS[-1]),
            "Primul Înapoi nu a păstrat formularul M003.")
    actions(nodes)
    print("PASS Înapoi închide tastatura și păstrează M003", flush=True)
    shell("input", "keyevent", "KEYCODE_BACK")
    time.sleep(.6)
    welcome_nodes = welcome()
    print("PASS Înapoi revine la M002", flush=True)
    empty_done(out, welcome_nodes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--done-only", action="store_true")
    args = parser.parse_args()
    out = args.output
    if out:
        out.mkdir(parents=True, exist_ok=True)
    preflight()
    saved = shell("settings", "get", "secure", SETTING)
    require(saved in ("null", "0", "1"), "Setare IME necunoscută.")
    try:
        shell("settings", "put", "secure", SETTING, "1")
        require(shell("settings", "get", "secure", SETTING) == "1", "IME nu poate fi activat.")
        run(out, args.done_only)
    except BaseException:
        # Even a failed eye-toggle check must not leave the marker on screen.
        shell("am", "force-stop", PKG)
        raise
    finally:
        if saved == "null":
            shell("settings", "delete", "secure", SETTING)
        else:
            shell("settings", "put", "secure", SETTING, saved)
        require(shell("settings", "get", "secure", SETTING) == saved, "Restaurarea IME a eșuat.")
        print("PASS Setarea tastaturii restaurată", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except RuntimeError as error:
        sys.exit(f"FAIL — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL — Test întrerupt sau date Android neașteptate.")
