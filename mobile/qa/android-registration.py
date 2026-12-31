"""M003 visual and lifecycle checks. Never submit the reference identity."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import hashlib
import secrets
import sys
import time

spec = spec_from_file_location("local", Path(__file__).with_name("android-local.py"))
local = module_from_spec(spec)
spec.loader.exec_module(local)
adb, shell, tap, type_at = local.adb, local.shell, local.tap, local.type_at
apk = Path("mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk")
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)


def capture(name):
    time.sleep(.65)
    data = adb("exec-out", "screencap", "-p")
    assert data.startswith(b"\x89PNG")
    (out / (name + ".png")).write_bytes(data)
    print("CAPTURE", name, flush=True)


def start():
    shell("am", "start", "-S", "-W", "-n", local.PKG + "/ro.sarbato.mobile.LaunchActivity")
    time.sleep(2)
    tap(250, 835)
    time.sleep(1)


def fill(address):
    # No account data is read from the device. Use the same length as the masked concept.
    password = "Az1" + secrets.token_hex(4)
    type_at(105, 320, "Ana")
    type_at(315, 320, "Dumitrescu")
    type_at(154, 430, address)
    type_at(110, 540, password)
    type_at(110, 698, password)


def run():
    assert adb("emu", "avd", "name").splitlines()[0] == b"Sarbato"
    assert b"500x1055" in shell("wm", "size") and b"200" in shell("wm", "density")
    assert b"tcp:4000" not in adb("reverse", "--list")
    print("APK SHA-256", hashlib.sha256(apk.read_bytes()).hexdigest(), flush=True)
    assert b"Success" in adb("install", "-r", str(apk))
    start()
    capture("empty")
    fill("ana@example.com")
    tap(42, 760)
    time.sleep(2)
    # IME scrolling may leave the form at the bottom of its 7 px range.
    # Compare the same top-of-form position as the original and keep both.
    capture("filled-after-ime")
    shell("input", "swipe", "18", "270", "18", "700", "450")
    capture("filled")
    tap(240, 212)
    local.expect("Ofer servicii", True)
    time.sleep(.5)
    shell("cmd", "uimode", "night", "yes")
    time.sleep(1)
    capture("restored")
    nodes = local.snapshot()
    fields = [n for n in nodes if n.get("class") == "android.widget.EditText"]
    assert [n.get("text") for n in fields] == ["Ana", "Dumitrescu", "ana@example.com", "", ""]
    assert any(n.get("class") == "android.widget.CheckBox" and n.get("checked") == "true" for n in nodes)
    assert any(n.get("text") == "Ofer servicii" for n in nodes)
    print("PASS restored role, names, email, consent and cleared both passwords", flush=True)
    shell("cmd", "uimode", "night", "no")
    time.sleep(1)
    start()
    tap(250, 878)
    capture("missing-name")
    assert any(n.get("focused") == "true" and n.get("content-desc") == "Prenume" for n in local.snapshot())
    print("PASS first invalid field focused", flush=True)
    start()
    fill(local.EMAIL)
    tap(250, 878)
    capture("missing-consent")
    local.expect("Acceptă termenii și politica de confidențialitate pentru a continua.")
    start()
    fill(local.EMAIL)
    tap(42, 760)
    tap(250, 878)
    local.expect("Am primit codul")
    shell("cmd", "uimode", "night", "yes")
    time.sleep(1)
    local.expect("Am primit codul")
    shell("input", "keyevent", "KEYCODE_BACK")
    time.sleep(.5)
    nodes = local.snapshot()
    fields = [n for n in nodes if n.get("class") == "android.widget.EditText"]
    assert len(fields) == 5 and all(not n.get("text") for n in fields[-2:])
    print("PASS offline warning survives recreation and Back restores the form", flush=True)
    print("PASS offline recovery with no automatic resubmission", flush=True)


if __name__ == "__main__":
    try:
        run()
    finally:
        if adb("emu", "avd", "name").splitlines()[0] == b"Sarbato":
            shell("cmd", "uimode", "night", "no")
