"""Test registration against local NestJS and local Mailpit. No production account."""
import json
import hashlib
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from xml.etree import ElementTree as ET

PKG = "ro.sarbato.mobile.localqa"
SERIAL = "emulator-5580"
EMAIL = "mobile" + secrets.token_hex(5) + "@example.test"
PASSWORD = "Test9" + secrets.token_hex(8)
VERIFY_TITLE = "Verifică emailul"
VERIFY_CODE = "Cod de verificare, 6 cifre"
VERIFY_CONFIRM = "Confirmă emailul"
VERIFY_RESEND = "Retrimite emailul"
VERIFY_CHANGE = "Schimbă adresa"
REOPEN = "Confirmă adresa de email"
CONFIRMED = "Email confirmat. Te poți conecta."


class VerificationError(Exception):
    """Only fixed, non-sensitive failure messages."""


def adb(*args):
    return subprocess.check_output(["adb", "-s", SERIAL, *args], timeout=60)


def shell(*args):
    return adb("shell", *args)


def tap(x, y):
    shell("input", "tap", str(x), str(y))


def type_at(x, y, value):
    if not re.fullmatch(r"[a-zA-Z0-9.@]+", value):
        raise ValueError("Format de test invalid")
    tap(x, y)
    time.sleep(.25)
    subprocess.run(["adb", "-s", SERIAL, "shell", "-T", "sh"], timeout=15, check=True,
                   input=f"input text {value}\n".encode(), stderr=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL)
    if b"mInputShown=true" in shell("dumpsys", "input_method"):
        shell("input", "keyevent", "KEYCODE_BACK")
    time.sleep(.28)


def snapshot():
    for _ in range(3):
        data = adb("exec-out", "uiautomator dump /dev/stdout | cat")
        tree = re.search(rb"<hierarchy\b.*?</hierarchy>", data, re.S)
        if tree:
            return list(ET.fromstring(tree[0]).iter("node"))
        time.sleep(.3)
    raise RuntimeError("Arbore Android indisponibil.")


def expect(label, click=False):
    for _ in range(3):
        nodes = snapshot()
        for node in nodes:
            if node.get("package") == PKG and node.get("text", "").casefold() == label.casefold():
                if click:
                    if node.get("enabled") != "true":
                        continue
                    x, y, r, b = map(int, re.findall(r"\d+", node.get("bounds")))
                    tap((x + r) // 2, (y + b) // 2)
                print("PASS", label, flush=True)
                return nodes
        time.sleep(1)
    raise RuntimeError("Missing " + label)


def mail(path):
    # No system proxy, redirects or external links from mail bodies.
    opener = urllib.request.OpenerDirector()
    opener.add_handler(urllib.request.HTTPHandler())
    with opener.open("http://127.0.0.1:8025/api/v1/" + path, timeout=5) as response:
        if response.status != 200:
            raise VerificationError("Mailpit local nu a răspuns cu HTTP 200.")
        return json.load(response)


def delivery_ids():
    results = mail("search?" + urllib.parse.urlencode({"query": "to:" + EMAIL}))
    return {item["ID"] for item in results["messages"]
            if "Confirmă adresa de email" in item["Subject"]
            and any(person["Address"] == EMAIL for person in item["To"])}


def verify_mail(exclude=()):
    for _ in range(20):
        new = delivery_ids().difference(exclude)
        if len(new) > 1:
            raise VerificationError("Mai multe mesaje noi de confirmare.")
        if new:
            body = mail("message/" + urllib.parse.quote(new.pop(), safe=""))["Text"]
            match = re.search(r"Codul tău este ([0-9]{6})\b", body)
            if match:
                return match[1]
            raise VerificationError("Mesajul de confirmare nu conține codul așteptat.")
        time.sleep(1)
    raise VerificationError("Lipsește mesajul de confirmare în Mailpit local.")


def verification(nodes):
    """Check the fullscreen M006 for this identity, including disabled controls."""
    nodes = [n for n in nodes if n.get("package") == PKG]
    texts = {n.get("text", "") for n in nodes if n.get("class") == "android.widget.TextView"}
    fields = [n for n in nodes if n.get("class") == "android.widget.EditText"]
    if VERIFY_TITLE not in texts or not any(EMAIL in text for text in texts):
        raise VerificationError("Titlul sau adresa din M006 nu corespunde.")
    if (len(fields) != 1 or fields[0].get("content-desc") != VERIFY_CODE
            or fields[0].get("enabled") != "true"):
        raise VerificationError("Editorul codului M006 lipsește sau este inaccesibil.")
    buttons = {n.get("text"): n for n in nodes if n.get("class") == "android.widget.Button"}
    editing = bool(fields[0].get("text"))
    if VERIFY_CONFIRM not in buttons or (VERIFY_CHANGE in buttons) == editing:
        raise VerificationError("Acțiuni incorecte pentru starea editorului de verificare.")
    if editing and not any("Introdu codul primit la" in text for text in texts):
        raise VerificationError("Lipsește instrucțiunea M007.")
    resend = [(n, match) for text, n in buttons.items()
              if (match := re.fullmatch(r"Retrimite în ([1-9][0-9]?) s", text or ""))
              or text == VERIFY_RESEND]
    if len(resend) != 1:
        raise VerificationError("Acțiunea de retrimitere M006 este absentă sau ambiguă.")
    button, timer = resend[0]
    remaining = int(timer[1]) if timer else 0
    if remaining > 60 or button.get("enabled") != ("false" if remaining else "true"):
        raise VerificationError("Starea butonului de retrimitere nu corespunde timpului rămas.")
    return fields[0], button, remaining


def confirm_email(nodes, code):
    entry, _, _ = verification(nodes)
    if entry.get("text") or not re.fullmatch(r"[0-9]{6}", code):
        raise VerificationError("Editorul trebuie să fie gol și codul de șase cifre.")
    x, y, r, b = map(int, re.findall(r"-?\d+", entry.get("bounds", "")))
    if not (0 <= x < r <= 500 and 0 <= y < b <= 1055):
        raise VerificationError("Editorul codului este în afara ecranului.")
    type_at((x + r) // 2, (y + b) // 2, code)
    # Re-read the enabled action after input and any IME-induced layout change.
    expect(VERIFY_CONFIRM, True)


def confirmed_form(nodes):
    """A verified address leads to a prefilled login form, never a password or session."""
    app = [n for n in nodes if n.get("package") == PKG]
    fields = [n for n in app if n.get("class") == "android.widget.EditText"]
    if (len(fields) != 2 or fields[0].get("text") != EMAIL or fields[1].get("text")
            or fields[1].get("password") != "true" or not any(n.get("text") == CONFIRMED for n in app)):
        raise VerificationError("Emailul confirmat, mesajul sau starea parolei nu corespunde.")
    return fields


def fill_registration():
    expect("Creează un cont", True)
    time.sleep(1)

    def target(kind, label):
        matches = [node for node in snapshot() if node.get("package") == PKG
                   and node.get("class") == "android.widget." + kind and node.get("content-desc") == label]
        if len(matches) != 1 or matches[0].get("enabled") != "true" or matches[0].get("clickable") != "true":
            raise VerificationError("Control de înregistrare indisponibil.")
        node = matches[0]
        x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds", "")))
        return node, ((x + right) // 2, (y + bottom) // 2)

    for label, value in (("Prenume", "Test"), ("Nume", "Mobil"), ("Email", EMAIL),
                         ("Parolă", PASSWORD), ("Confirmă parola", PASSWORD)):
        field, point = target("EditText", label)
        if field.get("text") or (label in ("Parolă", "Confirmă parola") and field.get("password") != "true"):
            raise VerificationError("Câmp de înregistrare completat sau parolă nemascată.")
        type_at(*point, value)
    consent, point = target("CheckBox", "Accept termenii și politica de confidențialitate")
    if consent.get("checked") != "false":
        raise VerificationError("Acordul era deja bifat.")
    tap(*point)


def delivery_count():
    return len(delivery_ids())


def run():
    assert adb("emu", "avd", "name").splitlines()[0] == b"Sarbato"
    assert b"500x1055" in shell("wm", "size") and b"200" in shell("wm", "density")
    apk = "mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk"
    print("APK SHA-256", hashlib.sha256(Path(apk).read_bytes()).hexdigest(), flush=True)
    assert b"tcp:4000" not in adb("reverse", "--list")
    assert b"Success" in adb("install", "-r", apk)
    adb("reverse", "--no-rebind", "tcp:4000", "tcp:4000")
    try:
        start = ("am", "start", "-S", "-W", "-n", PKG + "/ro.sarbato.mobile.LaunchActivity")
        shell(*start)
        time.sleep(2)
        fill_registration()
        shell("input tap 250 878; input tap 250 878")
        time.sleep(2)
        confirm_email(expect(VERIFY_TITLE), verify_mail())
        time.sleep(2)
        fields = confirmed_form(expect(CONFIRMED))
        x, y, r, b = map(int, re.findall(r"\d+", fields[1].get("bounds")))
        type_at((x + r) // 2, (y + b) // 2, PASSWORD)
        expect("Conectează-te", True)
        time.sleep(2)
        expect("Evenimentele mele")
        shell(*start)
        time.sleep(2)
        expect("Conectează-te", True)
        time.sleep(2)
        expect("Evenimentele mele")
        expect("Deconectare", True)
        time.sleep(2)
        expect("Am o invitație")
        assert delivery_count() == 1, "Expected exactly one verification email"
        print("PASS one verification email after double tap", flush=True)
        fill_registration()
        tap(250, 878)
        time.sleep(2)
        _, _, before_back = verification(expect(VERIFY_TITLE))
        shell("input", "keyevent", "KEYCODE_BACK")
        time.sleep(1)
        expect(REOPEN, True)
        _, _, after_back = verification(expect(VERIFY_TITLE))
        if not 0 < after_back < before_back:
            raise VerificationError("Pauza de retrimitere nu a continuat după redeschiderea M006.")
        shell(*start)
        time.sleep(2)
        expect("Conectează-te", True)
        expect("Bine ai revenit")
        assert delivery_count() == 1, "Duplicate registration generated another email"
        print("PASS duplicate address — neutral confirmation, no new email or session", flush=True)
        from registration_readback import verify_new_account
        verify_new_account(EMAIL, PASSWORD)
    finally:
        adb("reverse", "--remove", "tcp:4000")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except VerificationError as error:
        sys.exit(f"FAIL M006 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL localQa — test întrerupt sau infrastructură locală indisponibilă.")
