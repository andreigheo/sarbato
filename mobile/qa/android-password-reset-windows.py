#!/usr/bin/env python3
"""M034 localQa — refuzul aceluiași link în două instanțe VIEW, un singur POST."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import signal
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("limit", Path(__file__).with_name("android-password-reset-limit.py"))
limit = module_from_spec(spec)
spec.loader.exec_module(limit)
reset, rotation, qa, require = limit.reset, limit.rotation, limit.qa, limit.require
stage = "precondiții localQa"


def wait_window(first, *, returning=False):
    deadline = monotonic() + 8
    while monotonic() < deadline:
        current = limit.active()
        if current and (current == first) == returning:
            require(current[0] == first[0], "Procesul M034 s-a schimbat.")
            return current
        sleep(.15)
    raise TimeoutError("Instanța M034 așteptată nu a revenit în prim-plan.")


def invalid(listener, instance, passwords):
    # Verificăm prima stare observată, fără a aștepta dispariția unei ciorne reapărute.
    dump = reset.local.shell("dumpsys", "activity", reset.share.TARGET)
    require(limit.active(dump) == instance, "Instanță activă incorectă.")
    blocks = re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
    active, = [b for b in blocks if b.startswith(reset.share.TARGET.encode() + b" ") and b"mResumed=true" in b]
    hierarchy = active.partition(b"View Hierarchy:")[2]
    require(hierarchy and b"android.widget.EditText{" not in hierarchy, "Editoare rămase după refuz.")
    nodes = rotation.snapshot()
    texts = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"]
    again = reset.actions.button(nodes, reset.AGAIN)
    require(texts.count(reset.INVALID) == 1 and not rotation.fields(nodes)
            and again.get("enabled") == again.get("clickable") == "true"
            and not any(n.get("text") in (reset.TITLE, reset.SAVE, reset.BUSY, reset.SUCCESS) for n in nodes)
            and not any(secret in value for n in nodes for value in n.attrib.values()
                        for secret in (*passwords, limit.MARKER)), "Stare INVALID incorectă.")
    require(limit.active() == instance, "Instanța s-a schimbat în timpul verificării.")
    qa.no_saved_session()
    qa.quiet(listener)


def run():
    global stage
    with reset.private_relay() as listener:
        stage = "prima instanță cu formular complet"
        nodes = limit.open_first(listener)
        first = limit.active()
        require(first, "Prima instanță nu este activă.")
        _, draft = reset.fill_reset(listener, nodes)
        require(limit.active() == first, "Prima instanță a fost înlocuită.")

        stage = "același VIEW în a doua instanță"
        result = reset.local.shell("am", "start", "-W", "-f", "0x18000000", "--activity-no-history", *limit.VIEW)
        require(b"Status: ok" in result, "Al doilea VIEW nu a pornit.")
        second = wait_window(first)
        _, nodes = reset.intents.wait_for(reset.local, "TextView", reset.TITLE)
        reset._editors()
        reset._form(nodes, (0, 0), False)
        qa.quiet(listener)
        button, password = reset.fill_reset(listener, nodes)
        require(password != draft and limit.active() == second, "Ciorne sau instanțe neconfirmate.")

        stage = "al doilea formular, POST 400 TOKEN_INVALID"
        # Marcajul public VIEW poate apărea în istoricul Android. Verificăm doar parolele private.
        rotation.tap(button)
        problem = qa.exchange(listener, "password-resets", {"token": limit.MARKER, "password": password}, 400)
        require(problem.get("status") == 400 and problem.get("code") == "TOKEN_INVALID", "Refuz incorect.")
        reset.intents.wait_for(reset.local, "TextView", reset.INVALID)
        invalid(listener, second, (draft, password))

        stage = "Back la prima instanță fără formular sau retrimitere"
        reset.local.shell("input", "keyevent", "KEYCODE_BACK")
        wait_window(first, returning=True)
        invalid(listener, first, (draft, password))
        for value in (draft, password):
            reset.share.check_history(value)
        qa.quiet(listener)
    print("PASS M034 — două instanțe VIEW, un POST 400 TOKEN_INVALID, același refuz după Back, "
          "fără formular, retrimitere sau sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-password-reset-windows.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M034 — {stage} ({type(error).__name__})")
