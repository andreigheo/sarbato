#!/usr/bin/env python3
"""M006 localQa. Limită reală NestJS la retrimitere, fără serviciu de email."""
from pathlib import Path
import signal
import subprocess
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
from android_profiles import _load
from verification_ui import ADDRESS, open_page

limit, rotation = _load("limit"), _load("rotation")
local, require = limit.local, rotation.require
local.EMAIL = ADDRESS  # Match the offline page in local.verification().
MESSAGE = "Ai trimis prea multe cereri. Încearcă din nou mai târziu."


def countdown(deadline):
    nodes = local.expect(MESSAGE)
    field, _, seconds = local.verification(nodes)
    require(not field.get("text") and any(
        n.get("package") == local.PKG and n.get("class") == "android.widget.TextView"
        and n.get("text") == MESSAGE for n in nodes
    ), "Mesajul 429 nu este afișat inline în M006 cu editorul gol.")
    require(0 < seconds and -1 <= monotonic() + seconds - deadline <= 4,
            "Termenul butonului dezactivat nu corespunde antetului Retry-After.")
    return seconds


def exercise(service, button):
    info = limit.event(service)
    require(info["limit"] == 3 and info["remaining"] == 0 and
            0 < info["port"] <= 65535 and info["port"] != 4000,
            "Instanța izolată nu a consumat exact limita pentru retrimitere.")
    with rotation.reverse(info["port"]):
        rotation.tap(button)
        response = limit.event(service)
        retry = response["retryAfterSeconds"]
        deadline = monotonic() + retry
        require(response["status"] == 429 and 0 < retry <= 60, "Lipsește HTTP 429 cu Retry-After.")
        before = countdown(deadline)
        print(f"PASS M006 — HTTP 429, Retry-After {retry} s, mesaj inline, retrimitere inactivă.", flush=True)

        pid, instance = rotation.activity()
        sleep(2)
        local.shell("cmd", "uimode", "night", "yes")
        sleep(1.2)
        after = countdown(deadline)
        new_pid, new_instance = rotation.activity()
        require(new_pid == pid and new_instance != instance and after < before,
                "Nu s-a confirmat recrearea cu păstrarea numărătorii.")
        print(f"PASS M006 — {before} s înainte de recreare, {after} s după.", flush=True)

        sleep(max(0, deadline + 1.5 - monotonic()))
        _, _, remaining = local.verification(rotation.snapshot())
        require(remaining == 0, "Retrimiterea nu s-a reactivat la expirare.")
        require(service.wait(timeout=8) == 0 and not service.stdout.read(),
                "Cerere suplimentară sau eroare în instanța izolată.")
        print("PASS M006 — buton reactivat, fără retrimitere automată.", flush=True)


def run():
    require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"], "Este necesar night no.")
    # Do not expose a server until M003 has failed offline and M006 is visible.
    nodes = open_page()
    try:
        _, button, seconds = local.verification(nodes)
        require(seconds == 0, "Retrimiterea inițială nu este disponibilă.")
        script = Path(limit.__file__).with_suffix(".cjs")
        with subprocess.Popen(["node", str(script), "--resend"], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as service:
            try:
                exercise(service, button)
            finally:
                if service.poll() is None:
                    service.terminate()
    finally:
        try:
            local.shell("am", "force-stop", local.PKG)
        finally:
            local.shell("cmd", "uimode", "night", "no")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M006 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M006 — {type(error).__name__}")
