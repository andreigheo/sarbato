#!/usr/bin/env python3
"""M003 gol pe AVD Sarbato. Directorul de ieșire primește PNG-uri și măsurători JSON."""
import argparse
import json
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
import time
from xml.etree import ElementTree

SERIAL = "emulator-5580"
PKG = "ro.sarbato.mobile.localqa"
CUTOUT = "com.android.internal.display.cutout.emulation.tall"
PROFILES = {
    "compact": ("640x1136", "320", "1.5", "yes", False),
    "tall": ("720x1560", "320", "1.0", "no", True),
    "landscape": ("1136x640", "320", "2.0", "yes", False),
}
SIGNUP, LOGIN, INVITE = "Creează un cont", "Conectează-te", "Am o invitație"
SUBMIT = "Creează contul"
CONSENT = "Accept termenii și politica de confidențialitate"
TARGETS = {
    "Înapoi": "ImageButton", "Organizez un eveniment": "Button",
    "Prenume": "EditText", "Nume": "EditText", "Email": "EditText",
    "Parolă": "EditText", "Confirmă parola": "EditText",
    "Arată parola": "ImageButton", "Arată confirmarea parolei": "ImageButton",
    CONSENT: "CheckBox", SUBMIT: "Button", LOGIN: "Button",
}
MIN_PX = 96  # 48 dp at 320 dpi


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def adb(*args):
    return subprocess.check_output(["adb", "-s", SERIAL, *args], timeout=30,
                                   stderr=subprocess.DEVNULL)


def shell(*args):
    return adb("shell", *args).decode("utf-8", "replace").strip()


def display():
    def wm(key):
        values = re.findall(r"(?:Physical|Override) " + key + r": ([0-9x]+)", shell("wm", key))
        require(values, f"Nu pot citi wm {key}.")
        return values[-1]

    overlays = shell("cmd", "overlay", "list")
    require("[ ] " + CUTOUT in overlays or "[x] " + CUTOUT in overlays, "Lipsește decupajul tall.")
    active = re.findall(r"^\s*\[x\] (com\.android\.internal\.display\.cutout\.emulation\.\S+)",
                        overlays, re.M)
    require(not active or active == [CUTOUT], "Alt decupaj activ.")
    require(float(shell("settings", "get", "global", "animator_duration_scale")) == 0,
            "Animatorul trebuie să rămână la zero.")
    return (wm("size"), wm("density"), shell("settings", "get", "system", "font_scale"),
            shell("cmd", "uimode", "night").split()[-1], CUTOUT in active)


def configure(profile):
    size, density, font, night, tall = profile
    commands = [
        ("cmd", "overlay", "enable" if tall else "disable", CUTOUT),
        ("wm", "size", size), ("wm", "density", density),
        ("settings", "put", "system", "font_scale", font),
        ("cmd", "uimode", "night", night),
    ]
    # Attempt every restoration even if an earlier ADB command failed.
    failures = []
    for command in commands:
        try:
            shell(*command)
        except (OSError, subprocess.SubprocessError):
            failures.append(" ".join(command[:2]))
    time.sleep(2)
    require(not failures, "Comenzi eșuate — " + ", ".join(failures))
    require(display() == profile, f"Configurație neconfirmată — {profile}")


def snapshot():
    # Keep raw UI data in memory only. Reopen stdout through a pipe for FileWriter.
    for _ in range(3):
        data = adb("exec-out", "uiautomator dump /dev/stdout | cat")
        xml = re.search(rb"<hierarchy\b.*?</hierarchy>", data, re.S)
        if xml:
            nodes = [n.attrib for n in ElementTree.fromstring(xml[0]).iter("node")
                     if n.get("package") == PKG]
            if nodes:
                return nodes
        time.sleep(.4)
    raise RuntimeError("Arbore localQa indisponibil.")


def find(nodes, kind, label=None):
    return next((n for n in nodes if n["class"] == "android.widget." + kind and
                 (label is None or label in (n["text"].strip(), n["content-desc"].strip()))), None)


def bounds(node):
    return tuple(map(int, re.findall(r"-?\d+", node["bounds"])))


def reachable(node, viewport):
    if not node or node["enabled"] != "true" or node["clickable"] != "true":
        return False
    x, y, r, b = bounds(node)
    left, top, right, bottom = viewport
    return (left <= x < r <= right and top <= y < b <= bottom
            and min(r - x, b - y) >= MIN_PX)


def welcome():
    for _ in range(3):
        nodes = snapshot()
        scroll = find(nodes, "ScrollView")
        if scroll and all(reachable(find(nodes, "Button", label), bounds(scroll))
                          for label in (SIGNUP, LOGIN, INVITE)):
            return nodes
    raise RuntimeError("Acțiunile din M002 nu sunt accesibile.")


def tap_button(nodes, label):
    require(label in (SIGNUP, LOGIN), "Acțiune nepermisă.")
    button = find(nodes, "Button", label)
    require(reachable(button, bounds(find(nodes, "ScrollView"))), f"Inaccesibil — {label}")
    x, y, r, b = bounds(button)
    shell("input", "tap", str((x + r) // 2), str((y + b) // 2))
    time.sleep(.7)


def measure(nodes, width, height):
    scroll = find(nodes, "ScrollView")
    require(scroll, "Formular fără ScrollView.")
    viewport = bounds(scroll)
    left, top, right, bottom = viewport
    require(0 <= left < right <= width and 0 <= top < bottom <= height, "Viewport invalid.")
    for node in nodes:
        if node["class"] == "android.widget.EditText":
            require(not node["text"], "Formular completat. Captură refuzată.")
        if node["class"] == "android.widget.CheckBox":
            require(node["checked"] == "false", "Acord bifat. Captură refuzată.")
    controls = {}
    for label, kind in TARGETS.items():
        node = find(nodes, kind, label)
        if node:
            controls[label] = {"bounds": bounds(node), "reachable": reachable(node, viewport)}
    # At 200% in landscape, only the shared Email / Parolă fields can be
    # on screen between two scroll steps. Verify M003 by its title at entry
    # and its submit and login buttons at the end of the same scroll.
    require(controls and not find(nodes, "TextView", "Bine ai revenit"),
            "Nu pot identifica formularul în timpul derulării.")
    prefix = find(nodes, "TextView", "Ai cont?")
    return {"viewport": viewport, "controls": controls, "Ai cont?": bounds(prefix) if prefix else None}


def capture(path, width, height):
    data = adb("exec-out", "screencap", "-p")
    require(data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", data[16:24]) == (width, height),
            "Captură PNG invalidă sau rezoluție greșită.")
    with path.open("xb") as file:
        file.write(data)


def test_layout(out, name, profile, digest):
    size, density, font, night, tall = profile
    width, height = map(int, size.split("x"))
    print(f"M003 {name} {size} {density} dpi font={font} night={night} tall={tall}", flush=True)
    wide = width > height
    configure(PROFILES["compact"] if wide else profile)
    launch = shell("am", "start", "-S", "-W", "-n", PKG + "/ro.sarbato.mobile.LaunchActivity")
    require("Status: ok" in launch, "Lansarea localQa a eșuat.")
    time.sleep(2)
    tap_button(welcome(), SIGNUP)
    if wide:
        configure(profile)
    frames = []
    reached = set()
    previous = None
    for step in range(20 if wide else 9):
        nodes = snapshot()
        frame = measure(nodes, width, height)
        left, top, right, bottom = frame["viewport"]
        if not step:
            require(find(nodes, "TextView", SIGNUP), "Lipsește titlul M003.")
            require(not tall or top > 0, "Formularul nu rezervă spațiu pentru decupaj.")
        at_end = frame == previous
        suffix = "bottom" if at_end else f"{step:02d}"
        path = out / f"{name}-{suffix}.png"
        capture(path, width, height)
        frames.append({"png": path.name, **frame})
        reached.update(k for k, v in frame["controls"].items() if v["reachable"])
        if at_end:
            break
        previous = frame
        # Slow, overlapping sweeps along the margin, never on a form action.
        x = str(left + (right - left) // 32)
        margin = (bottom - top) // 4
        shell("input", "swipe", x, str(bottom - margin), x, str(top + margin), "850")
        time.sleep(.7)

    report = {"apk_sha256": digest, "profile": name, "size": size, "dpi": density,
              "font_scale": font, "night": night, "tall": tall, "min_px": MIN_PX,
              "frames": frames, "missing": sorted(TARGETS.keys() - reached)}
    with (out / f"{name}.json").open("x", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)
    require(at_end, "Derularea nu s-a stabilizat.")
    require(not report["missing"], "Ținte absente sau sub 48 dp — " + ", ".join(report["missing"]))
    controls = frame["controls"]
    require(frame["Ai cont?"] and all(controls.get(k, {}).get("reachable") for k in (SUBMIT, LOGIN)),
            "Finalul formularului este incomplet.")
    require(controls[SUBMIT]["bounds"][3] <= controls[LOGIN]["bounds"][1],
            "Acțiunile de creare și conectare se suprapun.")
    print(f"PASS {name} — {len(reached)} ținte ≥48 dp, {step} gesturi, final stabil", flush=True)
    tap_button(nodes, LOGIN)
    login = snapshot()
    require(find(login, "TextView", "Bine ai revenit"),
            "Lipsește titlul M018 după apăsare.")
    if wide:
        capture(out / "landscape-login.png", width, height)
        for swipe in range(4):
            if reachable(find(login, "EditText", "Email"), bounds(find(login, "ScrollView"))):
                break
            shell("input", "swipe", "55", "490", "55", "150", "800")
            time.sleep(.8)
            login = snapshot()
            capture(out / f"landscape-login-{swipe}.png", width, height)
    require(reachable(find(login, "EditText", "Email"), bounds(find(login, "ScrollView"))),
            "Câmpul Email din M018 nu a fost găsit integral.")
    if wide:
        configure(PROFILES["compact"])
    shell("input", "keyevent", "KEYCODE_BACK")
    time.sleep(.7)
    welcome()
    print(f"PASS {name} — Ai cont? Conectează-te → M018 → Înapoi → M002", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--profile", choices=PROFILES)
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.glob("compact*")) and not any(out.glob("tall*")), "Folosește un director nou.")
    require(adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD greșit.")
    apk = re.search(r"^package:(/data/app/[\w./=+~-]+/base\.apk)$", shell("pm", "path", PKG), re.M)
    require(apk, "Lipsește APK-ul localQa instalat.")
    digest = shell("sha256sum", apk[1])[:64]
    require(re.fullmatch("[0-9a-f]{64}", digest), "Nu pot identifica APK-ul instalat.")
    print(f"{SERIAL} Sarbato {PKG} SHA-256 {digest}", flush=True)
    original = display()
    require(original[:4] == ("500x1055", "200", "1.0", "no"), "Configurație inițială greșită.")
    failed = []
    try:
        for name, profile in PROFILES.items():
            if args.profile and args.profile != name:
                continue
            try:
                test_layout(out, name, profile, digest)
            except RuntimeError as error:
                failed.append(name)
                print(f"FAIL {name} — {error}", file=sys.stderr, flush=True)
    finally:
        configure(original)
        print(f"PASS Configurație restaurată — {original}, animator 0", flush=True)
    require(not failed, "Configurații eșuate — " + ", ".join(failed))


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, OSError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        sys.exit(f"FAIL — {error or 'test întrerupt'}")
