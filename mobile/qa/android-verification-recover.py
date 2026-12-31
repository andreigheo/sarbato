#!/usr/bin/env python3
"""M006 offline la 500×1055. Fără capturi, coduri sau date de formular în jurnal."""
from contextlib import redirect_stdout
import re
import select
import signal
import socket
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _layout as ui, _load
from verification_ui import ADDRESS, open_page

roles, rotation, privacy = map(_load, ("roles", "rotation", "privacy"))
local, require, shell = roles.local, ui.require, ui.shell
local.EMAIL = ADDRESS  # Copia privată a android-local folosită de verification().
PKG = "ro.sarbato.mobile.localqa"


def page(partial=False):
    nodes = local.snapshot()
    field, _, timer = local.verification(nodes)
    require(field.get("text") == ("1" * 3 if partial else ""), "Stare incorectă a editorului M006.")
    require(not timer and any(n.get("package") == PKG and n.get("class") == "android.widget.Button"
            and n.get("text") == local.VERIFY_CONFIRM and n.get("enabled") == "false" for n in nodes),
            "Confirmare activă sau retrimitere declanșată.")
    return field.attrib


def type_partial():
    roles.click(page())
    if "mInputShown=true" in shell("dumpsys", "input_method"):
        roles.key("BACK")
    require(page()["focused"] == "true", "Editorul codului nu are focus.")
    shell("input", "keyevent", "KEYCODE_1", "KEYCODE_1", "KEYCODE_1")
    page(partial=True)
    return rotation.activity()


def restored():
    # În timpul restaurării, M003 poate apărea înainte de root.post și Dialog.
    for _ in range(6):
        try:
            identity = rotation.activity()
            page()
            return identity
        except (rotation.Failure, local.VerificationError):
            sleep(.4)
    raise RuntimeError("M006 nu a revenit cu adresa inițială și editor gol.")


def recreate():
    pid, instance = type_partial()
    shell("cmd", "uimode", "night", "yes")
    sleep(1)
    new_pid, new_instance = restored()
    require(shell("cmd", "uimode", "night").split()[-1] == "yes"
            and pid == new_pid and instance != new_instance, "Recrearea prin temă nu s-a confirmat.")
    print("PASS M006 — activitate nouă în același proces, adresă păstrată, cod gol.", flush=True)


def task():
    records = shell("dumpsys", "activity", "activities")
    match = re.search(r"ActivityRecord\{[^}\n]*\s" + re.escape(roles.ENTRY) + r"\s+t(\d+)\b", records)
    require(match, "Nu se poate identifica taskul M006.")
    return match[1]


def process_death():
    pid, _ = type_partial()
    original = task()
    roles.key("HOME")
    for _ in range(20):
        dump = shell("dumpsys", "activity", roles.ENTRY)
        if "mResumed=false" in dump and "mStopped=true" in dump:
            break
        sleep(.25)
    else:
        raise RuntimeError("Activitatea nu este oprită în fundal. Nu execut am kill.")
    require(shell("pidof", PKG) == pid.decode(), "Procesul s-a schimbat înainte de am kill.")
    shell("am", "kill", "--user", "current", PKG)
    gone = False
    for _ in range(25):
        if not shell(f"pidof {PKG} || true"):
            gone = True
            break
        sleep(.2)
    require("Status: ok" in shell("am", "start", "-W", *roles.LAUNCH), "Relansare MAIN/LAUNCHER eșuată.")
    if not gone:
        require(rotation.activity()[0] == pid and task() == original, "Relansare ambiguă după am kill.")
        page(partial=True)
        print("NECONFIRMAT M006 — Android a păstrat procesul după am kill.", flush=True)
        return False
    new_pid, _ = restored()
    require(new_pid != pid and task() == original, "Proces nou în taskul inițial neconfirmat.")
    print("PASS M006 — proces nou, același task, adresă păstrată, cod gol.", flush=True)
    return True


def creations(pid):
    # Doar evenimente de ciclu de viață, în memorie. Nu ștergem jurnalul Android.
    events = shell("logcat", "-b", "events", "-d", "-v", "epoch", "-t", "100",
                   "--pid=" + pid.decode(), "wm_on_create_called:I", "'*:S'")
    return {line for line in events.splitlines() if "wm_on_create_called" in line
            and "ro.sarbato.mobile.EntryActivity" in line}


def rapid(empty):
    for pause in ("", "sleep 0.05 && "):
        pid, instance = type_partial() if empty else rotation.activity()
        before = creations(pid)
        shell("cmd uimode night no && " + pause + "cmd uimode night yes")
        sleep(1)
        events = creations(pid) - before
        current = rotation.activity()
        require(current[0] == pid, "Proces schimbat în timpul recreărilor rapide.")
        empty = current[1] != instance
        if not empty:
            page(partial=True)  # Android poate comasa schimbările fără recreare.
            continue
        restored()
        if len(events) >= 2:
            print("PASS M006 — două recreări rapide observate, adresă păstrată, cod gol.", flush=True)
            return
    print("NECONFIRMAT M006 — nu s-au observat două recreări distincte în aceeași rafală.", flush=True)


def main():
    require(local.PKG == privacy.local.PKG == PKG and local.SERIAL == "emulator-5580", "Țintă incorectă.")
    privacy.preflight()
    require(ui.display() == ("500x1055", "200", "1.0", "no", False), "Profil inițial M003 incorect.")
    with redirect_stdout(None):
        open_page()
    privacy.offline()
    # După intrarea offline, orice conexiune la portul API ajunge exclusiv la
    # un socket local izolat. Nu acceptăm, nu citim și nu retransmitem date.
    with socket.create_server(("127.0.0.1", 0), backlog=1) as guard, rotation.reverse(guard.getsockname()[1]):
        try:
            recreate()
            killed = process_death()
            rapid(empty=killed)
        finally:
            shell("cmd", "uimode", "night", "no")
            sleep(1)
            require(ui.display() == ("500x1055", "200", "1.0", "no", False), "Tema nu s-a restaurat.")
        restored()
        require(not select.select([guard], [], [], 1)[0], "Conexiune API neașteptată după intrarea în M006.")
    privacy.offline()
    print("PASS M006 — zero conexiuni API după intrare, tema și portul restaurate.")
    require(killed, "Restaurarea după moartea procesului nu a putut fi verificată.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, privacy.Failure, rotation.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M006 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M006 — test întrerupt sau infrastructură indisponibilă.")
