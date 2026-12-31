#!/usr/bin/env python3
"""M007 • localQa, Mailpit și NestJS pe loopback. Fără browser, clipboard sau capturi.

Expeditorul ShareTestActivity există doar în localQa. Android limitează pornirea
la apelanți cu permisiunea DUMP. Linkul intră prin conducta privată din cache
și pleacă prin EXTRA_TEXT spre componenta explicită, fără chooser ori data.
"""
import argparse
from types import SimpleNamespace
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import select
import shlex
import signal
import socket
import subprocess
import sys
from time import sleep
from urllib.parse import quote, urlsplit

sys.dont_write_bytecode = True
spec = spec_from_file_location("resend", Path(__file__).with_name("android-verification-resend.py"))
qa = module_from_spec(spec)
spec.loader.exec_module(qa)
local, rotation, intents, require = qa.local, qa.rotation, qa.intents, qa.require
PKG = "ro.sarbato.mobile.localqa"
TARGET = PKG + "/ro.sarbato.mobile.VerificationLinkActivity"
ORIGIN = "http://127.0.0.1:3000"
INVALID = "Linkul de verificare nu este valid."
FIFO = "cache/m007-link.fifo"


def original_link():
    # Mailpit only. Never resolve, visit, rewrite or print the URL.
    for _ in range(20):
        ids = local.delivery_ids()
        if ids:
            break
        sleep(1)
    require(len(ids) == 1, "Este necesar exact un mesaj nou de confirmare.")
    body = local.mail("message/" + quote(next(iter(ids)), safe=""))["Text"]
    links = re.findall(r"Confirmă contul: (https?://\S+)", body)
    require(len(links) == 1, "Mesajul nu conține un singur link de verificare.")
    link = links[0]
    uri = urlsplit(link)
    require(uri.scheme == "http" and uri.netloc == "127.0.0.1:3000"
            and uri.path == "/verify-email" and not uri.fragment,
            "Origine sau cale neașteptată. Linkul nu va fi folosit.")
    match = re.fullmatch(r"token=([A-Za-z0-9_-]{43})&email=" + re.escape(quote(local.EMAIL, safe="")),
                         uri.query)
    require(match and link == ORIGIN + "/verify-email?" + uri.query,
            "Format incorect sau alt destinatar în linkul Mailpit.")
    print("PASS M007 — origine Mailpit http://127.0.0.1:3000, destinatar sintetic.", flush=True)
    return link, match[1], ids


def launch(*args):
    result = local.shell("am", "start", "-S", "-W", *args)
    require(b"Status: ok" in result, "Activitatea localQa nu a pornit.")


def private_share(link, *, keep_task=False, separate_task=False, allow_resume=False):
    # Only the constant trigger goes through am. No shell substitution of the URL.
    target = PKG + "/ro.sarbato.mobile.ShareTestActivity"
    require(not allow_resume or not (separate_task or keep_task), "Reluare permisă doar pentru prima sarcină.")
    if separate_task:
        # A previous SEND task has this same root Intent. Starting it again
        # normally just brings that task forward without running the sender.
        require(not keep_task and b"Status: ok" in local.shell(
            "am", "start", "-W", "-f", "0x18000000", "-n", target),
            "Nu a pornit expeditorul într-o sarcină nouă.")
    elif keep_task:
        require(b"Status: ok" in local.shell("am", "start", "-W", "-n", target),
                "Nu a pornit expeditorul în sarcina existentă.")
    elif allow_resume:
        launch("-n", target, "--ez", "allowResume", "true")
    else:
        launch("-n", target)
    # Check type and permissions before opening, then check the opened descriptor
    # again before copying stdin. Never write the link to a regular file.
    writer = f"""
        p={FIFO}
        for i in 1 2 3 4 5 6 7 8 9 10; do
            [ -p "$p" ] && break
            sleep .3
        done
        [ -p "$p" ] && [ ! -L "$p" ] && [ "$(stat -c %a "$p")" = 600 ] || exit 1
        exec 3>"$p" || exit 1
        [ -p /proc/self/fd/3 ] || exit 1
        cat >&3
    """
    command = shlex.join(["run-as", PKG, "timeout", "8", "sh", "-c", writer])
    result = subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T", command],
                            input=(link + "\n").encode("ascii"), stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, timeout=12)
    require(result.returncode == 0, "ShareTestActivity lipsește sau FIFO nu este sigur.")


def check_history(marker):
    # Inspect in memory only. Do not clear the device logs or filter with a secret in argv.
    for args in (("logcat", "-b", "all", "-d", "-v", "raw"),
                 ("dumpsys", "activity", "recents"), ("dumpsys", "activity", "activities")):
        output = local.shell(*args)
        require(output.strip() and marker.encode("ascii") not in output,
                "Nu s-a putut exclude expunerea valorii în logcat sau istoricul Android.")
        del output


def quiet(listener):
    require(not select.select([listener], [], [], .6)[0], "Conexiune API fără confirmare explicită.")


def rejected(listener, case):
    _, nodes = intents.wait_for(local, "TextView", INVALID)
    require(b"mResumed=true" in local.shell("dumpsys", "activity", TARGET),
            f"{case} — VerificationLinkActivity nu este activă.")
    require(not any(n.get("text") == local.VERIFY_CONFIRM for n in nodes),
            f"{case} — un link invalid permite confirmarea.")
    quiet(listener)
    rotation.tap(rotation.label(nodes, "Înapoi"))
    sleep(.5)
    require(b"mResumed=true" not in local.shell("dumpsys", "activity", TARGET),
            f"{case} — Înapoi nu a închis linkul invalid.")
    quiet(listener)
    print(f"PASS M007 — {case}, mesaj invalid, Înapoi, zero conexiuni spre API.", flush=True)


def invalid_links():
    # No component for VIEW. Android must resolve the installed localQa filter.
    # Only the bare path can enter intent.data or the am command line.
    bare = ORIGIN + "/verify-email"
    with socket.create_server(("127.0.0.1", 0)) as listener, rotation.reverse(listener.getsockname()[1]):
        launch("-a", "android.intent.action.VIEW", "-c", "android.intent.category.BROWSABLE",
               "-p", PKG, "-d", bare)
        rejected(listener, "VIEW implicit BROWSABLE fără parametri")
        launch("-n", TARGET, "-a", "android.intent.action.SEND", "-t", "text/plain",
               "--activity-no-history", "--activity-exclude-from-recents",
               "--es", "android.intent.extra.TEXT", bare)
        rejected(listener, "Share fără parametri")
        # Each synthetic link deviates from the accepted format in just one way.
        marker = secrets.token_urlsafe(32)
        sample = bare + "?token=" + marker + "&email=probe%40example.test"
        for case, link in (
            ("port diferit", sample.replace(":3000/", ":3001/")),
            ("token duplicat", sample + "&token=" + marker),
            ("parametru suplimentar", sample + "&extra=1"),
            ("fragment", sample + "#fragment"),
            ("token de 42 de caractere", sample.replace(marker, marker[:-1])),
            ("email invalid", sample.replace("example.test", "example")),
        ):
            private_share(link)
            rejected(listener, "Share — " + case)
        check_history(marker)


def preview(address):
    button, nodes = intents.wait_for(local, "Button", local.VERIFY_CONFIRM)
    texts = {n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"}
    require(local.VERIFY_TITLE in texts and address in texts and not rotation.fields(nodes),
            "M007 nu arată titlul și destinatarul integral.")
    require(b"mResumed=true" in local.shell("dumpsys", "activity", TARGET),
            "Linkul nu a ajuns în VerificationLinkActivity.")
    return button


def probe_sender():
    marker = secrets.token_urlsafe(32)
    address = "probe@example.test"
    with socket.create_server(("127.0.0.1", 0)) as listener, rotation.reverse(listener.getsockname()[1]):
        private_share(ORIGIN + "/verify-email?token=" + marker + "&email=probe%40example.test")
        preview(address)
        quiet(listener)
        check_history(marker)
        local.shell("am", "force-stop", PKG)
        check_history(marker)
    print("PASS M007 — marker sintetic absent din logcat și istoric la verificare.", flush=True)


def confirm_request(listener, token, *, used):
    listener.settimeout(12)
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        request, payload = qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(request.startswith(b"POST /api/v1/auth/email-verifications HTTP/")
                and payload == {"token": token, "email": local.EMAIL},
                "Cererea nu corespunde tokenului și adresei din mesaj.")
        with socket.create_connection(rotation.API, timeout=3) as api:
            api.settimeout(12)
            api.sendall(raw)
            del payload, raw, request
            response, body = qa.forward_json(api, client)
        status = response.split(b" ", 2)[1]
        require(b"\r\nset-cookie:" not in response.lower(), "Cookie neașteptat la verificare.")
        if used:
            require(status == b"400" and body.get("code") == "TOKEN_INVALID",
                    "Tokenul consumat nu a fost respins de NestJS.")
        else:
            require(status == b"200" and body["data"]["verified"] is True, "Confirmare NestJS eșuată.")


def register():
    with rotation.reverse(rotation.API[1]):
        qa.start(local)
        intents.submit(local, intents.DEFAULT)
        return original_link()


def real_share():
    link, token, ids = register()
    for used in (False, True):
        try:
            with socket.create_server(("127.0.0.1", 0)) as listener, rotation.reverse(listener.getsockname()[1]):
                private_share(link)
                button = preview(local.EMAIL)
                check_history(token)
                quiet(listener)
                rotation.tap(button)
                confirm_request(listener, token, used=used)
                if used:
                    _, nodes = intents.wait_for(local, "TextView",
                        "Linkul nu este valid sau a expirat. Cere un email nou.")
                    texts = {n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"}
                    require(local.VERIFY_TITLE in texts and local.EMAIL in texts and "Bine ai revenit" not in texts
                            and b"mResumed=true" in local.shell("dumpsys", "activity", TARGET),
                            "Eroarea nu a rămas vizibilă în ecranul linkului.")
                else:
                    _, form = intents.wait_for(local, "TextView", local.CONFIRMED, timeout=25)
                    local.confirmed_form(form)
                quiet(listener)
                qa.no_saved_session()
                require(local.delivery_ids() == ids, "A apărut alt mesaj de confirmare.")
        finally:
            check_history(token)
        print("PASS M007 — " + ("link consumat, HTTP 400 TOKEN_INVALID, eroare inline, fără sesiune sau email nou."
              if used else "link Mailpit, un POST după apăsare, verified=true, login fără sesiune."), flush=True)


def run(args):
    require(local.PKG == PKG and not os.getenv("ADB_TRACE"), "Este necesar localQa fără ADB_TRACE.")
    if args.invalid_only:
        require(local.adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD greșit.")
        rotation.port_free()
    else:
        rotation.preflight()
    qa.no_saved_session()
    try:
        invalid_links()
        if not args.invalid_only:
            probe_sender()
            real_share()
    finally:
        local.shell("am", "force-stop", PKG)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--invalid-only", action="store_true", help="Doar link invalid, fără creare de cont.")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(args)
    except (rotation.Failure, intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M007 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M007 — test întrerupt sau infrastructură locală indisponibilă.")
