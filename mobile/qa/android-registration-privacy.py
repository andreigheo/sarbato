#!/usr/bin/env python3
"""M003 localQa offline. Verifică acordul și remascarea fără capturi sau fișiere UI."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import signal
import sys
import time

sys.dont_write_bytecode = True
spec = spec_from_file_location("local", Path(__file__).with_name("android-local.py"))
local = module_from_spec(spec)
spec.loader.exec_module(local)
adb, shell = local.adb, local.shell
SECRETS = (("Parolă", "parola"), ("Confirmă parola", "confirmarea parolei"))
SUBMIT = "Creează contul"
UNCERTAIN = "Nu am putut confirma rezultatul. Verifică mesajele primite înainte de a trimite din nou."


class Failure(Exception):
    pass


def require(ok, message):
    if not ok:
        raise Failure(message)


def offline():
    # localQa targets device loopback. Never create or remove a reverse mapping.
    require(b"tcp:4000" not in adb("reverse", "--list").split(), "Portul API este redirecționat.")
    listeners = shell("ss -ltn 2>/dev/null || netstat -ltn 2>/dev/null || true")
    require(re.search(rb"Local\s+Address", listeners, re.I) and not re.search(rb":4000\s", listeners),
            "Portul local 4000 nu este confirmat liber.")


def preflight():
    require(local.PKG == "ro.sarbato.mobile.localqa" and
            adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD sau pachet greșit.")
    require(shell("pm", "path", local.PKG).startswith(b"package:"), "Lipsește localQa.")
    require(shell("wm", "size").split()[-1:] == [b"500x1055"] and
            shell("wm", "density").split()[-1:] == [b"200"], "Este necesar 500×1055 la 200 dpi.")
    require(float(shell("settings", "get", "global", "animator_duration_scale")) == 0 and
            float(shell("settings", "get", "system", "font_scale")) == 1 and
            shell("settings", "get", "secure", "show_ime_with_hard_keyboard").strip() == b"0",
            "Sunt necesare animator 0, font 1 și tastatură fizică.")
    require(re.fullmatch(r"mobile[0-9a-f]{10}@example\.test", local.EMAIL),
            "Este necesară identitatea sintetică locală.")
    offline()


def snapshot():
    # android-local streams UIAutomator XML through stdout. Never print nodes.
    return [n for n in local.snapshot() if n.get("package") == local.PKG]


def control(nodes, kind, label=None):
    matches = [n for n in nodes if n.get("class") == "android.widget." + kind and
               (label is None or label in (n.get("content-desc"), n.get("text")))]
    require(len(matches) == 1 and matches[0].get("enabled") == "true",
            f"Control absent sau inactiv — {label or kind}")
    return matches[0]


def tap(node):
    x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds", "")))
    require(node.get("clickable") == "true" and 0 <= x < right <= 500 and 0 <= y < bottom <= 1055,
            "Control inaccesibil.")
    local.tap((x + right) // 2, (y + bottom) // 2)


def check_email(nodes, expected, checked, editing=False):
    field = control(nodes, "EditText", "Email")
    require(field.get("text") == expected, "Editarea adresei nu a produs textul așteptat.")
    require(control(nodes, "CheckBox").get("checked") == str(checked).lower(),
            "Acordul are o stare incorectă după editare.")
    if editing:
        require(field.get("focused") == "true", "Editarea adresei a pierdut focusul.")


def change_email():
    nodes = snapshot()
    check_email(nodes, local.EMAIL, True)
    tap(control(nodes, "EditText", "Email"))
    shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_SPACE")
    check_email(snapshot(), local.EMAIL + " ", True, editing=True)
    shell("input", "keyevent", "KEYCODE_DEL")
    check_email(snapshot(), local.EMAIL, True, editing=True)
    print("PASS M003 — acord păstrat pentru adresa echivalentă după normalizare.", flush=True)

    # A second keystroke without a new tap proves the same editor still accepts input.
    shell("input", "keyevent", "KEYCODE_MOVE_HOME", "KEYCODE_X")
    check_email(snapshot(), "x" + local.EMAIL, False, editing=True)
    shell("input", "keyevent", "KEYCODE_Y")
    nodes = snapshot()
    changed = "xy" + local.EMAIL
    check_email(nodes, changed, False, editing=True)
    print("PASS M003 — schimbarea adresei debifează acordul și păstrează focusul.", flush=True)
    tap(control(nodes, "CheckBox"))
    check_email(snapshot(), changed, True)
    return changed


def check_passwords(nodes, visible):
    for label, subject in SECRETS:
        field = control(nodes, "EditText", label)
        value = field.get("text", "")
        if visible:
            require(field.get("password") == "false" and value == local.PASSWORD,
                    f"Afișare explicită neconfirmată — {label}")
        else:
            # Sarbato exposes mask glyphs. An emptied field is not proof of remasking.
            require(field.get("password") == "true" and
                    value in {c * len(local.PASSWORD) for c in "•●*"},
                    f"Remascare neconfirmată — {label}")
        action = ("Ascunde " if visible else "Arată ") + subject
        require(control(nodes, "ImageButton", action).get("clickable") == "true",
                f"Control indisponibil — {action}")


def submit_offline(address):
    nodes = snapshot()
    check_email(nodes, address, True)
    check_passwords(nodes, visible=False)
    offline()
    for _, subject in SECRETS:
        tap(control(nodes, "ImageButton", "Arată " + subject))
        nodes = snapshot()
    check_passwords(nodes, visible=True)
    check_email(nodes, address, True)
    offline()
    tap(control(nodes, "Button", SUBMIT))
    for _ in range(5):
        dialog = snapshot()
        if any(n.get("text") == UNCERTAIN for n in dialog):
            break
        time.sleep(.3)
    else:
        raise Failure("Dialogul de rezultat incert nu a apărut.")
    require(b"mInputShown=true" not in shell("dumpsys", "input_method"),
            "Tastatura ar intercepta Înapoi.")
    shell("input", "keyevent", "KEYCODE_BACK")
    nodes = snapshot()
    require(not any(n.get("text") == UNCERTAIN for n in nodes), "Dialogul a rămas deschis.")
    check_passwords(nodes, visible=False)
    check_email(nodes, address, True)
    control(nodes, "Button", SUBMIT)


def run():
    preflight()
    try:
        start = shell("am", "start", "-S", "-W", "-n", local.PKG + "/ro.sarbato.mobile.LaunchActivity")
        require(b"Status: ok" in start, "Lansarea localQa a eșuat.")
        time.sleep(2)
        local.fill_registration()
        address = change_email()
        for attempt in ("Trimitere", "Retrimitere"):
            submit_offline(address)
            print(f"PASS M003 — {attempt} offline, ambele parole afișate, dialog incert, "
                  "Înapoi, ambele mascate, „Arată parola” și „Arată confirmarea parolei”.", flush=True)
    finally:
        # Also remove the form from view if a check fails while text is visible.
        shell("am", "force-stop", local.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except Failure as error:
        sys.exit(f"FAIL M003 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M003 — Test întrerupt sau date Android neașteptate.")
