"""Install the exact candidate on an isolated emulator and exercise native controls."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import time
from xml.etree import ElementTree

PACKAGE = "ro.sarbato.mobile.debug"
WELCOME = ("Creează un cont", "Conectează-te", "Am o invitație")


def parse_screen(xml):
    root = ElementTree.fromstring(xml)
    return [node.attrib for node in root.iter("node")
            if node.get("package") == PACKAGE and node.get("enabled") == "true"]


def find(nodes, label, clickable=False):
    for node in nodes:
        if clickable and node.get("clickable") != "true":
            continue
        if label in (node.get("text"), node.get("content-desc")):
            return node
    return None


def require_welcome(nodes):
    missing = [label for label in WELCOME if not find(nodes, label, True)]
    if missing:
        raise SystemExit("FAIL — Lansarea nu oferă acțiunile " + ", ".join(missing))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--serial", default="emulator-5580")
    parser.add_argument("--apk", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check-xml", type=Path)
    parser.add_argument("--inspect-bottom", action="store_true")
    args = parser.parse_args()
    if args.check_xml:
        require_welcome(parse_screen(args.check_xml.read_bytes()))
        return
    if not args.apk or not args.output or not args.serial.startswith("emulator-"):
        parser.error("Provide --apk, --output and a dedicated emulator serial")

    def adb(*command):
        return subprocess.check_output(["adb", "-s", args.serial, *command], timeout=60)

    if adb("emu", "avd", "name").splitlines()[0] != b"Sarbato":
        raise SystemExit("Use the dedicated Sarbato AVD")
    args.output.mkdir(parents=True, exist_ok=True)

    def capture(name):
        png = adb("exec-out", "screencap", "-p")
        if not png.startswith(b"\x89PNG"):
            raise SystemExit("Invalid screenshot")
        (args.output / (name + ".png")).write_bytes(png)

    def screen(name=None):
        remote = "/sdcard/sarbato-smoke.xml"
        adb("shell", "rm", "-f", remote)
        adb("shell", "uiautomator", "dump", remote)
        xml = adb("exec-out", "cat", remote)
        if name:
            (args.output / (name + ".xml")).write_bytes(xml)
        return parse_screen(xml)

    def swipe_up(nodes):
        scroll = next((node for node in nodes if node.get("scrollable") == "true"), None)
        if not scroll:
            raise SystemExit("FAIL — Nu se poate derula la control")
        left, top, right, bottom = map(int, re.findall(r"-?\d+", scroll["bounds"]))
        x = str((left + right) // 2)
        margin = (bottom - top) // 6
        adb("shell", "input", "swipe", x, str(bottom - margin), x, str(top + margin), "350")
        time.sleep(1)

    def has_field(nodes, field):
        return find(nodes, field) and any(n.get("class") == "android.widget.EditText" for n in nodes)

    def tap(nodes, label):
        node = find(nodes, label, True)
        if node is None:
            raise SystemExit("FAIL — Acțiune indisponibilă " + label)
        x1, y1, x2, y2 = map(int, re.findall(r"-?\d+", node["bounds"]))
        adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
        time.sleep(0.5)

    print("APK SHA-256", hashlib.sha256(args.apk.read_bytes()).hexdigest(), flush=True)
    if b"Success" not in adb("install", "-r", str(args.apk)):
        raise SystemExit("Installation failed")
    start = adb("shell", "am", "start", "-S", "-W", "-n",
                PACKAGE + "/ro.sarbato.mobile.LaunchActivity")
    if b"Status: ok" not in start:
        raise SystemExit("Cold start failed")
    time.sleep(3)
    capture("start")
    nodes = screen("start")
    density = int(re.findall(rb"density: (\d+)", adb("shell", "wm", "density"))[-1])
    target = round(48 * density / 160)

    def complete_controls(nodes):
        for label in WELCOME:
            node = find(nodes, label, True)
            if not node:
                return False
            left, top, right, bottom = map(int, re.findall(r"-?\d+", node["bounds"]))
            if min(right - left, bottom - top) < target:
                return False
        return True

    if not complete_controls(nodes):
        swipe_up(nodes)
        nodes = screen("scrolled")
        capture("scrolled")
    require_welcome(nodes)
    if not complete_controls(nodes):
        raise SystemExit("FAIL — Țintă de atingere sub 48 dp")

    for name, label, field in [
        ("signup", WELCOME[0], "Prenume"),
        ("login", WELCOME[1], "Email"),
        ("invitation", WELCOME[2], "Linkul invitației"),
    ]:
        tap(nodes, label)
        detail = screen()
        capture(name)
        if not has_field(detail, field):
            swipe_up(detail)
            detail = screen()
            capture(name + "-scrolled")
        if not has_field(detail, field):
            raise SystemExit("FAIL — Formular inaccesibil " + name)
        if args.inspect_bottom:
            end = {"signup": ("Creează contul", "Conectează-te"),
                   "login": ("Primește un link pe email", "Creează un cont"),
                   "invitation": ("Deschide invitația", "Pentru a confirma prezența nu ai nevoie de cont.")}[name]
            def at_end():
                for label in end:
                    node = find(detail, label)
                    if node is None:
                        return False
                    x, y, r, b = map(int, re.findall(r"-?\d+", node["bounds"]))
                    if b <= y or (node.get("clickable") == "true" and min(b-y, r-x) < target):
                        return False
                return True
            for attempt in range(3):
                if at_end():
                    break
                swipe_up(detail)
                detail = screen()
            capture(name + "-bottom")
            if not at_end():
                raise SystemExit("FAIL — Final inaccesibil sau comandă tăiată " + name)
            print("PASS", name, "→ final de formular", flush=True)
        adb("shell", "input", "keyevent", "KEYCODE_BACK")
        time.sleep(0.5)
        nodes = screen("back-" + name)
        require_welcome(nodes)
        if not complete_controls(nodes):
            raise SystemExit("FAIL — La întoarcere acțiunile nu sunt complet vizibile")
        print("PASS", name, "→ înapoi", flush=True)


if __name__ == "__main__":
    main()
