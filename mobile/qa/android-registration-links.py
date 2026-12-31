#!/usr/bin/env python3
"""M003 offline. Verifică intenturile celor două linkuri fără a descărca paginile."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from xml.etree import ElementTree

SERIAL = "emulator-5580"
PKG = "ro.sarbato.mobile.localqa"
ENTRY = PKG + "/ro.sarbato.mobile.EntryActivity"
SIGNUP = "Creează un cont"
NOTICE = "Accept termenii și politica de confidențialitate."
VIEW = "android.intent.action.VIEW"
EVENTS = ("wm_create_activity", "wm_new_intent", "am_create_activity", "am_new_intent")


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


def offline():
    # Read-only checks. Never toggle radios, change routing or probe a URL.
    for key in ("wifi_on", "mobile_data"):
        require(shell("settings", "get", "global", key) == "0", f"{key} trebuie să fie oprit.")
    state = shell("dumpsys", "connectivity")
    require(re.search(r"^\s*Active default network:\s*(none|null|-1)\s*$", state, re.M | re.I),
            "Nu se poate confirma lipsa rețelei implicite. Test oprit.")


def preflight():
    require(adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD greșit.")
    for key, value in (("size", "500x1055"), ("density", "200")):
        require(shell("wm", key).split()[-1:] == [value], f"Este necesar wm {key} {value}.")
    require(float(shell("settings", "get", "system", "font_scale")) == 1
            and float(shell("settings", "get", "global", "animator_duration_scale")) == 0
            and shell("cmd", "uimode", "night").split()[-1:] == ["no"],
            "Este necesar font 1.0, animator 0 și night no.")
    offline()
    apk = re.search(r"^package:(/data/app/[\w./=+~-]+/base\.apk)$", shell("pm", "path", PKG), re.M)
    require(apk, "Lipsește localQa.")
    digest = shell("sha256sum", apk[1])[:64]
    require(re.fullmatch("[0-9a-f]{64}", digest), "Nu pot identifica APK-ul instalat.")
    print(f"{SERIAL} Sarbato {PKG} offline 500×1055 200 dpi SHA-256 {digest}", flush=True)
    return digest


def tree():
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


def control(nodes, kind, label):
    matches = [n for n in nodes if n["class"] == "android.widget." + kind and
               label in (n["text"], n["content-desc"]) and n["enabled"] == "true"]
    require(len(matches) == 1, f"Control absent sau ambiguu — {label}")
    return matches[0]


def bounds(node):
    x, y, r, b = map(int, re.findall(r"-?\d+", node["bounds"]))
    # Only each ClickableSpan is actionable. The TextView as a whole
    # does not have an accessibility ACTION_CLICK. Verify both intents below.
    spans = node["class"] == "android.widget.TextView" and node["text"] == NOTICE
    require((spans or node["clickable"] == "true") and 0 <= x < r <= 500 and 0 <= y < b <= 1055,
            "Control inaccesibil.")
    return x, y, r, b


def foreground():
    match = re.search(r"mCurrentFocus=Window\{[^}\n]*?\s([\w.]+/[\w.$]+)", shell("dumpsys", "window"))
    return match[1] if match else None


def wait_window(external):
    for _ in range(20):
        component = foreground()
        if component and external and not component.startswith(PKG + "/"):
            return component
        if not external and component == ENTRY:
            return component
        time.sleep(.25)
    raise RuntimeError("Fereastra externă nu s-a deschis." if external else "M003 nu a revenit.")


def empty_form(path):
    wait_window(False)
    nodes = tree()
    control(nodes, "TextView", SIGNUP)
    control(nodes, "Button", "Organizez un eveniment")
    control(nodes, "Button", "Creează contul")
    for label in ("Prenume", "Nume", "Email", "Parolă", "Confirmă parola"):
        require(not control(nodes, "EditText", label)["text"], "Formularul nu este gol.")
    check = control(nodes, "CheckBox", NOTICE[:-1])
    require(check["checked"] == "false", "Acordul a fost bifat.")
    rect = bounds(control(nodes, "TextView", NOTICE))
    require(rect[0] >= bounds(check)[2] and 360 <= rect[2] - rect[0] <= 410
            and 40 <= rect[3] - rect[1] <= 70, "Geometrie neașteptată pentru acordul pe două rânduri.")
    png = adb("exec-out", "screencap", "-p")
    require(png.startswith(b"\x89PNG\r\n\x1a\n"), "Captură PNG invalidă.")
    with path.open("xb") as file:
        file.write(png)
    return rect


def events():
    # Retain timestamps and compare snapshots instead of clearing any Android log.
    lines = shell("logcat", "-b", "events", "-d", "-v", "epoch", "-t", "500",
                  *(tag + ":I" for tag in EVENTS), "'*:S'").splitlines()
    result = {}
    for line in lines:
        match = re.search(r"\b((?:wm|am)_(?:create_activity|new_intent))\s*:\s*\[(.*)\]", line)
        if match:
            # user, activity token, task, component, action, MIME type, URI, flags
            parts = match[2].split(",", 6)
            if len(parts) == 7 and parts[4] == VIEW and not parts[3].startswith(PKG + "/"):
                result[line] = (match[1], parts[3], parts[6].rsplit(",", 1)[0])
    return result


def records():
    # A browser can redirect to a welcome screen. Match Sarbato's original
    # ActivityRecord, never a URL from a browser widget or the current tab.
    dump = shell("dumpsys", "activity", "activities")
    result = {}
    for block in re.split(r"(?m)^\s*\* Hist\s*#\d+:\s*", dump)[1:]:
        record = re.match(r"ActivityRecord\{(\w+)\s+u\d+\s+([\w.]+/[\w.$]+)", block)
        if not record or record[2].startswith(PKG + "/"):
            continue
        if not re.search(r"\blaunchedFromPackage=" + re.escape(PKG) + r"(?=\s|$)", block):
            continue
        intent = re.search(r"(?m)^\s*Intent\s*\{[^}\n]*\bact=android\.intent\.action\.VIEW\s+"
                           r"[^}\n]*\bdat=([^\s}]+)", block)
        if intent:
            result[record[1]] = ("ActivityRecord", record[2], intent[1])
    return result


def evidence(previous, expected, external):
    old_events, old_records = previous
    handler = external.split("/")[0] + "/"
    for _ in range(4):
        # ActivityRecord identifies the caller. For an existing browser task
        # Android can deliver only a new-intent event, without a new record.
        candidates = [v for k, v in records().items() if k not in old_records]
        for key, event in events().items():
            if key not in old_events and event[1].startswith(handler):
                candidates.append(event)
                break
        for source, component, url in candidates:
            if url == expected:
                return {"source": source, "component": component, "action": VIEW, "url": url}
        time.sleep(.3)
    raise RuntimeError(f"Nu există un intent VIEW extern nou cu URL-ul exact {expected}.")


def run(out):
    digest = preflight()
    launch = shell("am", "start", "-W", "-f", "0x10008000", "-n", PKG + "/ro.sarbato.mobile.LaunchActivity")
    require("Status: ok" in launch, "Lansarea localQa a eșuat.")
    time.sleep(2)
    welcome = tree()
    control(welcome, "Button", "Am o invitație")
    x, y, r, b = bounds(control(welcome, "Button", SIGNUP))
    shell("input", "tap", str((x + r) // 2), str((y + b) // 2))
    rect = empty_form(out / "m003-empty.png")
    results = []
    for label, page in (("termenii", "terms"), ("politica de confidențialitate", "privacy")):
        # ClickableSpan has no separate UI node. Hit "termenii" on the first
        # line and "confidențialitate" on the second, relative to the live TextView.
        left, top, right, bottom = rect
        x = left + (right - left) * (31 if page == "terms" else 22) // 100
        y = top + (bottom - top) * (1 if page == "terms" else 3) // 4
        expected = "https://sarbato.space/" + page
        previous = events(), records()
        require(foreground() == ENTRY, "M003 nu mai este activ.")
        offline()
        shell("input", "tap", str(x), str(y))
        external = wait_window(True)
        try:
            proof = evidence(previous, expected, external)
        finally:
            if foreground() != ENTRY:
                shell("input", "keyevent", "KEYCODE_BACK")
            rect = empty_form(out / f"back-{page}.png")
        offline()
        results.append({"label": label, "tap": [x, y], "window": external, **proof, "back": "M003"})
        print(f"PASS {label} → {VIEW} {proof['url']} ({proof['source']}) → M003 gol", flush=True)
    with (out / "intents.json").open("x", encoding="utf-8") as file:
        json.dump({"apk_sha256": digest, "links": results}, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path)
    folder = parser.parse_args().output or Path(tempfile.mkdtemp(prefix="sarbato-m003-links-"))
    try:
        folder.mkdir(parents=True, exist_ok=True)
        print(folder, flush=True)
        run(folder)
    except (RuntimeError, ValueError, OSError, KeyboardInterrupt) as error:
        sys.exit(f"FAIL — {error or 'test întrerupt'}")
