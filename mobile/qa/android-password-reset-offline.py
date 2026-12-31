#!/usr/bin/env python3
"""M034 localQa — întrerupere locală în cursul salvării, fără răspuns HTTP."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import secrets
import select
import signal
import sys
from threading import Timer
from time import monotonic, sleep
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("reset", Path(__file__).with_name("android-password-reset-api.py"))
reset = module_from_spec(spec)
spec.loader.exec_module(reset)
local, rotation, qa, require = reset.local, reset.rotation, reset.qa, reset.require
share = reset.share
UNCERTAIN = "Nu am putut confirma schimbarea parolei. Verifică emailul înainte de a încerca din nou."
ICONS = {"Înapoi", "Arată parola", "Arată confirmarea parolei"}
stage = "precondiții localQa"


def activity():
    dump = local.shell("dumpsys", "activity", share.TARGET)
    blocks = [b for b in re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
              if b.startswith(share.TARGET.encode() + b" ") and b"mResumed=true" in b]
    if not blocks:
        return None
    pid = re.search(rb"\bpid=(\d+)", blocks[0])
    instance = re.search(rb"Local Activity ([0-9a-fA-F]+) State:", blocks[0])
    require(len(blocks) == 1 and pid and instance, "Activitate M034 ambiguă.")
    return pid[1], instance[1]


def form(nodes, size, *, busy):
    texts = [" ".join(n.get("text", "").split()) for n in nodes]
    require(reset.TITLE in texts and reset.SUCCESS not in texts and reset.INVALID not in texts
            and texts.count(UNCERTAIN) == int(not busy), "Rezultat prematur sau mesaj incorect.")
    icons = [n for n in nodes if n.get("class") == "android.widget.ImageButton"]
    enabled = "false" if busy else "true"
    require(len(icons) == 3 and {n.get("content-desc") for n in icons} == ICONS
            and all(n.get("enabled") == enabled and (busy or n.get("clickable") == "true")
                    for n in icons), "Stare incorectă la săgeată sau la comenzile de afișare.")
    buttons = [n for n in nodes if n.get("class") == "android.widget.Button"]
    require([n.get("text") for n in buttons] == [reset.BUSY if busy else reset.SAVE],
            "Acțiune M034 incorectă.")
    if not busy:
        reset._form(nodes, (size, size), bool(size))
        return
    fields = rotation.fields(nodes)
    require(buttons[0].get("enabled") == "false"
            and [n.get("content-desc") for n in fields] == list(reset.FIELDS)
            and all(n.get("enabled") == "false" and n.get("password") == "true"
                    and n.get("text") in {glyph * size for glyph in "•●*"} for n in fields),
            "Formular activ, nemascat sau cu valori de lungime incorectă.")


def recreate(original, deadline):
    local.shell("cmd", "uimode", "night", "yes")
    while monotonic() < deadline:
        current = activity()
        if current and current != original:
            require(current[0] == original[0] and local.shell("cmd", "uimode", "night").split()[-1:] == [b"yes"],
                    "Proces schimbat sau temă neconfirmată.")
            return current
        sleep(.15)
    raise TimeoutError("Activitatea nu s-a recreat la timp.")


def launcher_package():
    launcher = local.shell("cmd", "package", "resolve-activity", "--brief", "-a",
                           "android.intent.action.MAIN", "-c", "android.intent.category.HOME")
    package = launcher.strip().splitlines()[-1].split(b"/", 1)[0]
    require(re.fullmatch(rb"[A-Za-z0-9_.]+", package) and package != local.PKG.encode(),
            "Launcher Android neconfirmat.")
    return package


def leave_with_home(original, deadline, package):
    # ShareTestActivity folosește NO_HISTORY. HOME poate elimina complet activitatea.
    local.shell("input", "keyevent", "KEYCODE_HOME")
    marker = b"Local Activity " + original[1] + b" State:"
    while monotonic() < deadline:
        tasks = local.shell("dumpsys", "activity", "activities")
        focused = any(b"mCurrentFocus=Window{" in line and b" " + package + b"/" in line
                      for line in tasks.splitlines())
        if focused and b"ActivityRecord{" in tasks:
            if not any(b"Hist" in line and share.TARGET.encode() in line for line in tasks.splitlines()):
                return "închisă"
            dump = local.shell("dumpsys", "activity", share.TARGET)
            if any(marker in block and b"mStopped=true" in block and b"mResumed=true" not in block
                   for block in re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]):
                return "oprită"
        sleep(.15)
    raise TimeoutError("Trecerea în fundal nu s-a confirmat.")


def interrupt(listener, button, marker, password, case):
    global stage
    stage = f"{case} — activitate și tastatură înainte de POST"
    original = current = activity()
    require(original, "Activitate inactivă.")
    # Gboard can report mInputShown=true with only a gesture strip and a
    # connected hardware keyboard. Check the actual IME bounds before tapping.
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        reset.login.roles.key("BACK")
        sleep(.4)
    qa.ime.ime(False)
    require(activity() == original and not 0 < qa.ime.ime_top() < 1025,
            "Activitate schimbată sau tastatură vizibilă.")
    nodes = rotation.snapshot()
    _, button = reset._form(nodes, (len(password), len(password)), True)
    if case == "HOME":
        launcher = launcher_package()
    reset.actions.quiet(listener)
    stage = f"{case} — POST local"
    listener.settimeout(5)
    deadline = monotonic() + 11  # SarbatoApi.readTimeout = 12 s.
    rotation.tap(button)
    client, _ = listener.accept()
    with client:
        # Închidem la termen chiar dacă citirea ierarhiei Android se blochează.
        timer = Timer(max(0, deadline - monotonic()), client.close)
        timer.start()
        try:
            client.settimeout(2)
            header, data = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
            require(header.startswith(b"POST /api/v1/auth/password-resets HTTP/")
                    and not re.search(rb"(?im)^(cookie|authorization|x-csrf-token):", header)
                    and data == {"token": marker, "password": password}, "Contract POST incorect.")
            del header, data
            stage = f"{case} — controale blocate"
            form(rotation.snapshot(), len(password), busy=True)
            require(activity() == original, "Instanță inițială schimbată.")
            stage = f"{case} — cerere suspendată"
            if case == "HOME":
                current = leave_with_home(original, deadline, launcher)
            else:
                local.shell("input", "keyevent", "KEYCODE_BACK")
                sleep(.35)
                require(activity() == original, "Înapoi a închis M034 în timpul salvării.")
                if case == "recreare":
                    current = recreate(original, deadline)
                form(rotation.snapshot(), 0 if case == "recreare" else len(password), busy=True)
                require(activity() == current, "Activitatea nu a rămas în așteptare.")
            require(not select.select([listener, client], [], [], 0)[0],
                    "Cerere suplimentară, date noi sau conexiune închisă prematur.")
        finally:
            timer.cancel()
    require(monotonic() < deadline, "Întreruperea nu se poate distinge de timeout.")
    return current


def exercise(listener, case):
    global stage
    stage = f"{case} — deschidere"
    marker = secrets.token_urlsafe(32)
    nodes = reset.open_reset(listener, share.ORIGIN + "/reset-password?token=" + marker)
    stage = f"{case} — completare"
    button, password = reset.fill_reset(listener, nodes)
    current = interrupt(listener, button, marker, password, case)
    stage = f"{case} — după închiderea fără răspuns"
    reset.actions.quiet(listener)
    if case == "HOME":
        require(activity() is None, "M034 a revenit automat în prim-plan.")
        result = f"activitate {current} în fundal"
    else:
        _, nodes = reset.intents.wait_for(local, "TextView", UNCERTAIN)
        size = 0 if case == "recreare" else len(password)
        form(nodes, size, busy=False)
        require(activity() == current, "Rezultat primit în altă instanță.")
        result = "mesaj incert, controale reactive, câmpuri " + ("mascate și păstrate" if size else "goale")
    stage = f"{case} — confidențialitate și absența retrimiterii"
    share.check_history(marker)
    share.check_history(password)
    qa.no_saved_session()
    reset.actions.quiet(listener)
    if case == "HOME":
        require(activity() is None, "Relansare neașteptată după întrerupere.")
    print(f"PASS M034 — {case}, un POST oprit local, {result}, fără retry automat sau sesiune.", flush=True)


def run():
    # Preflight-ul comun verifică infrastructura. Nu folosim conturi, mesaje sau schimburi cu API-ul.
    with reset.private_relay() as listener:
        exercise(listener, "Înapoi")
        exercise(listener, "HOME")
        try:
            exercise(listener, "recreare")
        finally:
            local.shell("cmd", "uimode", "night", "no")
            require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"],
                    "Tema inițială nu a fost restaurată.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-password-reset-offline.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        import traceback
        location = " ".join(f"{Path(f.filename).name}#{f.lineno}"
                            for f in traceback.extract_tb(error.__traceback__)[-4:])
        sys.exit(f"FAIL M034 — {stage} ({type(error).__name__}, {location})")
