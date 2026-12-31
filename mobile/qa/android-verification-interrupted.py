#!/usr/bin/env python3
"""M006 — proces oprit în timpul retrimiterii, fără răspuns HTTP sau upstream."""
from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import select
import signal
import socket
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("recover", Path(__file__).with_name("android-verification-recover.py"))
recover = module_from_spec(spec)
spec.loader.exec_module(recover)
local, roles, shell, require = recover.local, recover.roles, recover.shell, recover.require
MARKER = b"POST /api/v1/auth/email-verification-requests HTTP/"
NOTICE = "Nu am putut confirma retrimiterea. Verifică mesajele înainte de a cere alt cod."


def interrupt(listener, button, pid):
    require(not select.select([listener], [], [], 0)[0], "Conexiune înainte de retrimitere.")
    deadline = monotonic() + 11.5  # Dinaintea tapului, sub readTimeout de 12 s.
    roles.click(button)
    listener.settimeout(4)
    client, _ = listener.accept()
    with client:
        # Citim strict prefixul, inclusiv când este fragmentat. Nu citim corpul.
        offset = 0
        while offset < len(MARKER):
            client.settimeout(max(.01, min(2, deadline - monotonic())))
            part = client.recv(len(MARKER) - offset)
            require(part and MARKER.startswith(part, offset), "Marker POST incorect sau incomplet.")
            offset += len(part)

        # Păstrăm conexiunea deschisă, fără răspuns, până la dispariția procesului.
        roles.key("HOME")
        while monotonic() < deadline - 1:
            state = shell("dumpsys", "activity", roles.ENTRY)
            if "mResumed=false" in state and "mStopped=true" in state:
                break
            sleep(.15)
        else:
            raise RuntimeError("Activitatea nu s-a oprit în fundal în timp util.")
        require(shell("pidof", recover.PKG) == pid.decode() and monotonic() < deadline - .5,
                "Proces schimbat sau termen depășit. Nu execut am kill.")
        shell("am", "kill", "--user", "current", recover.PKG)
        while monotonic() < deadline:
            if not shell(f"pidof {recover.PKG} || true") and monotonic() < deadline:
                return
            sleep(.15)
        raise RuntimeError("Oprirea procesului înainte de timeout nu s-a confirmat.")


def main():
    require(local.PKG == recover.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580", "Țintă incorectă.")
    recover.privacy.preflight()
    require(recover.ui.display() == ("500x1055", "200", "1.0", "no", False), "Profil inițial incorect.")
    with redirect_stdout(None):
        recover.open_page()
    recover.privacy.offline()
    with socket.create_server(("127.0.0.1", 0), backlog=2) as listener, \
            recover.rotation.reverse(listener.getsockname()[1]):
        pid, _ = recover.type_partial()
        original = recover.task()
        _, resend, timer = local.verification(local.snapshot())
        require(not timer, "Retrimitere indisponibilă.")
        interrupt(listener, resend.attrib, pid)
        require("Status: ok" in shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
        new_pid, _ = recover.restored()
        require(new_pid != pid and recover.task() == original, "Proces nou în taskul inițial neconfirmat.")
        nodes = recover.ui.snapshot()
        message = recover.ui.find(nodes, "TextView", NOTICE)
        scroll = recover.ui.find(nodes, "ScrollView")
        require(message and message["text"] == NOTICE and scroll
                and roles.inside(message, recover.ui.bounds(scroll)), "Mesaj incert absent sau tăiat.")
        require(not select.select([listener], [], [], 2)[0], "Conexiune suplimentară la portul API.")
    recover.privacy.offline()
    print("PASS M006 — un POST întrerupt, proces nou în același task, adresă păstrată, "
          "cod gol, mesaj incert vizibil, fără reconectare.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, recover.rotation.Failure, recover.privacy.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M006 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M006 — test întrerupt sau infrastructură indisponibilă.")
