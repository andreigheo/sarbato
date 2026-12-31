"""M035 localQa — restaurare în taskul existent după HOME și am kill."""
import os
import re
import secrets
import subprocess
from time import monotonic, sleep

from android_changed_actions import ADDRESS, BANNER, _isolated


def _record(reset, expected=None, *, active=True):
    # Identificăm EntryActivity din vârful taskului, indiferent de activitatea rădăcină.
    dump = reset.local.shell("dumpsys", "activity", "activities")
    entry = re.escape(reset.login.roles.ENTRY.encode())
    pattern = rb"ActivityRecord\{(\w+)\s+u\d+\s+" + entry + rb"\s+t(\d+)\b"
    resumed = set(re.findall(rb"(?:topResumedActivity|mResumedActivity|ResumedActivity)\s*[:=]\s*"
                             + pattern, dump))
    if active:
        reset.require(len(resumed) == 1, "M035 nu are o singură activitate în prim-plan.")
        current = resumed.pop()
        reset.require(expected is None or current == expected, "Taskul sau ActivityRecord M035 s-a schimbat.")
    else:
        reset.require(expected and not resumed, "EntryActivity nu a rămas în fundal.")
        current = expected
    history = re.findall(rb"(?m)^[ \t]*(?:\*[ \t]+)?Hist\s*#\d+:\s*" + pattern, dump)
    reset.require(history.count(current) == 1, "Înregistrarea M035 lipsește din istoricul taskului.")
    return current


def _stop(reset, process, instance, record):
    local, roles, require = reset.local, reset.login.roles, reset.require
    pid = reset.login.persistence.pid
    roles.key("HOME")
    marker = b"Local Activity " + instance + b" State:"
    deadline = monotonic() + 8
    while True:
        dump = local.shell("dumpsys", "activity", roles.ENTRY)
        blocks = re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
        if b"mResumed=true" not in dump and any(
                block.startswith(roles.ENTRY.encode() + b" ") and marker in block
                and b"mStopped=true" in block and b"mResumed=false" in block for block in blocks):
            break
        require(monotonic() < deadline, "HOME nu a oprit instanța M035 în fundal.")
        sleep(.2)
    _record(reset, record, active=False)
    focus = re.search(rb"mCurrentFocus=Window\{[^\n}]+", local.shell("dumpsys", "window"))
    require(focus and local.PKG.encode() not in focus[0] and pid() == process,
            "Proces localQa sau trecere în fundal neconfirmată.")
    local.shell("am", "kill", "--user", "current", local.PKG)
    deadline = monotonic() + 8
    while pid():
        require(monotonic() < deadline, "Procesul localQa nu s-a oprit.")
        sleep(.2)
    _record(reset, record, active=False)


def exercise(reset, listener):
    """Se apelează imediat după open_changed(), în private_relay, fără a accepta conexiuni."""
    local, actions, require = reset.local, reset.actions, reset.require
    pid = reset.login.persistence.pid
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and reset.SUCCESS == BANNER, "Configurație M035 incorectă.")
    _isolated(reset, listener)
    reset.qa.no_saved_session()
    record = _record(reset)
    process, instance = pid(), actions.active_entry(editor_id=202)
    require(re.fullmatch(rb"[1-9]\d*", process), "Proces localQa ambiguu.")
    draft = "Qa7" + secrets.token_hex(7)

    def form(address, checked, length=0):
        nodes, password, remember = actions.form(remember=checked, address=address)
        email, _ = reset.rotation.fields(nodes)
        texts = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"]
        require(texts.count(BANNER) == 1 and "sau" not in texts
                and email.get("enabled") == password.get("enabled") == "true"
                and password.get("text") in {mask * length for mask in "•●*"}
                and any(n.get("content-desc") == "Arată parola" for n in nodes)
                and all(draft not in v for n in nodes for v in n.attrib.values()),
                "Banner, editoare sau mască M035 incorecte.")
        return email, password, remember

    email, password, _ = form("", True)
    require(email.get("focused") == password.get("focused") == "false", "Focus inițial neașteptat.")
    local.type_at(*reset.intents.center(email), ADDRESS)
    _, password, _ = form(ADDRESS, True)
    reset.rotation.tap(password)
    sleep(.4)
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        reset.login.roles.key("BACK")
    _, password, _ = form(ADDRESS, True)
    require(password.get("focused") == "true" and actions.active_entry() == instance,
            "Editorul protejat M035 nu are focus.")
    subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T",
                    'while IFS= read -r ch; do input text "$ch" </dev/null || exit 1; done'],
                   input=("\n".join(draft) + "\n").encode("ascii"), check=True, timeout=20,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sleep(1.8)
    _, _, remember = form(ADDRESS, True, len(draft))
    reset.rotation.tap(remember)
    form(ADDRESS, False, len(draft))
    require(actions.active_entry() == instance and pid() == process, "Instanță schimbată la editare.")
    _record(reset, record)
    actions.quiet(listener)
    _stop(reset, process, instance, record)
    reset.qa.no_saved_session()
    actions.quiet(listener)
    require(not pid(), "Procesul a repornit înainte de restaurare.")

    # Fără launcher, VIEW sau un nou Intent de partajare.
    local.shell("am", "task", "focus", record[1].decode("ascii"))
    reset.intents.wait_for(local, "TextView", BANNER, timeout=15)
    _record(reset, record)
    restored = pid()
    require(re.fullmatch(rb"[1-9]\d*", restored) and restored != process, "Proces nou neconfirmat.")
    actions.active_entry(editor_id=202)
    form(ADDRESS, False)
    reset.qa.no_saved_session()
    reset.share.check_history(draft)
    _record(reset, record)
    _isolated(reset, listener)
    print("PASS M035 — HOME, proces nou, același task și ActivityRecord, banner și adresă păstrate, "
          "memorare debifată, parolă goală, fără sesiune sau cerere API.", flush=True)
