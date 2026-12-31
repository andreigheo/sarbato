#!/usr/bin/env python3
"""M018 → M029 → M018 localQa — un POST real la NestJS izolat, cu Magic link oprit."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _load
from confirmed_ui import ADDRESS, BANNER, TITLE, intents, local, qa, require, roles, rotation

privacy, limit = _load("privacy"), _load("limit")
spec = spec_from_file_location("actions", Path(__file__).with_name("android-confirmed-actions.py"))
actions = module_from_spec(spec)
spec.loader.exec_module(actions)
LOGIN = "Conectează-te"
MAGIC = actions.MAGIC_OPEN
DISABLED = "Conectarea prin link nu este disponibilă. Folosește parola."


def form(address, *, offered):
    # Include și controalele dezactivate. După 501 ambele elemente trebuie să dispară.
    nodes = rotation.await_screen(TITLE)
    labels = {n.get(key, "").strip() for n in nodes for key in ("text", "content-desc")}
    email = privacy.control(nodes, "EditText", "Email")
    password = privacy.control(nodes, "EditText", "Parolă")
    require(email.get("text") == address and not password.get("text")
            and password.get("password") == "true" and BANNER not in labels and DISABLED not in labels,
            "Formularul M018 nu a păstrat starea așteptată.")
    for label in (LOGIN, "Ai uitat parola?", "Creează un cont"):
        intents.center(privacy.control(nodes, "Button", label))
    if offered:
        privacy.control(nodes, "TextView", "sau")
        return email, privacy.control(nodes, "Button", MAGIC)
    require(labels.isdisjoint({MAGIC, "sau"}), "Opțiunea Magic link sau separatorul a rămas vizibil.")


def request_disabled(listener, button):
    script = Path(__file__).with_suffix(".cjs")
    with subprocess.Popen(["node", str(script)], env={"PATH": os.environ["PATH"], "NODE_ENV": "test"},
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as service:
        original = rotation.API
        try:
            port = limit.event(service)["port"]
            require(0 < port <= 65535 and port not in (4000, listener.getsockname()[1]),
                    "Port NestJS izolat incorect.")
            rotation.API = ("127.0.0.1", port)
            qa.quiet(listener)
            privacy.tap(button)
            problem = qa.exchange(listener, "magic-link-requests", {"email": ADDRESS}, 501)
            require(problem.get("code") == "FEATURE_DISABLED" and problem.get("status") == 501,
                    "Se aștepta HTTP 501 FEATURE_DISABLED.")
            require(service.wait(timeout=8) == 0, "Răspuns NestJS izolat neconfirmat.")
        finally:
            rotation.API = original
            if service.poll() is None:
                service.terminate()


def open_from_welcome():
    # LOGIN also exists on M018. Wait for the distinct M002 action first.
    _, nodes = intents.wait_for(local, "Button", "Am o invitație", timeout=20)
    require(not rotation.fields(nodes), "M002 nu s-a afișat.")
    privacy.tap(privacy.control(nodes, "Button", LOGIN))


def disabled_dialog():
    message, nodes = intents.wait_for(local, "TextView", DISABLED)
    require(message.get("text") == DISABLED and not rotation.fields(nodes),
            "Lipsește dialogul exact pentru FEATURE_DISABLED.")
    # AlertDialog renders its positive action in capitals on this system theme.
    dismiss = rotation.label(nodes, "Am înțeles")
    require(dismiss.get("class") == "android.widget.Button"
            and dismiss.get("enabled") == dismiss.get("clickable") == "true",
            "Lipsește acțiunea disponibilă de închidere.")
    return dismiss


def exercise(listener):
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *roles.LAUNCH),
            "Lansarea localQa a eșuat.")
    open_from_welcome()
    email, _ = form("", offered=True)
    local.type_at(*intents.center(email), ADDRESS)
    _, button = form(ADDRESS, offered=True)
    origin, nodes = actions.open_magic(listener, button, ADDRESS)
    request_disabled(listener, privacy.control(nodes, "Button", actions.MAGIC_SEND))

    disabled_dialog()
    pid, instance = rotation.activity()
    require(instance == actions.active_entry() == origin,
            "Dialogul FEATURE_DISABLED trebuie să apară după închiderea M029, pe M018.")
    qa.no_saved_session()
    qa.quiet(listener)

    # Change theme while the original notice is still awaiting acknowledgement.
    local.shell("cmd", "uimode", "night", "yes")
    sleep(1.2)
    dismiss = disabled_dialog()
    new_pid, new_instance = rotation.activity()
    require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"yes"]
            and pid == new_pid and instance != new_instance and actions.active_entry() == new_instance,
            "Recrearea M018 cu dialogul deschis nu s-a confirmat.")
    qa.quiet(listener)
    rotation.tap(dismiss)
    form(ADDRESS, offered=False)
    qa.no_saved_session()
    qa.quiet(listener)

    roles.key("BACK")
    open_from_welcome()
    form("", offered=False)
    reopened_pid, reopened = rotation.activity()
    require(reopened_pid == pid and reopened not in (instance, new_instance)
            and actions.active_entry() == reopened,
            "M002 nu a deschis o instanță M018 nouă în același proces.")
    qa.no_saved_session()
    qa.quiet(listener)


def main():
    require(len(sys.argv) == 1 and not os.getenv("ADB_TRACE")
            and local.PKG == privacy.local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == privacy.local.SERIAL == "emulator-5580"
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", ADDRESS), "Configurare localQa incorectă.")
    privacy.preflight()
    qa.no_saved_session()
    require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"], "Este necesară tema luminoasă.")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        try:
            exercise(listener)
        finally:
            try:
                local.shell("am", "force-stop", local.PKG)
            finally:
                local.shell("cmd", "uimode", "night", "no")
                require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"],
                        "Tema inițială nu s-a restaurat.")
    privacy.offline()
    print("PASS M018 → M029 — un POST 501 FEATURE_DISABLED, dialog păstrat la recreare în tema întunecată, "
          "link și separator ascunse după închidere și la revenirea M002 → M018 în același proces, "
          "conectare cu parolă disponibilă, fără sesiune salvată.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (rotation.Failure, intents.Failure, privacy.Failure, RuntimeError) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M018 — {type(error).__name__}")
