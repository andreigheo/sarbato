"""M003. Verify the real NestJS throttle in a private process, without creating accounts."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import re
import select
import subprocess
import sys
import time

spec = spec_from_file_location("local", Path(__file__).with_name("android-local.py"))
local = module_from_spec(spec)
spec.loader.exec_module(local)
adb, shell = local.adb, local.shell


def event(process):
    if not select.select([process.stdout], [], [], 12)[0]:
        raise RuntimeError("Instanța izolată nu a răspuns în timp util.")
    line = process.stdout.readline()
    if not line:
        raise RuntimeError("Instanța izolată s-a închis prematur.")
    return json.loads(line)


def countdown():
    for node in local.snapshot():
        match = re.fullmatch(r"Reîncearcă în (\d+) s", node.get("text", ""))
        if match and node.get("class") == "android.widget.Button" and node.get("enabled") == "false":
            return int(match[1])
    raise RuntimeError("Butonul nu este dezactivat cu un termen de reîncercare.")


def run():
    assert adb("emu", "avd", "name").splitlines()[0] == b"Sarbato"
    assert b"500x1055" in shell("wm", "size") and b"200" in shell("wm", "density")
    assert b"tcp:4000" not in adb("reverse", "--list")
    assert shell("cmd", "uimode", "night").split()[-1] == b"no"
    shell("am", "start", "-S", "-W", "-n", local.PKG + "/ro.sarbato.mobile.LaunchActivity")
    time.sleep(2)
    local.fill_registration()
    service = subprocess.Popen(["node", str(Path(__file__).with_suffix(".cjs"))],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        info = event(service)
        assert info["remaining"] == 0 and info["limit"] == 20 and info["port"] != 4000
        adb("reverse", "--no-rebind", "tcp:4000", f"tcp:{info['port']}")
        try:
            local.tap(250, 878)
            response = event(service)
            start = time.monotonic()
            retry = response["retryAfterSeconds"]
            assert response["status"] == 429 and 0 < retry <= 60
            print(f"PASS NestJS local izolat — 20 cereri invalide, HTTP 429, Retry-After {retry} s", flush=True)
            local.expect("Ai trimis prea multe cereri. Încearcă din nou mai târziu.")
            local.expect("Am înțeles", True)
            before = countdown()
            shell("cmd", "uimode", "night", "yes")
            time.sleep(1.2)
            after = countdown()
            assert retry >= before > after > 0
            print(f"PASS buton dezactivat — {before} s înainte de recreare, {after} s după", flush=True)
            time.sleep(max(0, start + retry + 1.5 - time.monotonic()))
            nodes = local.snapshot()
            assert any(n.get("text") == "Creează contul" and n.get("enabled") == "true" for n in nodes)
            assert service.wait(timeout=5) == 0 and not service.stdout.read()
            print("PASS buton reactivat la expirare, fără retrimitere automată", flush=True)
        finally:
            adb("reverse", "--remove", "tcp:4000")
    finally:
        service.terminate()
        service.wait(timeout=5)
        shell("am", "force-stop", local.PKG)
        shell("cmd", "uimode", "night", "no")


if __name__ == "__main__":
    try:
        run()
    except RuntimeError as error:
        sys.exit(f"FAIL — {error}")
    except Exception as error:
        sys.exit(f"FAIL — {type(error).__name__}")
