#!/usr/bin/env python3
"""M047 localQa — dublu tap, un singur POST real de verificare, fără retrimitere sau Mailpit."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import secrets
import signal
import socket
import struct
import sys
from time import sleep
from urllib.parse import quote

sys.dont_write_bytecode = True
from android_profiles import _layout as ui

# Refolosim identificarea instanței și același android-verification-link.py.
spec = spec_from_file_location("pending", Path(__file__).with_name("android-verification-link-pending.py"))
pending = module_from_spec(spec)
spec.loader.exec_module(pending)
link, privacy = pending.link, pending.privacy
qa, local, rotation, require = link.qa, link.local, link.rotation, link.require

ADDRESS = "probe@example.test"
NOTICE = "Folosește cel mai recent email pentru această adresă."
ERROR = "Linkul nu este valid sau a expirat. Cere un email nou."
RETRY = "Retrimite mesajul"
BACK = "Înapoi"


def rejected_page():
    nodes = local.snapshot()
    labels = (local.VERIFY_TITLE, NOTICE, ADDRESS, RETRY, ERROR, BACK)
    allowed = {"", "Sarbato", *labels}
    require(nodes and not rotation.fields(nodes) and all(
        n.get("package") == link.PKG and n.get("password") != "true"
        and n.get("text", "") in allowed and n.get("content-desc", "") in allowed
        for n in nodes), "Captură refuzată — conținut neașteptat în ecranul respins.")
    visible = [n for n in nodes if n.get("text")]
    require(tuple(n.get("text") for n in visible) == labels,
            "Instrucțiune, adresă, mesaj sau acțiuni incorecte după refuz.")
    bottom = 0
    for node in visible:
        button = node.get("text") in (RETRY, BACK)
        kind = "Button" if button else "TextView"
        left, top, right, end = ui.bounds(node.attrib)
        require(node.get("class") == "android.widget." + kind
                and 0 <= left < right <= 500 and bottom <= top < end <= 1025,
                "Conținut suprapus sau în afara zonei vizibile.")
        if button:
            require(node.get("enabled") == node.get("clickable") == "true",
                    "Acțiune indisponibilă după refuz.")
        bottom = end
    require(b"mInputShown=false" in local.shell("dumpsys", "input_method"),
            "Captură refuzată — tastatura este vizibilă.")
    return pending.activity()


def double_confirm(listener, confirm, marker):
    x, y = link.intents.center(confirm)
    qa.quiet(listener)
    # Răspunsul real poate ajunge între apăsări. Releul acceptă un singur POST.
    with ThreadPoolExecutor(max_workers=1) as pool:
        response = pool.submit(qa.exchange, listener, "email-verifications",
                               {"email": ADDRESS, "token": marker}, 400)
        local.shell(f"input tap {x} {y} && input tap {x} {y}")
        problem = response.result()
    require(problem.get("code") == "TOKEN_INVALID", "Se aștepta HTTP 400 TOKEN_INVALID.")
    qa.quiet(listener)


def capture(listener, previous=None):
    # La schimbarea acțiunii, butonul rămâne inactiv 300 ms.
    link.intents.wait_for(local, "Button", RETRY)
    qa.no_saved_session()
    qa.quiet(listener)
    current = rejected_page()
    if previous:
        require(current[0] == previous[0] and current[1] != previous[1]
                and local.shell("cmd", "uimode", "night").split()[-1:] == [b"yes"],
                "Recrearea în același proces nu s-a confirmat.")
    png = local.adb("exec-out", "screencap", "-p")
    require(png.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", png[16:24]) == (500, 1055),
            "Captură PNG invalidă sau rezoluție incorectă.")
    require(rejected_page() == current, "Activitatea s-a schimbat în timpul capturii.")
    return current, png


def run(out):
    require(local.PKG == link.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == privacy.local.SERIAL == "emulator-5580"
            and rotation.API == ("127.0.0.1", 4000) and link.ORIGIN == "http://127.0.0.1:3000"
            and not os.getenv("ADB_TRACE"), "Este necesar localQa pe Sarbato fără ADB_TRACE.")
    privacy.preflight()
    require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"],
            "Este necesar night no la pornire.")
    qa.no_saved_session()
    paths = (out / "retry.png", out / "retry-recreated.png")
    out.mkdir(parents=True, exist_ok=True)
    require(not any(p.exists() or p.is_symlink() for p in paths), "Capturile există deja.")
    marker = secrets.token_urlsafe(32)
    with socket.create_server(("127.0.0.1", 0), backlog=2) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        try:
            link.private_share(link.ORIGIN + "/verify-email?token=" + marker + "&email=" + quote(ADDRESS, safe=""))
            confirm = link.preview(ADDRESS)
            link.check_history(marker)
            double_confirm(listener, confirm, marker)
            original, first = capture(listener)
            # ShareTestActivity folosește NO_HISTORY. HOME ar închide activitatea.
            local.shell("cmd", "uimode", "night", "yes")
            sleep(.8)
            _, second = capture(listener, original)
            link.check_history(marker)
            qa.quiet(listener)
        finally:
            try:
                local.shell("am", "force-stop", link.PKG)
            finally:
                local.shell("cmd", "uimode", "night", "no")
        qa.quiet(listener)
    qa.no_saved_session()
    link.check_history(marker)
    for path, png in zip(paths, (first, second)):
        with path.open("xb") as file:
            file.write(png)
    print("PASS M047 — dublu tap, un singur POST, HTTP 400 TOKEN_INVALID, stare păstrată la recreare, "
          "fără sesiune sau retrimitere, două PNG 500×1055.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(parser.parse_args().out)
    except (rotation.Failure, privacy.Failure, link.intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M047 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M047 — întrerupere sau infrastructură locală indisponibilă.")
