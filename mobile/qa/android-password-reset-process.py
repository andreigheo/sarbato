#!/usr/bin/env python3
"""M034 localQa — restaurare după HOME și am kill, fără salvare sau capturi."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("new_password", Path(__file__).with_name("android-new-password.py"))
p = module_from_spec(spec)
spec.loader.exec_module(p)
links = p.preview.load("password-reset-links")
ui, login, share = p.ui, p.preview.tabs.layout, links.share
PKG, TARGET = share.PKG, share.TARGET
VIEW = (*links.VIEW, "-p", PKG, *links.DATA)
TITLE = "Resetarea a fost întreruptă."
INFO = "Verifică emailul. Dacă parola nu s-a schimbat, redeschide ultimul link sau cere unul nou."
NEW = "Cere un link nou"
stage = "precondiții"


class Failure(Exception):
    pass


def check(ok, reason):
    if not ok:
        raise Failure(reason)


def pid():
    return ui.shell(f"pidof {PKG} || test $? -eq 1")


def history():
    # Identitatea ActivityRecord aparține sistemului și supraviețuiește procesului aplicației.
    dump = ui.shell("dumpsys", "activity", "activities")
    rows = re.findall(r"(?m)^[ \t]*(?:\*[ \t]+)?Hist\s*#(\d+):\s*ActivityRecord\{(\w+)\s+u\d+\s+"
                      r"(\S+)\s+t(\d+)\b", dump)
    check(rows, "Istoricul taskurilor nu poate fi identificat.")
    return rows


def record(rows, expected=None):
    matches = [row for row in rows if row[2] == TARGET]
    check(len(matches) == 1, "Taskul M034 lipsește sau există mai multe activități de link.")
    index, token, _, task = matches[0]
    check(index == "0" and sum(row[3] == task for row in rows) == 1, "M034 nu este singură în task.")
    if expected:
        check(task == expected[0], "Android a deschis un task diferit. Restaurare neconfirmată.")
        check(token == expected[1], "ActivityRecord înlocuit în același task. Restaurare neconfirmată.")
    return task, token


def start(flags):
    # Nici -S, nici NO_HISTORY. MULTIPLE_TASK este permis numai la prima deschidere.
    check("Status: ok" in ui.shell("am", "start", "-W", "-f", flags, *VIEW),
          "Android nu a deschis linkul sintetic localQa.")


def draft(original):
    links.screen(True)
    value = p.secret()
    nodes = ui.snapshot()
    for label in p.EYES:
        field = p.privacy.control(nodes, "EditText", label)
        check(field["password"] == "true" and not field["text"] and p.ime.reachable(nodes, field),
              "Editorul inițial nu este gol, mascat și accesibil.")
        p.roles.click(field)
        field = p.privacy.control(ui.snapshot(), "EditText", label)
        check(field["focused"] == field["password"] == "true" and not field["text"]
              and p.windows.foreground() == TARGET and p.activity() == original, "Focus incorect la editare.")
        p.type_focused(value)
        nodes = ui.snapshot()
    fields = p.rotation.fields(nodes)
    check([f["content-desc"] for f in fields] == list(p.EYES)
          and all(f["password"] == "true" and f["text"] in {c * len(value) for c in "•●*"} for f in fields)
          and p.privacy.control(nodes, "Button", p.SAVE)["clickable"] == "true",
          "Ciorna completă și mascată nu s-a confirmat înainte de HOME.")


def stop_background(original, identity):
    process, instance = original
    check(p.windows.foreground() == TARGET and p.activity() == original, "M034 nu mai este activă.")
    p.roles.key("HOME")
    marker = "Local Activity " + instance.decode() + " State:"
    deadline = monotonic() + 7
    while monotonic() < deadline:
        dump = ui.shell("dumpsys", "activity", TARGET)
        blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
        if "mResumed=true" not in dump and any(
                b.startswith(TARGET + " ") and marker in b and "mStopped=true" in b and "mResumed=false" in b
                for b in blocks):
            break
        sleep(.2)
    else:
        raise Failure("HOME nu a păstrat instanța oprită în fundal. Nu execut am kill.")
    record(history(), identity)
    focus = p.windows.foreground()
    check(focus and not focus.startswith(PKG + "/") and pid() == process.decode(),
          "Fundal sau proces localQa neconfirmat. Nu execut am kill.")
    ui.shell("am", "kill", "--user", "current", PKG)
    deadline = monotonic() + 8
    while pid():
        check(monotonic() < deadline, "Android nu a oprit procesul localQa.")
        sleep(.2)
    record(history(), identity)


def resume(identity):
    check(not pid(), "Procesul a repornit înainte de recuperarea taskului.")
    record(history(), identity)
    # Încercăm întâi să readucem exclusiv taskul identificat, fără un Intent nou.
    try:
        ui.shell("am", "task", "focus", identity[0])
    except subprocess.CalledProcessError:
        pass  # Unele versiuni Android nu expun această comandă.
    method = "task focus"
    deadline = monotonic() + 2
    while not pid() and monotonic() < deadline:
        sleep(.15)
    if not pid():
        record(history(), identity)
        method = "VIEW"
        start("0x10000000")  # NEW_TASK poate readuce taskul existent. Nu forțăm o instanță nouă.
    deadline = monotonic() + 10
    while p.windows.foreground() != TARGET:
        check(monotonic() < deadline, "Taskul exclus din Recente nu a revenit în prim-plan.")
        sleep(.2)
    record(history(), identity)
    return method


def interrupted():
    nodes = ui.snapshot()
    texts = [n["text"] for n in nodes if n["class"] == "android.widget.TextView"]
    buttons = [n for n in nodes if n["class"] == "android.widget.Button"]
    check(not p.rotation.fields(nodes) and texts == [TITLE, INFO],
          "Lipsește mesajul de întrerupere sau au revenit editoarele.")
    check([n["text"] for n in buttons] == [NEW, ui.LOGIN]
          and all(n["enabled"] == "true" and p.ime.reachable(nodes, n) for n in buttons),
          "Acțiuni de recuperare incorecte.")
    allowed = {"", TITLE, INFO, NEW, ui.LOGIN, p.BRAND, p.BACK}
    check(all(n[key] in allowed for n in nodes for key in ("text", "content-desc")),
          "Conținut neașteptat după restaurare.")
    return buttons[1]


def exercise(guard, before):
    global stage
    stage = "VIEW în task separat"
    start("0x18000000")  # NEW_TASK | MULTIPLE_TASK
    identity = record(history())
    check(all(row[3] != identity[0] for row in before), "Taskul inițial a fost reutilizat.")
    original = p.activity()
    stage = "ciornă sintetică fără salvare"
    draft(original)
    share.quiet(guard)
    stage = "HOME și oprire localQa"
    stop_background(original, identity)
    share.quiet(guard)
    stage = "restaurare în taskul inițial"
    method = resume(identity)
    current = p.activity()
    check(current[0] != original[0] and pid() == current[0].decode(), "Proces nou neconfirmat.")
    stage = "mesaj de întrerupere fără formular"
    button = interrupted()
    share.quiet(guard)
    share.qa.no_saved_session()
    record(history(), identity)
    check(p.activity() == current and p.windows.foreground() == TARGET, "Activitatea restaurată s-a schimbat.")
    stage = "Conectează-te → M018 gol"
    p.roles.click(button)
    _, items, _ = login.frame()
    check({login.EMAIL, login.PASSWORD, login.EYE, ui.LOGIN} <= items.keys()
          and p.windows.foreground() == p.roles.ENTRY and pid() == current[0].decode(),
          "Formularul gol de conectare nu s-a deschis în procesul restaurat.")
    share.quiet(guard)
    share.qa.no_saved_session()
    return identity[0], method


def run():
    check(not os.getenv("ADB_TRACE") and PKG == ui.PKG == p.local.PKG == share.local.PKG == "ro.sarbato.mobile.localqa"
          and ui.SERIAL == p.local.SERIAL == share.local.SERIAL == p.windows.SERIAL == "emulator-5580"
          and links.VALID == p.URL == "http://127.0.0.1:3000/reset-password?token=M034_" + "aZ9-" * 9 + "QA",
          "Țintă sau marker sintetic incorect.")
    p.privacy.preflight()
    check(ui.display() == p.preview.tabs.BASE and not p._access.bound(), "Profil inițial incorect.")
    share.qa.no_saved_session()
    before = history()
    check(not any(row[2] == TARGET for row in before), "Există deja o activitate de link localQa.")
    # Detector pasiv pe loopback. Niciun accept, răspuns HTTP sau acces la backend.
    with socket.create_server(("127.0.0.1", 0)) as guard, share.rotation.reverse(guard.getsockname()[1]):
        try:
            task, method = exercise(guard, before)
        finally:
            ui.shell("am", "force-stop", PKG)
            share.quiet(guard)
    p.privacy.offline()
    print(f"PASS M034 — {method}, proces nou în taskul {task}, același ActivityRecord, "
          "resetare întreruptă fără editoare, M018 gol, zero conexiuni API sau sesiuni.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-password-reset-process.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Failure, share.rotation.Failure) as error:
        sys.exit(f"FAIL M034 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M034 — {stage} — {type(error).__name__}")
