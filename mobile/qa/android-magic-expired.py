#!/usr/bin/env python3
"""M031 localQa. --prepare, apoi --consume FIȘIER după expirarea reală în Mailpit."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import signal
import socket
import stat
import sys
import tempfile
from time import monotonic, sleep
from urllib.parse import urlencode
from urllib.request import HTTPHandler, OpenerDirector

sys.dont_write_bytecode = True
spec = spec_from_file_location("magic", Path(__file__).with_name("android-magic-exchange.py"))
magic = module_from_spec(spec)
spec.loader.exec_module(magic)
membership, share, login, actions = magic.membership, magic.share, magic.login, magic.actions
local, rotation, intents, require, qa = magic.local, magic.rotation, magic.intents, magic.require, magic.qa
ADDRESS = re.compile(r"a[0-9a-f]{6}@qa\.test")
EXPIRED = "Linkul a expirat"
EXPLANATION = "Cere un link nou pentru a te conecta."
NEW_LINK = "Trimite un link nou"
PASSWORD_LOGIN = "Conectează-te cu parola"
stage = "configurație locală"


def delivery(email):
    query = urlencode({"query": "to:" + email, "limit": 3})
    messages = local.mail("search?" + query)["messages"]
    require(len(messages) == 2 and all([p["Address"] for p in m["To"]] == [email] for m in messages)
            and sum("Confirmă adresa de email" in m["Subject"] for m in messages) == 1,
            "Destinatar sau număr de mesaje incorect.")
    item, = [m for m in messages if m["Subject"] == actions.MAGIC]
    created = datetime.fromisoformat(item["Created"].replace("Z", "+00:00"))
    require(created.tzinfo is not None, "Data Mailpit nu include fusul orar.")
    return item["ID"], created.astimezone(timezone.utc)


def ready_at(created):
    # Delivery follows issuance. Allow for fractional seconds in Mailpit's clock.
    return (created + timedelta(minutes=15, seconds=2)).replace(microsecond=0)


def prepare():
    global stage
    email = local.EMAIL
    require(email == login.ADDRESS == actions.ADDRESS and ADDRESS.fullmatch(email)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD), "Date QA incorecte.")
    with membership.private_api():
        stage = "cont nou, confirmare și logout"
        with membership.new_account(email, local.PASSWORD) as (_, _, initial):
            require(len(initial) == 1, "Email inițial absent.")
        stage = "cerere MAGIC și livrare locală"
        opener = OpenerDirector()
        opener.add_handler(HTTPHandler())
        result = membership.api._request(opener, "/auth/magic-link-requests", method="POST",
                                         body={"email": email}, expected=202)
        require(result.get("accepted") is True, "Solicitarea nu a fost acceptată.")
        current = actions.wait_delivery(initial, actions.MAGIC)
        identifier, created = delivery(email)
        require(current.keys() - initial.keys() == {identifier}, "Livrare MAGIC ambiguă.")

    stage = "fișier temporar privat"
    fd, path = tempfile.mkstemp(prefix="sarbato-m031-", suffix=".json", dir="/tmp")
    try:
        with os.fdopen(fd, "w", encoding="ascii") as output:
            json.dump({"email": email, "created": created.isoformat()}, output)
    except BaseException:
        os.unlink(path)
        raise
    print(f"M031 pregătit — --consume {path} după {ready_at(created).isoformat()} (UTC).")


def fixture(path):
    require(re.fullmatch(r"/tmp/sarbato-m031-[a-z0-9_]{8}\.json", path), "Cale de pregătire invalidă.")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "r", encoding="ascii") as source:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o600
                and info.st_uid == os.getuid() and info.st_nlink == 1 and 0 < info.st_size <= 256,
                "Fișier de pregătire nesigur.")
        data = json.loads(source.read(257))
    require(set(data) == {"email", "created"} and ADDRESS.fullmatch(data["email"]),
            "Identitate de test invalidă.")
    created = datetime.fromisoformat(data["created"])
    require(created.tzinfo == timezone.utc, "Ora livrării nu este în UTC.")
    return data["email"], created, info


def expired_link(email, created):
    identifier, delivered = delivery(email)
    require(delivered == created and datetime.now(timezone.utc) >= ready_at(delivered),
            "Mesaj diferit sau prea recent.")
    body = membership.message(email, identifier, actions.MAGIC)
    link, = re.findall(r"https?://\S+", body)
    match = re.fullmatch(r"http://127\.0\.0\.1:3000/magic-link\?token=([A-Za-z0-9_-]{43})", link)
    require(match, "Link MAGIC local incorect.")
    return link, match[1], identifier


def check_destination(action):
    if action == NEW_LINK:
        nodes = actions.magic_form("")
        require(actions.button(nodes, actions.MAGIC_SEND).get("enabled") == "true",
                "M029 nu permite solicitarea unui link.")
    else:
        title, nodes = intents.wait_for(local, "TextView", login.TITLE)
        fields = rotation.fields(nodes)
        require(title.get("text") == login.TITLE
                and [n.get("content-desc") for n in fields] == ["Email", "Parolă"]
                and all(n.get("enabled") == "true" and n.get("text") == "" for n in fields)
                and fields[1].get("password") == "true"
                and actions.button(nodes, actions.LOGIN).get("enabled") == "true"
                and not any(n.get("text") == actions.BANNER for n in nodes),
                "M018 nu afișează formularul gol de conectare.")
    actions.active_entry()
    require(not any(n.get("text") == EXPIRED for n in nodes), "M031 încă vizibil.")


def check_expired(nodes, token):
    # Permit only the public copy and controls of the addressless external flow.
    expected = [EXPIRED, EXPLANATION, NEW_LINK, PASSWORD_LOGIN]
    require(sorted(n.get("text") for n in nodes if n.get("text")) == sorted(expected)
            and not rotation.fields(nodes)
            and all(n.get("package") == local.PKG and n.get("password") == "false"
                    and n.get("content-desc", "") in ("", "Sarbato", "Înapoi")
                    and not any(token in v or "@" in v for v in n.attrib.values()) for n in nodes),
            "Conținut neașteptat în M031 fără adresă.")
    require(any(n.get("class") == "android.widget.ImageButton" and n.get("content-desc") == "Înapoi"
                and n.get("enabled") == n.get("clickable") == "true" for n in nodes),
            "Înapoi indisponibil.")
    for label in (NEW_LINK, PASSWORD_LOGIN):
        button = actions.button(nodes, label)
        require(button.get("text") == label and button.get("enabled") == button.get("clickable") == "true",
                "Acțiune M031 indisponibilă.")


def foreground(resumed, instance):
    require(instance and resumed() == instance, "Instanța M031 nu este activă.")
    qa.ime.ime(False)
    focus = [line for line in local.shell("dumpsys", "window").splitlines() if b"mCurrentFocus=" in line]
    require(len(focus) == 1 and b"mCurrentFocus=Window{" in focus[0]
            and b" " + share.TARGET.encode() + b"}" in focus[0], "Fereastra M031 nu are focus.")


def capture_first(path, token, resumed, instance):
    # Keep the PNG in RAM until both sides of the capture pass the checks.
    require(path.suffix.lower() == ".png", "Este necesară o cale PNG.")
    share.check_history(token)
    check_expired(local.snapshot(), token)
    foreground(resumed, instance)
    png = local.adb("exec-out", "screencap", "-p")
    foreground(resumed, instance)
    check_expired(local.snapshot(), token)
    require(png.startswith(b"\x89PNG\r\n\x1a\n") and png[12:16] == b"IHDR"
            and int.from_bytes(png[16:20], "big") == 500 and int.from_bytes(png[20:24], "big") == 1055,
            "PNG diferit de profilul 500×1055.")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as output:
        output.write(png)


def recreated(listener, token, resumed, previous, mode):
    deadline = monotonic() + 12
    while monotonic() < deadline:
        current = resumed()
        if current and current != previous:
            break
        sleep(.15)
    else:
        raise rotation.Failure("Activitatea nu s-a recreat.")
    require(current[0] == previous[0] and local.shell("cmd", "uimode", "night").split()[-1:] == [mode],
            "Proces sau temă incorectă la recreare.")
    _, nodes = intents.wait_for(local, "TextView", EXPIRED)
    check_expired(nodes, token)
    foreground(resumed, current)
    qa.no_saved_session()
    actions.quiet(listener)
    return current, nodes


def first_open(listener, token):
    global stage
    reopen = membership.recheck.load("android-verification-reopen")
    require(reopen.local.SERIAL == local.SERIAL and reopen.link.TARGET == share.TARGET,
            "Țintă de recreare incorectă.")
    original = reopen.resumed()
    foreground(reopen.resumed, original)
    capture = os.environ.get("SARBATO_M031_CAPTURE")
    if capture:
        stage = "captură opțională M031 fără adresă"
        capture_first(Path(capture), token, reopen.resumed, original)
    stage = "recreare M031 prin temă întunecată"
    try:
        local.shell("cmd", "uimode", "night", "yes")
        dark, _ = recreated(listener, token, reopen.resumed, original, b"yes")
    finally:
        # rotation.preflight() only accepts the light profile.
        local.shell("cmd", "uimode", "night", "no")
        require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"], "Tema nu s-a restaurat.")
    stage = "M031 după restaurarea temei luminoase"
    _, nodes = recreated(listener, token, reopen.resumed, dark, b"no")
    return nodes


def exercise(listener, link, token, action):
    global stage
    session = magic.ExchangeSession(listener)
    try:
        stage = "partajare privată și confirmare explicită M030"
        magic.confirm(session, link, token)
        stage = "POST unic și refuz real 410 TOKEN_EXPIRED"
        problem = qa.exchange(session, magic.EXCHANGE, {"token": token}, 410)
        require(problem.get("status") == 410 and problem.get("code") == "TOKEN_EXPIRED"
                and not session.cookie, "Expirare neconfirmată.")
        stage = "M031 din link extern"
        _, nodes = intents.wait_for(local, "TextView", EXPIRED, timeout=20)
        check_expired(nodes, token)
        qa.no_saved_session()
        actions.quiet(listener)
        if action == NEW_LINK:
            nodes = first_open(listener, token)
        stage = "M031 → M029 gol" if action == NEW_LINK else "M031 → M018"
        rotation.tap(actions.button(nodes, action))
        check_destination(action)
        qa.no_saved_session()
        actions.quiet(listener)
    finally:
        try:
            if session.cookie:
                session.revoke()
        finally:
            session.cookie = None
            share.check_history(token)


def consume(path):
    global stage
    stage = "fișier privat și vârsta livrării"
    email, created, info = fixture(path)
    if datetime.now(timezone.utc) < ready_at(created):
        stage = f"prea devreme, reia --consume după {ready_at(created).isoformat()} (UTC)"
        raise rotation.Failure(stage)
    require(not os.getenv("ADB_TRACE") and local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == share.local.SERIAL == "emulator-5580"
            and actions.rotation is magic.p.rotation is qa.rotation is rotation,
            "Configurație localQa incorectă.")
    stage = "recitire Mailpit după expirare"
    link, token, identifier = expired_link(email, created)
    stage = "NestJS privat și preflight localQa"
    with membership.private_api():
        rotation.preflight()
        require(float(local.shell("settings", "get", "system", "font_scale")) == 1,
                "Profilul M031 cere font 1.")
        qa.no_saved_session()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            try:
                # NestJS checks expiry before consumption. Each independent branch
                # starts from a fresh private share of the same expired message.
                for action in (NEW_LINK, PASSWORD_LOGIN):
                    exercise(listener, link, token, action)
                    require(delivery(email) == (identifier, created), "Livrare suplimentară.")
                    actions.quiet(listener)
            finally:
                login.stop_localqa()
    stage = "curățare fișier privat"
    require(os.path.samestat(info, os.lstat(path)), "Fișierul de pregătire s-a schimbat.")
    os.unlink(path)
    print("PASS M031 — două confirmări explicite, câte un POST 410 TOKEN_EXPIRED, "
          "M031 fără adresă păstrat la recreare în ambele teme, M029 gol și M018, "
          "fără sesiune sau email suplimentar.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    if sys.argv[1:] != ["--prepare"] and not (len(sys.argv) == 3 and sys.argv[1] == "--consume"):
        sys.exit("Utilizare — android-magic-expired.py --prepare | --consume FIȘIER")
    try:
        if sys.argv[1:] == ["--prepare"]:
            prepare()
        else:
            consume(sys.argv[2])
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M031 — {stage} ({type(error).__name__})")
