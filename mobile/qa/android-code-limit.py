#!/usr/bin/env python3
"""M007 localQa. Un singur POST de verificare către NestJS izolat, fără cont."""
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
from android_profiles import _load
from verification_ui import ADDRESS, open_page

limit, rotation, privacy = _load("limit"), _load("rotation"), _load("privacy")
local, require = limit.local, rotation.require
local.EMAIL = ADDRESS
MESSAGE = "Ai trimis prea multe cereri. Încearcă din nou mai târziu."
CODE = "123456"  # Exclusiv sintetic, fără mesaj sau cont asociat.
EDITED = CODE[:-1] + "7"


def enter(field, value):
    x, y, right, bottom = map(int, re.findall(r"-?\d+", field.get("bounds", "")))
    require(0 <= x < right <= 500 and 0 <= y < bottom <= 1055, "Editorul nu este accesibil.")
    local.type_at((x + right) // 2, (y + bottom) // 2, value)


def replace_last(field, digit):
    rotation.tap(field)
    local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL")
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        local.shell("input", "keyevent", "KEYCODE_BACK")
    if digit:
        local.shell("input", "keyevent", "KEYCODE_" + digit)


def normal(value):
    nodes = rotation.snapshot()
    field, _, _ = local.verification(nodes)
    button = rotation.label(nodes, local.VERIFY_CONFIRM)
    require(field.get("text") == value and button.get("class") == "android.widget.Button"
            and button.get("enabled") == ("true" if len(value) == 6 else "false"),
            "Starea confirmării nu corespunde numărului de cifre.")
    return field, button


def countdown(value, deadline, *, notice=False):
    # local.verification() requires the normal label, replaced during a 429.
    nodes = rotation.await_screen(MESSAGE) if notice else rotation.snapshot()
    fields = rotation.fields(nodes)
    texts = {n.get("text", "") for n in nodes if n.get("class") == "android.widget.TextView"}
    require(local.VERIFY_TITLE in texts and any(ADDRESS in t for t in texts)
            and (not notice or MESSAGE in texts), "Lipsește ecranul sau mesajul inline pentru 429.")
    require(len(fields) == 1 and fields[0].get("content-desc") == local.VERIFY_CODE
            and fields[0].get("text") == value and fields[0].get("enabled") == "true",
            "Editorul nu este accesibil sau codul are o stare neașteptată.")
    buttons = [n for n in nodes if n.get("class") == "android.widget.Button"]
    timers = [(n, int(m[1])) for n in buttons
              if (m := re.fullmatch(r"Reîncearcă în ([1-9][0-9]?) s", n.get("text", "")))]
    require(len(timers) == 1 and timers[0][0].get("enabled") == "false"
            and all(n.get("text") != local.VERIFY_CONFIRM for n in buttons),
            "Confirmarea nu este blocată cu numărătoare unică.")
    seconds = timers[0][1]
    require(seconds <= 60 and -1 <= monotonic() + seconds - deadline <= 4,
            "Numărătoarea nu respectă termenul inițial Retry-After.")
    return fields[0], seconds


def exercise(service, field):
    info = limit.event(service)
    require(info["limit"] == 30 and info["remaining"] == 0 and 0 < info["resetSeconds"] <= 60
            and 0 < info["port"] <= 65535 and info["port"] != 4000,
            "Cota izolată de 30 verificări pe minut nu a fost consumată.")
    with rotation.reverse(info["port"]):
        enter(field, CODE)
        _, confirm = normal(CODE)
        require(not select.select([service.stdout], [], [], .6)[0],
                "Cerere înainte de apăsarea butonului de confirmare.")
        rotation.tap(confirm)
        response = limit.event(service)
        retry = response["retryAfterSeconds"]
        deadline = monotonic() + retry
        require(response["status"] == 429 and 0 < retry <= 60, "Lipsește HTTP 429 cu Retry-After.")
        field, before = countdown(CODE, deadline, notice=True)
        require(before <= retry, "Numărătoarea depășește Retry-After.")
        replace_last(field, EDITED[-1])
        _, edited = countdown(EDITED, deadline)
        require(edited <= before, "Editarea a repornit numărătoarea.")
        print(f"PASS M007 — HTTP 429, Retry-After {retry} s, confirmare blocată la editare.", flush=True)

        pid, instance = rotation.activity()
        sleep(2)
        local.shell("cmd", "uimode", "night", "yes")
        sleep(1.2)
        field, recreated = countdown("", deadline)
        new_pid, new_instance = rotation.activity()
        require(new_pid == pid and new_instance != instance and recreated < edited,
                "Recrearea nu a păstrat numărătoarea cu editorul gol.")
        enter(field, EDITED)
        _, refilled = countdown(EDITED, deadline)
        require(refilled <= recreated, "Reintroducerea codului a resetat termenul.")
        print(f"PASS M007 — {edited} s înainte de recreare, {recreated} s după, blocat la 6 cifre.",
              flush=True)

        sleep(max(0, deadline + 1.5 - monotonic()))
        field, _ = normal(EDITED)
        replace_last(field, None)
        normal(EDITED[:-1])
        local.shell("input", "keyevent", "KEYCODE_" + CODE[-1])
        normal(CODE)
        sleep(.6)
        require(service.poll() is None, "Observarea s-a oprit înainte de ultima editare.")
        require(service.wait(timeout=17) == 0 and not service.stdout.read(),
                "Cerere suplimentară sau eroare în instanța izolată.")
        print("PASS M007 — reactivare la expirare, 5 → 6 cifre fără submit automat.", flush=True)


def run():
    privacy.preflight()
    require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"], "Este necesar night no.")
    try:
        # M003 must fail offline before the isolated verification route exists.
        field, _, _ = local.verification(open_page())
        script = Path(limit.__file__).with_suffix(".cjs")
        with subprocess.Popen(["node", str(script), "--code-verify"], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as service:
            try:
                exercise(service, field)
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
    except (privacy.Failure, rotation.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M007 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M007 — {type(error).__name__}")
