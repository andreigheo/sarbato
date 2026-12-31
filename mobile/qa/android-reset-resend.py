#!/usr/bin/env python3
"""M033 localQa, NestJS izolat, retrimitere după expirarea pauzei și revenire din email."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import select
import signal
import sys
from time import monotonic

sys.dont_write_bytecode = True
from android_reset_delivery import verify_pair

spec = spec_from_file_location("resend", Path(__file__).with_name("android-magic-resend.py"))
mail = module_from_spec(spec)
spec.loader.exec_module(mail)
actions, rotation, login, require = mail.actions, mail.rotation, mail.login, mail.require
local, address, qa = mail.local, mail.address, mail.qa
stage = "cont local și Mailpit"


class HoldResend:
    """Observe the disabled controls before relaying the single real POST."""
    def __init__(self, listener):
        self.listener = listener

    def accept(self):
        client, peer = self.listener.accept()
        try:
            nodes = rotation.snapshot()
            busy = actions.button(nodes, "Se retrimite…")
            inbox = actions.button(nodes, actions.OPEN_MAIL)
            require(not any(n.get("text") == mail.SUCCESS for n in nodes), "Succes înainte de răspuns.")
            require(all(n.get("enabled") == "false" for n in (inbox, busy))
                    and not rotation.fields(nodes), "Comenzile sunt active în așteptare.")
            left, top, right, bottom = mail.roles.ui.bounds(busy.attrib)
            require(0 <= left < right <= 500 and 0 <= top < bottom <= 1055, "Retrimitere inaccesibilă.")
            local.tap((left + right) // 2, (top + bottom) // 2)
            actions.quiet(self.listener)
            return client, peer
        except BaseException:
            client.close()
            raise


def exercise(listener, initial):
    global stage
    stage = "M018 → M032"
    listener.settimeout(12)
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Lansarea aplicației a eșuat.")
    rotation.tap(login.welcome())
    login.enter_email()
    nodes, _, _ = actions.form()
    origin, instance, form = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), address)
    stage = "prima cerere"
    rotation.tap(actions.button(form, actions.RESET_SEND))
    route = "auth/" + actions.RESET_ROUTE
    actions.exchange(listener, "POST", route, 202, {"email": address})
    first_at = monotonic()
    sent = actions.reset_sent(address, instance)
    first = actions.wait_delivery(initial, actions.RESET)
    stage = "email și revenire"
    mail.open_mail(sent, instance, actions.reset_sent)
    print("PASS M033 — 202, o livrare, aplicația de email și revenire în aceeași instanță.", flush=True)
    stage = "pauză de 60 s"
    delay = max(0, first_at + 61.5 - monotonic())
    require(not select.select([listener], [], [], delay)[0] and actions.deliveries() == first,
            "Cerere sau livrare automată.")
    stage = "repetare explicită, apăsare dublă și controlul livrării"
    sent = actions.reset_sent(address, instance)
    rotation.tap(actions.button(sent, actions.RESEND_LINK))
    actions.exchange(HoldResend(listener), "POST", route, 202, {"email": address})
    accepted = monotonic()
    nodes = mail.check_notice(sent, actions.RESEND_LINK, "M033")
    require(all(actions.button(nodes, x).get("enabled") == "true"
                for x in (actions.OPEN_MAIL, actions.RESEND_LINK))
            and not rotation.fields(nodes) and actions.active_entry() == instance,
            "M033 nu a reactivat comenzile după răspuns.")
    second = actions.wait_delivery(first, actions.RESET)
    actions.quiet(listener)
    stage = "pauză nouă după a doua livrare"
    tapped = monotonic()
    rotation.tap(actions.button(nodes, actions.RESEND_LINK))
    actions.quiet(listener)
    close, dialog = mail.intents.wait_for(local, "Button", "Am înțeles")
    values = [int(m[1]) for n in dialog
              if (m := re.fullmatch(r"Poți retrimite linkul peste ([1-9]\d?) s\.", n.get("text", "")))]
    require(len(values) == 1 and 0 < values[0] <= 60
            and 59 - (monotonic() - accepted) <= values[0] <= 62 - (tapped - accepted),
            "Lipsește pauza de 60 s după a doua livrare.")
    rotation.tap(close)
    nodes = rotation.snapshot()
    require(sum(n.get("text") == mail.SUCCESS for n in nodes) == 1
            and actions.active_entry() == instance, "Anunțul s-a pierdut sau s-a duplicat.")
    actions.quiet(listener)
    print(f"PASS M033 — pauză nouă, {values[0]} s rămase, fără al treilea POST.", flush=True)
    stage = "M033 → M032 → M018"
    form = actions.back_from_reset_sent(listener, (), address, instance, system=True)
    actions.return_from_reset(listener, origin, instance, form, address, remember=True, confirmed=False)
    require(len(second) == len(initial) + 2 and actions.deliveries() == second,
            "Număr incorect de mesaje.")
    qa.no_saved_session()
    actions.quiet(listener)
    stage = "cele două linkuri din Mailpit"
    first_id, = first.keys() - initial.keys()
    second_id, = second.keys() - first.keys()
    verify_pair(mail.membership, address, actions.RESET, first_id, second_id,
                prepare=sys.argv[1:] == ["--prepare"])


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--prepare"]):
        sys.exit("Utilizare — python3 -B mobile/qa/android-reset-resend.py [--prepare]")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        mail.run(exercise, "M033")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M033 — {stage} ({type(error).__name__})")
