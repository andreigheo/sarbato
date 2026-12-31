#!/usr/bin/env python3
"""M031 localQa vizual — expirare la 8 s, reînnoire întreruptă înainte de server."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys
from time import monotonic
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("clock", Path(__file__).with_name("android-clock.py"))
clock = module_from_spec(spec)
spec.loader.exec_module(clock)
magic, storage, limit = clock.magic, clock.storage, clock.limit
pending, ui, qa, require = clock.sent.pending, clock.ui, clock.qa, clock.require
WAIT = re.compile(r"Nu am putut confirma rezultatul\. Verifică mesajele sau încearcă din nou peste "
                  r"([1-9]|[1-5][0-9]|60) s\.")
stage = "precondiții"


def interrupt(listener, button, instance):
    global stage
    stage = "POST de reînnoire"
    listener.settimeout(8)
    started = monotonic()
    deadline = started + 11  # SarbatoApi așteaptă 12 s la citire.
    qa.rotation.tap(button)
    client, _ = listener.accept()
    with client:
        client.settimeout(min(2, max(.01, deadline - monotonic())))
        # Citim cererea completă numai în RAM. Nu există conexiune upstream sau răspuns.
        header, payload = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        require(header.startswith(limit.ROUTE) and payload == {"email": clock.ADDRESS}
                and not re.search(rb"(?im)^(cookie|authorization):", header),
                "Contract incorect la reînnoire.")
        stage = "blocarea acțiunilor și apăsare repetată"
        nodes = qa.rotation.snapshot()
        texts = {" ".join(n.get("text", "").split()) for n in nodes
                 if n.get("class") == "android.widget.TextView"}
        buttons = [n for n in nodes if n.get("class") == "android.widget.Button"]
        require({clock.TITLE, clock.INFO} <= texts and not qa.rotation.fields(nodes)
                and magic.active_entry() == instance, "M031 a fost înlocuit în timpul reînnoirii.")
        require([n.get("text") for n in buttons] == ["Se trimite…", clock.PASSWORD]
                and all(n.get("enabled") == "false" for n in buttons),
                "Acțiunile M031 nu sunt blocate.")
        pending.held(listener, client, deadline)
        # Atingem centrul real al butonului dezactivat cât timp primul socket este deschis.
        left, top, right, bottom = ui.bounds(buttons[0].attrib)
        require(0 <= left < right <= magic.SIZE[0] and 0 <= top < bottom <= magic.SIZE[1],
                "Butonul de reînnoire este în afara ecranului.")
        qa.local.tap((left + right) // 2, (top + bottom) // 2)
        qa.quiet(listener)
        pending.held(listener, client, deadline)
    require(monotonic() < deadline, "Închiderea nu se poate distinge de timeout.")
    return started, monotonic()


def retry_during_pause(listener, instance, started, closed):
    global stage
    stage = "M029 cu aceeași adresă după Înapoi"
    nodes = pending.actions.magic_form(clock.ADDRESS)
    require(magic.active_entry() == instance, "Înapoi a înlocuit activitatea.")
    send = pending.actions.button(nodes, magic.SEND)
    qa.quiet(listener)
    stage = "pauză de 60 s după rezultat incert, fără POST"
    tapped = monotonic()
    qa.rotation.tap(send)
    qa.quiet(listener)
    dismiss, dialog = qa.intents.wait_for(qa.local, "Button", "Am înțeles")
    matches = [match for n in dialog if n.get("class") == "android.widget.TextView"
               if (match := WAIT.fullmatch(n.get("text", "")))]
    require(len(matches) == 1, "Mesajul despre rezultatul incert sau termenul lipsesc.")
    seconds = int(matches[0][1])
    # Termenul poate porni la trimitere sau la întrerupere. Includem rotunjirea
    # în sus și timpul de citire al dialogului, fără a accepta pauza vizuală de 8 s.
    require(60 - (monotonic() - started) - 1 <= seconds <= 60 - (tapped - closed) + 2,
            "Timpul afișat nu corespunde pauzei de 60 s.")
    qa.quiet(listener)
    qa.rotation.tap(dismiss)
    stage = "M029 păstrat după închiderea dialogului"
    nodes = pending.actions.magic_form(clock.ADDRESS)
    require(magic.active_entry() == instance and pending.actions.button(nodes, magic.SEND).get("enabled") == "true",
            "M029 nu a rămas disponibil în aceeași instanță.")
    qa.no_saved_session()
    qa.quiet(listener)
    return pending.actions.button(nodes, magic.USE)


def exercise(listener):
    global stage
    stage = "M018 → M029"
    send, *original = pending.prepare(listener, clock.ADDRESS)
    process, task, instance = original
    stage = "expirare"
    items = clock.expire(listener, send, original, 1)
    started, closed = interrupt(listener, items[clock.NEW], instance)

    stage = "dialog incert și reactivare M031"
    qa.quiet(listener)
    pending.actions.dismiss(magic.entry.errors.UNCERTAIN)
    restored = clock.page(instance)
    qa.quiet(listener)
    clock.roles.click(restored[clock.BACK])
    use_password = retry_during_pause(listener, instance, started, closed)
    stage = "revenire M018 cu adresa păstrată"
    clock.roles.click(use_password.attrib)
    nodes = magic.entry.errors.inspect(clock.ADDRESS, 0)
    magic.login.control(nodes, "Button", magic.login.MAGIC)
    require(magic.active_entry() != instance and storage.pid() == process and storage.task() == task,
            "Revenire incorectă la conectarea cu parola.")
    qa.no_saved_session()
    qa.quiet(listener)


def run():
    require(not os.getenv("ADB_TRACE") and ui.PKG == limit.local.PKG == qa.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == limit.local.SERIAL == qa.local.SERIAL == "emulator-5580"
            and clock.ADDRESS == "ana@example.com", "Țintă localQa sau adresă incorectă.")
    magic.privacy.preflight()
    require(ui.display() == magic.login.draft.BASE and not magic.access.bound(), "Profil inițial incorect.")
    qa.no_saved_session()
    with limit.membership.private_api():
        clock.available()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                qa.rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                exercise(listener)
            finally:
                limit.login.stop_localqa()
                require(clock.sent.empty_inbox(clock.ADDRESS), "Livrare Mailpit neașteptată.")
            qa.quiet(listener)
    magic.privacy.offline()
    qa.no_saved_session()
    require(ui.display() == magic.login.draft.BASE, "Profilul inițial nu a fost restaurat.")
    print("PASS M031 — un POST 202 real, reînnoire oprită local fără răspuns, acțiuni blocate, "
          "Înapoi → M029, pauză de 60 s fără POST suplimentar, M018 cu adresa păstrată, "
          "fără sesiune sau livrare.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-clock-interrupted.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt) as error:
        step = clock.stage if stage == "expirare" else stage
        sys.exit(f"FAIL M031 — {step} ({type(error).__name__})")
