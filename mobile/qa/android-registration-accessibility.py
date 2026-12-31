#!/usr/bin/env python3
"""M003 gol, TalkBack și Tab pe AVD Sarbato. Fără instalare sau trimitere."""
import argparse
import json
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from xml.etree import ElementTree

SERIAL = "emulator-5580"
PKG = "ro.sarbato.mobile.localqa"
ENTRY = PKG + "/ro.sarbato.mobile.EntryActivity"
TALKBACK = "com.google.android.marvin.talkback/.TalkBackService"
SERVICES = "enabled_accessibility_services"
ENABLED = "accessibility_enabled"
TOUCH = "touch_exploration_enabled"
SIGNUP = "Creează un cont"
TERMS = "Accept termenii și politica de confidențialitate"
ORDER = [
    ("ImageButton", "Înapoi"), ("Button", "Organizez un eveniment"),
    ("EditText", "Prenume"), ("EditText", "Nume"), ("EditText", "Email"),
    ("EditText", "Parolă"), ("ImageButton", "Arată parola"),
    ("EditText", "Confirmă parola"), ("ImageButton", "Arată confirmarea parolei"),
    ("CheckBox", TERMS), ("TextView", TERMS + "."),
    ("Button", "Creează contul"), ("Button", "Conectează-te"),
]
PROFILE = {
    ("system", "font_scale"): "1.0",
    ("global", "animator_duration_scale"): "0",
    ("secure", "show_ime_with_hard_keyboard"): "0",
}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def adb(*args):
    try:
        return subprocess.check_output(["adb", "-s", SERIAL, *args], timeout=30,
                                       stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("Comandă ADB eșuată sau expirată.") from None


def shell(*args):
    return adb("shell", *args).decode("utf-8", "replace").strip()


def get(namespace, key):
    return shell("settings", "get", namespace, key)


def put(namespace, key, value):
    if value == "null":
        shell("settings", "delete", namespace, key)
    else:
        shell("settings", "put", namespace, key, shlex.quote(value))


def display(key):
    values = re.findall(r"(Physical|Override) " + key + r": ([0-9x]+)", shell("wm", key))
    require(values, "Nu pot citi wm " + key)
    return values[-1]


def night():
    return shell("cmd", "uimode", "night").split()[-1]


def save_settings():
    saved = {k: get(*k) for k in [*PROFILE, ("secure", SERVICES), ("secure", ENABLED),
                                  ("secure", TOUCH)]}
    mode = night()
    require(mode in ("no", "yes", "auto"), "Mod de noapte personalizat. Testul nu îl modifică.")
    return saved, {key: display(key) for key in ("size", "density")}, mode


def configure():
    shell("wm", "size", "500x1055")
    shell("wm", "density", "200")
    for key, value in PROFILE.items():
        put(*key, value)
    shell("cmd", "uimode", "night", "no")
    time.sleep(2)
    require(display("size")[1] == "500x1055" and display("density")[1] == "200"
            and night() == "no" and all(float(get(*k)) == float(v) for k, v in PROFILE.items()),
            "Configurație Android incorectă.")
    print("M003 500×1055 200 dpi, font 1.0, IME hardware, animator 0, night no", flush=True)


def restore(original):
    saved, wm, mode = original
    errors = []

    def attempt(fn, *args):
        try:
            fn(*args)
        except RuntimeError as error:
            errors.append(str(error))

    # Restore the service list first. Android updates both flags asynchronously.
    attempt(put, "secure", SERVICES, saved["secure", SERVICES])
    time.sleep(1)
    for key, value in saved.items():
        if key != ("secure", SERVICES):
            attempt(put, *key, value)
    attempt(shell, "cmd", "uimode", "night", mode)
    for key, (kind, value) in wm.items():
        attempt(shell, "wm", key, value if kind == "Override" else "reset")
    time.sleep(2)
    require(not errors and save_settings() == original, "Restaurarea setărilor nu a fost confirmată.")
    print("PASS Setările Android și serviciile de accesibilitate au fost restaurate.", flush=True)


def tree():
    # UiAutomation can suspend accessibility services. Only use it before the TalkBack pass.
    data = adb("exec-out", "uiautomator dump /dev/stdout | cat")
    xml = re.search(rb"<hierarchy\b.*?</hierarchy>", data, re.S)
    require(xml, "Lipsește arborele Android.")
    return [n.attrib for n in ElementTree.fromstring(xml[0]).iter("node") if n.get("package") == PKG]


def labelled(nodes, kind, label):
    key = "text" if kind in ("TextView", "Button") else "content-desc"
    matches = [n for n in nodes if n["class"] == "android.widget." + kind and n[key].strip() == label]
    require(len(matches) == 1, f"Etichetă absentă sau ambiguă — {label}")
    return matches[0]


def open_form():
    launch = shell("am", "start", "-S", "-W", "-n", PKG + "/ro.sarbato.mobile.LaunchActivity")
    require("Status: ok" in launch, "Lansarea localQa a eșuat.")
    time.sleep(2)
    welcome = tree()
    labelled(welcome, "Button", "Am o invitație")
    button = labelled(welcome, "Button", SIGNUP)
    x, y, r, b = map(int, re.findall(r"-?\d+", button["bounds"]))
    require(button["clickable"] == "true" and 0 <= x < r <= 500 and 0 <= y < b <= 1055,
            "Înregistrarea nu este accesibilă în M002.")
    shell("input", "tap", str((x + r) // 2), str((y + b) // 2))
    time.sleep(.8)
    return tree()


def check_labels(nodes):
    labelled(nodes, "TextView", SIGNUP)
    labelled(nodes, "ImageView", "Sarbato")
    fields = [n for n in nodes if n["class"] == "android.widget.EditText"]
    require(len(fields) == 5 and not any(n["text"] for n in fields), "Formularul trebuie să fie gol.")
    require([n["content-desc"] for n in fields] == [s for kind, s in ORDER if kind == "EditText"],
            "Câmpurile nu sunt în ordinea așteptată în arborele de accesibilitate.")
    labels = []
    for kind, label in ORDER:
        node = labelled(nodes, kind, label)
        # A text host with two ClickableSpans has no single click action.
        # Use the actual Tab trace for keyboard focus and test each link separately.
        flags = ("enabled", "focusable") if kind == "TextView" else ("enabled", "focusable", "clickable")
        require(all(node[k] == "true" for k in flags),
                f"Control inactiv sau fără focus — {label}")
        if kind == "EditText":
            labelled(nodes, "TextView", label)
            protected = label in ("Parolă", "Confirmă parola")
            require(node["password"] == str(protected).lower(), f"Tip de câmp incorect — {label}")
        if kind == "CheckBox":
            require(node["checkable"] == "true" and node["checked"] == "false", "Acord invalid.")
        labels.append({"class": kind, "label": label, "bounds": node["bounds"],
                       "focusable": node["focusable"], "clickable": node["clickable"]})
    print(f"PASS {len(labels)} controale etichetate, cinci câmpuri goale, acord nebifat.", flush=True)
    return labels


def bound():
    state = shell("dumpsys", "accessibility")
    return bool(re.search(r"Bound services:.*?TalkBack(?:Service)?\b", state, re.I))


def start_reader():
    services = get("secure", SERVICES)
    current = [] if services in ("null", "") else services.split(":")
    if not any(s.startswith(TALKBACK.split("/")[0] + "/") for s in current):
        put("secure", SERVICES, ":".join([*current, TALKBACK]))
    put("secure", ENABLED, "1")
    for _ in range(15):
        time.sleep(1)
        if bound() and get("secure", TOUCH) == "1":
            print("PASS TalkBack conectat, explorare tactilă activă.", flush=True)
            return
    raise RuntimeError("TalkBack nu s-a conectat sau explorarea tactilă este inactivă.")


def keyboard_focus(dump):
    # View.toString(): first flag group describes the view, second marks keyboard
    # focus (.F......). Match each class by native child order, including both eyes.
    require("mResumed=true" in dump and "View Hierarchy:" in dump, "M003 nu este în prim-plan.")
    rows = re.findall(r"^\s*android\.widget\.(\w+)\{[\da-fA-F]+\s+(V\S+)\s+(\S+)(.*)$",
                      dump.split("View Hierarchy:", 1)[1], re.M)
    fields = [re.search(r"#([0-9a-fA-F]+)\b", rest) for kind, _, _, rest in rows if kind == "EditText"]
    if any(fields):
        require([int(m[1], 16) for m in fields if m] == [101, 102, 103, 104, 105],
                "Identificatorii câmpurilor M003 nu corespund ordinii etichetelor.")
    controls = [(kind, state) for kind, flags, state, _ in rows
                if kind in ("Button", "ImageButton", "CheckBox", "EditText")
                or (kind == "TextView" and flags.startswith("VF"))]
    require([kind for kind, _ in controls] == [kind for kind, _ in ORDER],
            "Ierarhia nativă nu corespunde controalelor M003.")
    focused = [i for i, (_, state) in enumerate(controls) if state[1:2] == "F"]
    require(len(focused) <= 1, "Focus nativ ambiguu.")
    return focused[0] if focused else None


def start_reader_on_device():
    start_reader()
    time.sleep(2)
    window = shell("dumpsys", "window")
    if any("mCurrentFocus=" in line and "GrantPermissionsActivity" in line
           for line in window.splitlines()):
        record = shell("dumpsys", "activity", "activities")
        requester = re.search(r"GrantPermissionsActivity\b[^\n]*\n[^*]{0,800}?launchedFromPackage=([\w.]+)",
                              record)
        require(requester and requester[1] == TALKBACK.split("/")[0],
                "Solicitare de permisiune cu origine necunoscută.")
        # Back out of TalkBack's optional permission prompt on this test AVD.
        shell("input", "keyevent", "KEYCODE_BACK")
        time.sleep(1)
        print("Înapoi din cererea TalkBack, fără acordare de permisiuni.", flush=True)


def trace(out):
    start_reader_on_device()
    expected = 0
    for step in range(len(ORDER) + 5):
        if step:
            shell("input", "keyevent", "KEYCODE_TAB")
            time.sleep(.9)
        require(bound(), "TalkBack s-a deconectat.")
        require(any("mCurrentFocus=" in line and ENTRY in line
                    for line in shell("dumpsys", "window").splitlines()),
                "Altă fereastră peste M003. Verifică dacă TalkBack afișează tutorialul.")
        if "mInputShown=true" in shell("dumpsys", "input_method"):
            # TalkBack may request the keyboard for a focused editor independently
            # of the hardware-keyboard preference. Preserve the Tab destination.
            previous = keyboard_focus(shell("dumpsys", "activity", ENTRY))
            shell("input", "keyevent", "KEYCODE_BACK")
            time.sleep(.8)
            require("mInputShown=false" in shell("dumpsys", "input_method") and
                    keyboard_focus(shell("dumpsys", "activity", ENTRY)) == previous,
                    "Închiderea tastaturii a schimbat controlul focalizat.")
            print("Tastatura închisă, focalizarea s-a păstrat.", flush=True)
        png = adb("exec-out", "screencap", "-p")
        require(png.startswith(b"\x89PNG\r\n\x1a\n"), "Captură PNG invalidă.")
        with (out / f"tab-{step:02d}.png").open("xb") as file:
            file.write(png)
        index = keyboard_focus(shell("dumpsys", "activity", ENTRY))
        label = "container" if index is None else ORDER[index][1]
        print(f"tab-{step:02d} TalkBack activ, focus tastatură — {label}", flush=True)
        if index is None and not expected and step < 3:
            continue
        # Both legal links share one LinkMovementMethod TextView.
        if index is not None and index == expected - 1 and ORDER[index][0] == "TextView":
            continue
        require(index == expected, "Ordine Tab incorectă. Așteptat — " + ORDER[expected][1])
        expected += 1
        if expected == len(ORDER):
            print("PASS Tab până la Conectează-te, fără activarea comenzilor.", flush=True)
            return
    raise RuntimeError("Tab nu a ajuns la ultima acțiune.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path)
    out = parser.parse_args().output or Path(tempfile.mkdtemp(prefix="sarbato-m003-access-"))
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.glob("tab-*.png")) and not (out / "labels.json").exists(), "Director deja folosit.")
    print(out, flush=True)
    require(adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD greșit.")
    apk = re.search(r"^package:(/data/app/[\w./=+~-]+/base\.apk)$", shell("pm", "path", PKG), re.M)
    require(apk, "Lipsește localQa.")
    digest = shell("sha256sum", apk[1])[:64]
    require(re.fullmatch("[0-9a-f]{64}", digest), "Nu pot identifica APK-ul instalat.")
    print(f"{SERIAL} Sarbato {PKG} SHA-256 {digest}", flush=True)
    original = save_settings()
    try:
        configure()
        labels = check_labels(open_form())
        with (out / "labels.json").open("x", encoding="utf-8") as file:
            json.dump(labels, file, ensure_ascii=False, indent=2)
        trace(out)
    finally:
        restore(original)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, OSError, KeyboardInterrupt) as error:
        sys.exit(f"FAIL — {error or 'test întrerupt'}")
