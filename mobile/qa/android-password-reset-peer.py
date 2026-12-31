#!/usr/bin/env python3
"""M035 localQa — conectare după resetare în B, revenire la linkul invalidat în A."""
from importlib.util import module_from_spec, spec_from_file_location
from inspect import signature
import json
from pathlib import Path
import re
import signal
import sys
from urllib.request import HTTPCookieProcessor, Request

sys.dont_write_bytecode = True
spec = spec_from_file_location("windows", Path(__file__).with_name("android-password-reset-windows.py"))
windows = module_from_spec(spec)
spec.loader.exec_module(windows)
limit = windows.limit
reset = limit.reset
local, qa, require = reset.local, reset.qa, reset.require
stage = "precondiții localQa"


def foreground(component, dump=None):
    if dump is None:
        dump = local.shell("dumpsys", "activity", "activities")
    records = set(re.findall(
        rb"(?:topResumedActivity|mResumedActivity|ResumedActivity)\s*[:=]\s*ActivityRecord\{(\w+)\s+u\d+\s+"
        + re.escape(component.encode()) + rb"\s+t(\d+)\b", dump))
    require(len(records) == 1, "Task activ absent sau ambiguu.")
    return records.pop()


def changed_login(listener, task_b, previous_records, secrets):
    banner, nodes = reset.intents.wait_for(local, "TextView", reset.SUCCESS, timeout=15)
    record, task = foreground(reset.login.roles.ENTRY)
    require(task == task_b and record not in previous_records, "Lipsește EntryActivity nouă în taskul B.")
    reset.actions.active_entry(editor_id=202)
    fields = reset.rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and all(n.get("text") == "" and n.get("enabled") == "true" for n in fields)
            and fields[0].get("password") == "false" and fields[1].get("password") == "true",
            "Conectarea M035 nu are două editoare goale cu parola mascată.")
    texts = [n.get("text") for n in nodes]
    require(banner.get("text") == reset.SUCCESS and texts.count(reset.SUCCESS) == 1
            and reset.actions.TITLE in texts and reset.actions.LOGIN in texts
            and all(label not in texts for label in (reset.TITLE, reset.SAVE, reset.BUSY, reset.INVALID))
            and not any(value in attr for n in nodes for attr in n.attrib.values() for value in secrets),
            "Banner M035 incorect sau date de formular vizibile.")
    qa.no_saved_session()
    qa.quiet(listener)


def exercise(listener, opener, user_id, initial):
    global stage
    stage = "M018 → M032 → M033 și link Mailpit"
    link, _ = reset.request_link(listener, initial)
    stage = "formular A completat fără salvare"
    nodes = reset.open_reset(listener, link, allow_resume=True)
    first = limit.active()
    require(first, "Instanța A lipsește.")
    record_a = foreground(reset.share.TARGET)
    _, draft = reset.fill_reset(listener, nodes)
    require(limit.active() == first, "A a fost înlocuită la editare.")

    stage = "formular B separat în același proces"
    nodes = reset.open_reset(listener, link, separate_task=True)
    second = limit.active()
    require(second and second[0] == first[0] and second[1] != first[1], "Instanța B nu este distinctă.")
    button, password = reset.fill_reset(listener, nodes)
    require(limit.active() == second and password != draft, "Formular B incorect.")
    before = local.shell("dumpsys", "activity", "activities")
    _, task_b = foreground(reset.share.TARGET, before)
    require(task_b != record_a[1], "A și B nu au taskuri separate.")
    previous_records = set(re.findall(rb"ActivityRecord\{(\w+)\s", before))
    values = (reset.LINK.fullmatch(link)[1], draft, password)

    stage = "sesiunea inițială a contului QA"
    jar, = [h.cookiejar for h in opener.handlers if isinstance(h, HTTPCookieProcessor)]
    request = Request(reset.api._BASE + "/me")
    with opener.open(request, timeout=8) as response:
        original = request.get_header("Cookie")
        require(original and response.status == 200 and json.load(response)["data"]["user"]["id"] == user_id,
                "Sesiune QA inițială neconfirmată.")
    stage = "POST unic din B și revocare"
    try:
        reset.submit_reset(listener, link, button, password, status=200)
    finally:
        reset._revoked(opener, jar, original)

    stage = "EntryActivity M035 în taskul B"
    changed_login(listener, task_b, previous_records, values)
    stage = "Back la instanța A cu link invalidat"
    local.shell("input", "keyevent", "KEYCODE_BACK")
    windows.wait_window(first, returning=True)
    windows.invalid(listener, first, values)
    require(foreground(reset.share.TARGET) == record_a, "Înregistrarea activității A s-a schimbat.")
    stage = "confidențialitate și absența retrimiterii"
    for value in values:
        reset.share.check_history(value)
    qa.quiet(listener)


def run():
    # Verificăm interfața înainte de crearea contului sau a cererii de resetare.
    signature(reset.open_reset).bind(None, None, allow_resume=True, separate_task=False)
    require(local.EMAIL == reset.login.ADDRESS == reset.actions.ADDRESS
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD), "Identitate nesintetică.")
    with reset.private_relay() as listener:
        with reset.membership.new_account(local.EMAIL, local.PASSWORD) as account:
            exercise(listener, *account)
    print("PASS M035 — un POST 200 din B, conectare goală cu banner în B, Back la aceeași instanță A invalidată, "
          "fără editoare, succes duplicat, retrimitere sau sesiune salvată.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-password-reset-peer.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M035 — {stage} ({type(error).__name__})")
