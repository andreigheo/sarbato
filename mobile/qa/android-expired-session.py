#!/usr/bin/env python3
"""M039 localQa — revocarea propriei sesiuni în HOME și revenire prin launcher."""
from http.cookiejar import CookieJar
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import signal
import struct
import subprocess
import sys
from time import sleep
import traceback
from urllib.request import HTTPHandler, HTTPCookieProcessor, OpenerDirector
from uuid import UUID

sys.dont_write_bytecode = True
from android_changed_actions import _isolated

spec = spec_from_file_location("reset", Path(__file__).with_name("android-password-reset-api.py"))
reset = module_from_spec(spec)
spec.loader.exec_module(reset)
membership, login, actions = reset.membership, reset.login, reset.actions
recheck, persistence = membership.recheck, membership.recheck.p
local, rotation, qa, require = reset.local, reset.rotation, reset.qa, reset.require
roles = login.roles
ADDRESS, NAME = login.ADDRESS, "Ana Dumitrescu"
VERIFY = "Confirmă adresa de email Sarbato"
TITLE = "Sesiunea a expirat"
INFO = "Conectează-te din nou pentru a reveni la plan."
SWITCH = "Schimbă contul"
EYE = "Arată parola"
stage = "precondiții"


class ExpirySession(membership.MembershipSession):
    # revoked.revoke urmărește HTTPConnection din copia recheck.p a modulului.
    revoke = persistence.Session.revoke


def register():
    # NestJS răspunde 201 inclusiv pentru duplicate. Cerem o livrare nouă,
    # confirmarea codului și același userId în răspunsul /me primit de Android.
    require(not membership.inbox(ADDRESS), "Adresa QA are deja mesaje.")
    jar = CookieJar()
    opener = OpenerDirector()
    opener.add_handler(HTTPHandler())
    opener.add_handler(HTTPCookieProcessor(jar))
    data = reset.api._request(opener, "/auth/registrations", method="POST", expected=201, body={
        "firstName": "Ana", "lastName": "Dumitrescu", "email": ADDRESS, "password": local.PASSWORD,
        "registrationIntent": "EVENT_ORGANIZER", "acceptedTermsVersion": "2026-07-18",
        "marketingConsent": False,
    })
    require(data["emailVerificationRequired"] is True and not jar, "Înregistrare QA neconfirmată.")
    user_id = str(UUID(data["userId"]))
    messages = actions.wait_delivery({}, VERIFY, inbox=lambda: membership.inbox(ADDRESS))
    identifier, = messages
    codes = re.findall(r"Codul tău este ([0-9]{6})\b", membership.message(ADDRESS, identifier, VERIFY))
    require(len(codes) == 1, "Cod de confirmare absent sau ambiguu.")
    verified = reset.api._request(opener, "/auth/email-verifications", method="POST",
                                  body={"email": ADDRESS, "code": codes.pop()})
    require(verified["verified"] is True and not jar, "Confirmare fără sesiune nereușită.")
    return user_id, messages


def reads(session, user_id):
    session.responses = []
    try:
        # Același cookie este obligatoriu inclusiv pe GET care primește 401.
        recheck.reads(session, login.EMPTY)
        if session.revoked:
            response, = session.responses
            header, body = response.split(b"\r\n\r\n", 1)
            require(b"\r\nset-cookie:" not in header.lower() and json.loads(body).get("code") == "UNAUTHENTICATED",
                    "Refuzul sesiunii revocate nu corespunde.")
            return
        events, me = [json.loads(raw.split(b"\r\n\r\n", 1)[1])["data"] for raw in session.responses]
        user = me["user"]
        require(events == [] and user["id"] == user_id and user["email"] == ADDRESS
                and user["emailVerified"] is True and user["firstName"] + " " + user["lastName"] == NAME
                and me["preferences"]["registrationIntent"] == "EVENT_ORGANIZER"
                and me["globalCapabilities"] == [] and all(me["contexts"][key] is False for key in
                                                           ("workspaces", "vendorOrganizations", "platform")),
                "Identitatea sau accesul din /me nu corespunde contului QA nou.")
    finally:
        session.responses = None


def open_expired(listener, user_id):
    global stage
    stage = "M018 — conectare cu memorare"
    session = ExpirySession(listener)
    try:
        require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *roles.LAUNCH),
                "Pornirea localQa a eșuat.")
        rotation.tap(login.welcome())
        login.enter_email()
        process, task = persistence.pid(), persistence.task()
        actions.login(session, local.PASSWORD, remember=True, status=200)
        stage = "GET /workspaces și /me pe sesiunea Android"
        reads(session, user_id)
        nodes = rotation.await_screen(login.EMPTY)
        require(any(n.get("text") == recheck.workspace.LIST for n in nodes)
                and session.saved and persistence.preference() == session.saved,
                "Cont gol sau memorare neconfirmată.")
        stage = "HOME, CSRF, revocare 204 și revenire"
        recheck.resume(session, process, task, revoke=True)
        require(session.revoked, "Revocare neconfirmată.")
        stage = "GET /workspaces 401 → M039"
        reads(session, user_id)
        _, nodes = reset.intents.wait_for(local, "TextView", TITLE, timeout=15)
        recheck.no_event_data(nodes, login.EMPTY)
        require(persistence.pid() == process and persistence.task() == task and not persistence.preference(),
                "Proces, task sau sesiune locală incorectă la expirare.")
        qa.no_saved_session()
        actions.quiet(listener)
        return actions.active_entry()
    except BaseException:
        if session.cookie:
            try:
                login.stop_localqa()
            finally:
                persistence.cleanup(session, None)
        raise
    finally:
        session.cookie = session.saved = None


def foreground(component):
    require(any(b"mCurrentFocus=Window{" in line and component.encode() in line
                for line in local.shell("dumpsys", "window").splitlines()), "Fereastră activă incorectă.")


def frame(listener, instance, length, *, focused=False):
    nodes = rotation.snapshot()
    recheck.no_event_data(nodes, login.EMPTY)
    fields = rotation.fields(nodes)
    require(len(fields) == 1 and fields[0].get("content-desc") == "Parolă"
            and fields[0].get("enabled") == fields[0].get("password") == "true"
            and fields[0].get("focused") == str(focused).lower()
            and fields[0].get("text") in {glyph * length for glyph in "•●*"},
            "Editor, mască sau focus M039 incorect.")
    expected = {TITLE, INFO, NAME, ADDRESS, "Parolă", actions.LOGIN, SWITCH}
    allowed = {"", "Sarbato", "Înapoi", "AD", EYE, *expected}
    texts = []
    for node in nodes:
        text = " ".join(node.get("text", "").split())
        desc = " ".join(node.get("content-desc", "").split())
        require(desc in allowed and (node is fields[0] or text in allowed)
                and node.get("class") != "android.widget.CheckBox", "Conținut M039 neautorizat.")
        texts.append(text)
    require(all(texts.count(label) == 1 for label in expected)
            and any(n.get("content-desc") == "Sarbato" for n in nodes)
            and all(actions.button(nodes, label).get("enabled") == "true" for label in (actions.LOGIN, SWITCH)),
            "Identitate, mesaj sau comenzi M039 incorecte.")
    icons = [n for n in nodes if n.get("class") == "android.widget.ImageButton"]
    require(sorted(n.get("content-desc", "") for n in icons) == sorted(("Înapoi", EYE))
            and all(n.get("enabled") == "true" for n in icons), "Comenzi grafice M039 incorecte.")
    require(actions.active_entry() == instance, "Instanța M039 s-a schimbat.")
    qa.no_saved_session()
    actions.quiet(listener)
    qa.ime.ime(False)
    foreground(roles.ENTRY)
    return fields[0], next(n for n in icons if n.get("content-desc") == EYE), actions.button(nodes, SWITCH)


def capture(listener, instance, path):
    frame(listener, instance, 11)
    data = local.adb("exec-out", "screencap", "-p")
    require(data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", data[16:24]) == (500, 1055),
            "Captura M039 nu corespunde profilului.")
    controls = frame(listener, instance, 11)
    with path.open("xb") as file:
        file.write(data)
    return controls


def reference(listener, instance, out):
    global stage
    stage = "M039 — editor gol și completare sintetică"
    field, _, _ = frame(listener, instance, 0)
    rotation.tap(field)
    sleep(.4)
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        roles.key("BACK")
    frame(listener, instance, 0, focused=True)
    draft = "Qa7" + secrets.token_hex(4)
    subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T",
                    'while IFS= read -r ch; do input text "$ch" </dev/null || exit 1; done'],
                   input=("\n".join(draft) + "\n").encode("ascii"), check=True, timeout=20,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sleep(1.8)
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        roles.key("BACK")
    frame(listener, instance, 11, focused=True)
    # The non-interactive avatar sits left of the two account labels.
    nodes = rotation.snapshot()
    left, top, _, _ = map(int, re.findall(r"-?\d+", rotation.label(nodes, NAME).get("bounds")))
    bottom = int(re.findall(r"-?\d+", rotation.label(nodes, ADDRESS).get("bounds"))[-1])
    require(70 < left < 200 and 0 < top < bottom < 1055, "Poziție cont M039 incertă.")
    local.tap(left // 2, (top + bottom) // 2)
    stage = "referință M039 mascată"
    _, eye, _ = capture(listener, instance, out / "android.png")
    stage = "afișare temporară, Setări și remascare"
    rotation.tap(eye)
    try:
        # Citire exclusiv în RAM, fără captură cât timp ciorna este vizibilă.
        nodes = rotation.snapshot()
        fields = rotation.fields(nodes)
        require(len(fields) == 1 and fields[0].get("password") == "false" and fields[0].get("text") == draft
                and any(n.get("content-desc") == "Ascunde parola" for n in nodes), "Afișare neconfirmată.")
        del fields, nodes
    finally:
        require(b"Status: ok" in local.shell("am", "start", "-W", "-a", "android.settings.SETTINGS",
                                            "-p", "com.android.settings"), "Lipsesc Setările.")
    foreground("com.android.settings/")
    dump = local.shell("dumpsys", "activity", roles.ENTRY)
    require(b"Local Activity " + instance + b" State:" in dump and b"mResumed=true" not in dump,
            "M039 nu a trecut în fundal.")
    actions.quiet(listener)
    roles.key("BACK")
    _, _, switch = capture(listener, instance, out / "resumed.png")
    reset.share.check_history(draft)
    print("PASS M039 — autentificare 200, /workspaces și /me, HOME, revocare 204, /workspaces 401, "
          "fără sesiune salvată, 11 caractere remascate după Setări și Înapoi.", flush=True)
    return switch, draft


def retry(listener, instance, draft):
    global stage
    from types import SimpleNamespace
    stage = "M039 — corectare după 401"
    payload = {"email": ADDRESS, "password": draft, "remember": True}
    rotation.tap(actions.button(rotation.snapshot(), actions.LOGIN))
    actions.exchange(listener, "POST", "auth/sessions", 401, payload)

    def rejected(message):
        _, nodes = reset.intents.wait_for(local, "TextView", message)
        field, = rotation.fields(nodes)
        require(field.get("password") == "true" and field.get("text") in {c * 11 for c in "•●*"}
                and actions.active_entry() == instance and any(n.get("text") == ADDRESS for n in nodes)
                and actions.button(nodes, SWITCH).get("enabled") == "true", "Reconectare indisponibilă.")
        recheck.no_event_data(nodes, login.EMPTY)
        qa.no_saved_session()
        actions.quiet(listener)
        return nodes

    nodes = rejected("Email sau parolă incorectă.")
    stage = "M039 — întrerupere în timpul reconectării"
    rotation.tap(actions.button(nodes, actions.LOGIN))
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        header, data = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        require(header.startswith(b"POST /api/v1/auth/sessions HTTP/") and data == payload
                and b"\r\ncookie:" not in header.lower(), "Cerere M039 diferită.")
        nodes = rotation.snapshot()
        require(actions.button(nodes, "Se verifică…").get("enabled") == "false"
                and actions.button(nodes, SWITCH).get("enabled") == "false"
                and all(n.get("enabled") == "false" for n in rotation.fields(nodes)), "Formular activ în curs.")
        actions.quiet(listener)
    nodes = rejected("Nu am putut confirma rezultatul. Verifică internetul și încearcă din nou.")
    rotation.tap(next(n for n in nodes if n.get("content-desc") == "Înapoi"))
    login.welcome()
    actions.quiet(listener)
    print("PASS M039 — parolă greșită 401, conexiune întreruptă, fără retrimitere, Înapoi către M002.", flush=True)


def switch_account(listener, switch):
    rotation.tap(switch)
    _, nodes = reset.intents.wait_for(local, "TextView", login.TITLE)
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and all(n.get("enabled") == "true" and n.get("text") == "" for n in fields)
            and fields[1].get("password") == "true"
            and not any(value in n.get(key, "") for n in nodes for key in ("text", "content-desc")
                        for value in (TITLE, SWITCH, NAME, ADDRESS, actions.BANNER, reset.SUCCESS, actions.INVALID))
            and all(actions.button(nodes, label).get("enabled") == "true" for label in
                    (actions.LOGIN, actions.RESET_OPEN, actions.MAGIC_OPEN, login.SIGNUP))
            and rotation.label(nodes, actions.REMEMBER).get("enabled") == "true",
            "Schimbă contul nu a restabilit M018 gol.")
    recheck.no_event_data(nodes, login.EMPTY)
    qa.no_saved_session()
    actions.quiet(listener)
    print("PASS M039 → M018 — Schimbă contul, formular gol, fără sesiune sau cerere.", flush=True)


def run(out, mode):
    global stage
    target = out / mode if (out / "android.png").exists() else out
    target.mkdir(parents=True, exist_ok=True)
    require(not any((target / name).exists() for name in ("android.png", "resumed.png")),
            "Capturi M039 deja existente.")
    with reset.private_relay() as listener:
        _isolated(reset, listener)
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and reset.api._BASE == f"http://{host}:{port}/api/v1"
                and recheck.rotation is persistence.rotation is actions.rotation is rotation
                and ADDRESS == local.EMAIL == actions.ADDRESS and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", ADDRESS)
                and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD) and not persistence.preference(),
                "Mediu privat sau identitate QA incorectă.")
        stage = "înregistrare și confirmare Mailpit"
        user_id, messages = register()
        instance = open_expired(listener, user_id)
        reset.share.check_history(local.PASSWORD)
        switch, draft = reference(listener, instance, target)
        if mode in ("profiles", "ime", "layout", "accessibility"):
            import android_expired_checks
            for stage in (("ime", "accessibility", "layout") if mode == "profiles" else (mode,)):
                getattr(android_expired_checks, stage)(reset, target, ADDRESS, NAME)
                actions.quiet(listener)
                qa.no_saved_session()
        elif mode == "actions":
            stage = "Schimbă contul"
            switch_account(listener, switch)
        elif mode == "offline":
            retry(listener, instance, draft)
        require(membership.inbox(ADDRESS) == messages and not persistence.preference(),
                "Livrare suplimentară sau sesiune rămasă.")
        _isolated(reset, listener)
        qa.no_saved_session()
    print(f"PASS M039 — {mode}, fără sesiune rămasă.", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("reference", "profiles", "actions", "offline", "ime", "layout", "accessibility"):
        sys.exit("Utilizare — android-expired-session.py DIRECTOR reference|profiles|actions|offline|ime|layout|accessibility")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(Path(sys.argv[1]), sys.argv[2])
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        lines = " ".join(f"{Path(f.filename).name}#{f.lineno}"
                         for f in traceback.extract_tb(error.__traceback__)[-5:])
        sys.exit(f"FAIL M039 — {stage} ({type(error).__name__}, {lines})")
