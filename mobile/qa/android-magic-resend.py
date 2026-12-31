#!/usr/bin/env python3
"""M030 localQa — aplicația de email și retrimitere reală după pauza NestJS."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import select
import signal
import socket
import sys
from time import monotonic

sys.dont_write_bytecode = True
from android_profiles import _load

spec = spec_from_file_location("membership", Path(__file__).with_name("android-login-membership.py"))
membership = module_from_spec(spec)
spec.loader.exec_module(membership)
links = _load("links")
login, actions, require = membership.login, membership.actions, membership.require
local, rotation, intents, qa = login.local, login.rotation, login.intents, login.qa
roles, address = login.roles, login.ADDRESS
SUCCESS = "Am primit cererea. Verifică emailul."


def open_mail(nodes, instance, verify=actions.magic_sent):
    # Inspect only the handler package and the foreground window, never the inbox UI.
    handlers = links.shell("cmd", "package", "query-activities", "--components",
                           "-a", "android.intent.action.MAIN", "-c", "android.intent.category.APP_EMAIL")
    packages = set(re.findall(r"(?m)^\s*([\w.]+)/[\w.$]+", handlers)) - {local.PKG}
    require(packages and links.foreground() == roles.ENTRY, "Este necesară o aplicație APP_EMAIL.")
    rotation.tap(actions.button(nodes, actions.OPEN_MAIL))
    external = links.wait_window(True)
    try:
        require(external.split("/", 1)[0] in packages, "Fereastra deschisă nu este o aplicație de email.")
    finally:
        roles.key("BACK")
        if links.foreground() != roles.ENTRY:
            require(b"Status: ok" in local.shell("am", "start", "-W", *roles.LAUNCH),
                    "Revenirea din aplicația de email a eșuat.")
        links.wait_window(False)
    verify(address, instance)


def check_notice(before, last_label=actions.CHANGE_ADDRESS, page="M030"):
    # Observe the app's own scroll. A manual swipe here would hide a regression.
    old_bottom = roles.ui.bounds(actions.button(before, last_label).attrib)[3]
    old_top = roles.ui.bounds(actions.button(before, actions.OPEN_MAIL).attrib)[1]
    deadline = monotonic() + 8
    while monotonic() < deadline:
        nodes = rotation.snapshot()
        messages = [n for n in nodes if n.get("class") == "android.widget.TextView"
                    and n.get("text") == SUCCESS]
        scrolls = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
        if not messages or not scrolls:
            continue
        require(len(messages) == len(scrolls) == 1, "Anunț de retrimitere sau zonă de derulare duplicată.")
        viewport = roles.ui.bounds(scrolls[0].attrib)
        change = actions.button(nodes, last_label)
        bottom = roles.ui.bounds(change.attrib)[3]
        _, top, _, end = roles.ui.bounds(messages[0].attrib)
        if not (roles.inside(change.attrib, viewport) and roles.inside(messages[0].attrib, viewport)):
            continue
        require(bottom < top, "Anunțul nu este sub ultima comandă.")
        moved = old_bottom - bottom
        inbox_top = roles.ui.bounds(actions.button(nodes, actions.OPEN_MAIL).attrib)[1]
        require(moved >= 0 and old_top - inbox_top == moved,
                "Deplasarea comenzilor nu corespunde derulării.")
        print(f"{page} — {last_label} jos={bottom}, anunț y={top}–{end}, "
              f"limită={viewport[3]}, derulare automată={moved} px.", flush=True)
        return nodes
    raise rotation.Failure("Anunțul de retrimitere lipsește sau este decupat.")


def send(listener, nodes, label, instance, previous):
    require(not any(n.get("text") == SUCCESS for n in nodes), "Anunț de retrimitere prematur.")
    require(actions.deliveries() == previous, "Livrare înainte de apăsarea explicită.")
    actions.quiet(listener)
    rotation.tap(actions.button(nodes, label))
    result = qa.exchange(listener, "magic-link-requests", {"email": address}, 202)
    accepted_at = monotonic()
    require(result["data"].get("accepted") is True, "Răspunsul 202 nu confirmă acceptarea.")
    if label == actions.RESEND_LINK:
        check_notice(nodes)
    sent = actions.magic_sent(address, instance)
    require(sum(n.get("text") == SUCCESS for n in sent) == int(label == actions.RESEND_LINK),
            "Anunțul trebuie să apară exclusiv după retrimitere și să rămână vizibil.")
    current = actions.wait_delivery(previous, actions.MAGIC)
    actions.quiet(listener)
    require(actions.deliveries() == current, "Livrare duplicată după un singur POST.")
    return sent, current, accepted_at


def exercise(listener, initial):
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *roles.LAUNCH),
            "Pornirea localQa a eșuat.")
    rotation.tap(login.welcome())
    login.enter_email()
    nodes, password, _ = actions.form()
    require(not password.get("text"), "Parola trebuie să fie goală.")
    origin, nodes = actions.open_magic(listener, actions.button(nodes, actions.MAGIC_OPEN), address)
    instance = actions.active_entry()
    sent, first, accepted_at = send(listener, nodes, actions.MAGIC_SEND, instance, initial)
    open_mail(sent, instance)
    print("PASS M030 — POST 202, o livrare Mailpit, aplicația de email și revenire în aceeași instanță.",
          flush=True)

    # Count from the actual response. Keep the relay under observation throughout the wait.
    wait = max(0, accepted_at + 61.5 - monotonic())
    require(not select.select([listener], [], [], wait)[0], "Cerere automată înainte de retrimitere.")
    nodes = actions.magic_sent(address, instance)
    require(monotonic() - accepted_at > 60 and actions.button(nodes, actions.RESEND_LINK).get("enabled") == "true",
            "Retrimiterea nu este disponibilă după 60 de secunde.")
    _, second, _ = send(listener, nodes, actions.RESEND_LINK, instance, first)
    actions.change_magic_address(listener, address, instance)
    actions.return_from_magic(listener, origin, confirmed=False)
    require(len(second) == len(initial) + 2 and actions.deliveries() == second,
            "Numărul final de livrări Mailpit nu corespunde celor două cereri.")
    qa.no_saved_session()
    actions.quiet(listener)


def run(scenario=exercise, page="M030"):
    require(not os.getenv("ADB_TRACE") and local.PKG == links.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == links.SERIAL == "emulator-5580" and actions.rotation is rotation is qa.rotation
            and membership.workspace.api is membership.api and address == local.EMAIL == actions.ADDRESS
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", address)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD), "Configurație localQa incorectă.")
    with membership.private_api():
        require(rotation.API[0] == "127.0.0.1" and rotation.API[1] != 4000, "API privat neconfirmat.")
        rotation.preflight()
        qa.no_saved_session()
        require(float(local.shell("settings", "get", "system", "font_scale")) == 1, "Este necesar font 100%.")
        # The helper closes its own preparation session. Only the confirmation code is used.
        with membership.new_account(address, local.PASSWORD) as (_, _, initial):
            require(len(initial) == 1, "Mesajul inițial de confirmare este ambiguu.")
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            try:
                scenario(listener, initial)
            finally:
                login.stop_localqa()
    print(f"PASS {page} — după peste 60 s un POST 202 suplimentar și un singur email nou, "
          "revenire la M018 fără sesiune Android.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-resend.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M030 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M030 — {type(error).__name__}")
