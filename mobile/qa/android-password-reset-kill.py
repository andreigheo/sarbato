#!/usr/bin/env python3
"""M034 localQa — proces oprit în timpul unui POST local, fără răspuns sau upstream."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import select
import signal
import socket
import sys
from time import monotonic, sleep
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("process", Path(__file__).with_name("android-password-reset-process.py"))
process = module_from_spec(spec)
spec.loader.exec_module(process)
p, check, share = process.p, process.check, process.share
offline = p.preview.load("password-reset-offline")
reset, rotation, qa = offline.reset, offline.rotation, offline.qa
stage = "precondiții"


def kill_pending(listener, client, original, identity, deadline):
    # Verificăm socketul inclusiv după HOME, imediat înainte de am kill.
    def held():
        check(monotonic() < deadline and not select.select([listener, client], [], [], 0)[0],
              "POST închis, repetat sau prea aproape de timeout.")

    held()
    check(offline.activity() == original and p.windows.foreground() == share.TARGET,
          "Instanța M034 a fost înlocuită.")
    p.roles.key("HOME")
    marker = b"Local Activity " + original[1] + b" State:"
    while True:
        held()
        dump = offline.local.shell("dumpsys", "activity", share.TARGET)
        if b"mResumed=true" not in dump and any(
                block.startswith(share.TARGET.encode() + b" ") and marker in block
                and b"mStopped=true" in block and b"mResumed=false" in block
                for block in re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]):
            break
        sleep(.15)
    process.record(process.history(), identity)
    focus = p.windows.foreground()
    check(focus and not focus.startswith(share.PKG + "/") and process.pid() == original[0].decode(),
          "Procesul localQa nu este confirmat în fundal.")
    held()
    p.ui.shell("am", "kill", "--user", "current", share.PKG)
    while process.pid():
        check(monotonic() < deadline, "Procesul a supraviețuit până la termen.")
        sleep(.1)
    ready = select.select([listener, client], [], [], max(0, deadline - monotonic()))[0]
    check(ready == [client], "Cerere repetată sau socket neînchis după oprirea procesului.")
    try:
        check(client.recv(1) == b"", "Date suplimentare pe conexiunea inițială.")
    except ConnectionResetError:
        pass  # Procesul a dispărut. Sunt posibile atât FIN, cât și RST.
    check(monotonic() < deadline, "Întreruperea nu se poate distinge de timeout.")


def exercise(listener, before):
    global stage
    stage = "VIEW sintetic și formular M034"
    process.start("0x18000000")
    identity = process.record(process.history())
    check(all(row[3] != identity[0] for row in before), "Taskul nu este nou.")
    original = offline.activity()
    check(original and p.windows.foreground() == share.TARGET, "M034 inactiv.")
    _, nodes = reset.intents.wait_for(offline.local, "TextView", reset.TITLE)
    reset._editors()
    _, password = reset.fill_reset(listener, nodes)
    if b"mInputShown=true" in offline.local.shell("dumpsys", "input_method"):
        p.roles.key("BACK")
    qa.ime.ime(False)
    _, button = reset._form(rotation.snapshot(), (len(password),) * 2, True)
    check(offline.activity() == original and p.windows.foreground() == share.TARGET
          and not 0 < qa.ime.ime_top() < 1025, "Formular sau tastatură instabilă.")
    share.quiet(listener)

    stage = "POST unic fără răspuns"
    listener.settimeout(5)
    deadline = monotonic() + 11  # SarbatoApi.readTimeout = 12 s.
    rotation.tap(button)
    client, _ = listener.accept()
    with client:
        client.settimeout(2)
        header, data = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        check(header.startswith(b"POST /api/v1/auth/password-resets HTTP/")
              and not re.search(rb"(?im)^(cookie|authorization|x-csrf-token):", header)
              and data == {"token": p.MARKER, "password": password}, "Contract POST incorect.")
        del header, data
        offline.form(rotation.snapshot(), len(password), busy=True)
        stage = "HOME și am kill înainte de timeout"
        kill_pending(listener, client, original, identity, deadline)

    stage = "restaurare fără formular sau retrimitere"
    share.quiet(listener)
    method = process.resume(identity)
    current = offline.activity()
    check(current and current[0] != original[0] and process.pid() == current[0].decode(),
          "Proces nou neconfirmat.")
    process.interrupted()
    share.qa.no_saved_session()
    # VIEW conține doar marcajul public. Parola generată rămâne exclusiv în RAM.
    share.check_history(password)
    process.record(process.history(), identity)
    check(offline.activity() == current and p.windows.foreground() == share.TARGET,
          "Ecranul restaurat nu a rămas activ.")
    share.quiet(listener)
    return identity[0], method


def run():
    check(not os.getenv("ADB_TRACE") and process.PKG == offline.local.PKG == p.ui.PKG == "ro.sarbato.mobile.localqa"
          and p.ui.SERIAL == offline.local.SERIAL == share.local.SERIAL == p.windows.SERIAL == "emulator-5580"
          and process.links.VALID == p.URL == "http://127.0.0.1:3000/reset-password?token=M034_" + "aZ9-" * 9 + "QA",
          "Țintă sau link sintetic incorect.")
    p.privacy.preflight()
    check(p.ui.display() == p.preview.tabs.BASE and not p._access.bound(), "Profil inițial incorect.")
    share.qa.no_saved_session()
    before = process.history()
    check(not any(row[2] == share.TARGET for row in before), "Activitate de link deja deschisă.")
    with socket.create_server(("127.0.0.1", 0)) as listener, rotation.reverse(listener.getsockname()[1]):
        try:
            task, method = exercise(listener, before)
        finally:
            p.ui.shell("am", "force-stop", share.PKG)
            share.quiet(listener)
    p.privacy.offline()
    print(f"PASS M034 — POST suspendat, HOME și proces oprit, {method} în taskul {task}, "
          "resetare întreruptă, fără formular, parolă expusă, sesiune sau retrimitere.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-password-reset-kill.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except process.Failure as error:
        sys.exit(f"FAIL M034 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M034 — {stage} — {type(error).__name__}")
