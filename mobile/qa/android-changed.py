#!/usr/bin/env python3
"""M035 — acces exclusiv după un POST de resetare confirmat de NestJS pe localQa."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import signal
import sys
from time import sleep
import traceback
from urllib.request import HTTPCookieProcessor, Request

sys.dont_write_bytecode = True
spec = spec_from_file_location("reset", Path(__file__).with_name("android-password-reset-api.py"))
reset = module_from_spec(spec)
spec.loader.exec_module(reset)
local, rotation, require, qa = reset.local, reset.rotation, reset.require, reset.qa
roles = reset.login.roles
ALBUM = "ana@example.com"
REMEMBER = "Ține-mă conectat"
MAGIC = "Primește un link pe email"
LOGIN = "Conectează-te"
FORGOT = "Ai uitat parola?"
stage = "precondiții"


def check(listener, address="", *, remember=True):
    nodes = rotation.snapshot()
    fields = rotation.fields(nodes)
    allowed = {"", "Sarbato", "Înapoi", "Bine ai revenit", reset.SUCCESS, "Email", "Parolă", address,
               "Arată parola", REMEMBER, MAGIC, LOGIN, FORGOT}
    texts = [n.get("text", "") for n in nodes]
    require(all(n.get("text", "") in allowed and n.get("content-desc", "") in allowed for n in nodes)
            and texts.count(reset.SUCCESS) == texts.count("Bine ai revenit") == 1
            and [n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and [n.get("text") for n in fields] == [address, ""] and fields[1].get("password") == "true"
            and not any(n.get("focused") == "true" for n in fields)
            and rotation.label(nodes, REMEMBER).get("checked") == str(remember).lower(),
            "Formular M035 incorect.")
    for label in (LOGIN, FORGOT, MAGIC):
        require(reset.actions.button(nodes, label).get("enabled") == "true", "Comandă inactivă.")
    qa.no_saved_session()
    qa.quiet(listener)
    return nodes


def reference(listener, out):
    global stage
    stage = "M035 gol, fără sesiune"
    original = roles.instance()
    nodes = check(listener)
    roles.ui.capture(out / "empty.png", 500, 1055)
    stage = "M035 cu adresa din album"
    local.type_at(*reset.intents.center(rotation.fields(nodes)[0]), ALBUM)
    remember = rotation.label(nodes, REMEMBER)
    for _ in range(2):
        rotation.tap(remember)
        sleep(.6)
    qa.ime.ime(False)
    check(listener, ALBUM)
    roles.ui.capture(out / "android.png", 500, 1055)
    stage = "Setările Android și revenire"
    require(b"Status: ok" in local.shell("am", "start", "-W", "-a", "android.settings.SETTINGS",
                                        "-p", "com.android.settings"), "Lipsesc Setările.")
    dump = local.shell("dumpsys", "activity", roles.ENTRY)
    require(b"Local Activity " + original + b" State:" in dump and b"mResumed=true" not in dump,
            "M035 nu a trecut în fundal.")
    roles.key("BACK")
    require(roles.instance() == original, "Instanță diferită.")
    check(listener, ALBUM)
    roles.ui.capture(out / "resumed.png", 500, 1055)
    print("PASS M035 — banner după resetare, ambii editori goi, adresa din album introdusă manual, "
          "revenire în aceeași instanță. Nicio cerere sau sesiune automată.", flush=True)


def open_changed(listener, opener, user_id, initial, *, remember=True):
    global stage
    stage = "link din M018 → M032 → M033 → Mailpit"
    link, current = reset.request_link(listener, initial, remember=remember)
    previous = reset.login.persistence.pid()
    stage = "M034 cu parola generată în RAM"
    nodes = reset.open_reset(listener, link)
    require(previous and previous != reset.login.persistence.pid(), "Procesul localQa nu a repornit.")
    password = "Qa" + "".join(secrets.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(16)) + "8"
    for index in (0, 1):
        nodes = reset._append(rotation.fields(nodes), index, password)
    _, button = reset._form(nodes, (len(password),) * 2, True)
    jar, = [h.cookiejar for h in opener.handlers if isinstance(h, HTTPCookieProcessor)]
    req = Request(reset.api._BASE + "/me")
    with opener.open(req, timeout=8) as response:
        original = req.get_header("Cookie")
        require(original and response.status == 200 and json.load(response)["data"]["user"]["id"] == user_id,
                "Sesiune QA inițială neconfirmată.")
    stage = "POST unic și revocare"
    try:
        reset.submit_reset(listener, link, button, password)
    finally:
        reset._revoked(opener, jar, original)
    stage = "M035 după HTTP 200 și notificarea reală"
    reset.intents.wait_for(local, "TextView", reset.SUCCESS, timeout=15)
    reset.actions.wait_delivery(current, reset.CHANGED)
    check(listener, remember=remember)
    print("PASS M035 — M018 → M032 → M033 → Mailpit → M034, resetare 200, revocare 401, "
          "notificare și conectare fără precompletare.", flush=True)
    return password


def run(out, mode):
    global stage
    require(re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and local.EMAIL == reset.login.ADDRESS == reset.actions.ADDRESS, "Adresă QA incorectă.")
    out.mkdir(parents=True, exist_ok=True)
    with reset.private_relay() as listener:
        with reset.membership.new_account(local.EMAIL, local.PASSWORD) as account:
            password = open_changed(listener, *account, remember=mode != "optout")
            if mode == "api":
                stage = "reconectare"
                import android_changed_login
                android_changed_login.exercise(reset, listener, account[1], password)
                print("PASS M035 — login Android cu parola veche 401, nouă 200, GET /workspaces și /me, "
                      "identitate confirmată, logout 204 apoi 401.", flush=True)
            elif mode == "process":
                stage = "restaurare după oprirea procesului"
                import android_changed_process
                android_changed_process.exercise(reset, listener)
            elif mode == "optout":
                stage = "opțiune debifată la M018 și păstrată la M035 în proces nou"
                import android_changed_optout
                android_changed_optout.exercise(reset, listener)
            else:
                target = out / mode if (out / "empty.png").exists() else out
                target.mkdir(exist_ok=True)
                reference(listener, target)
                if mode == "profiles":
                    import android_changed_checks
                    for stage in ("layout", "accessibility", "ime"):
                        getattr(android_changed_checks, stage)(reset, target)
                        qa.quiet(listener)
                elif mode == "actions":
                    stage = "navigare și întreruperi"
                    import android_changed_actions
                    android_changed_actions.exercise(reset, listener)
            reset.share.check_history(password)
            qa.no_saved_session()
    print(f"PASS M035 — {mode}, fără sesiune rămasă.", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("reference", "profiles", "api", "actions", "process", "optout"):
        sys.exit("Utilizare — android-changed.py DIRECTOR reference|profiles|api|actions|process|optout")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(Path(sys.argv[1]), sys.argv[2])
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        lines = " ".join(f"{Path(f.filename).name}#{f.lineno}"
                         for f in traceback.extract_tb(error.__traceback__)[-5:])
        sys.exit(f"FAIL M035 — {stage} ({type(error).__name__}, {lines})")
