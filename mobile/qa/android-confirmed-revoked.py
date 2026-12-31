#!/usr/bin/env python3
"""M008 → M039 → M018 localQa. Revocare între moartea procesului și restaurarea taskului."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import signal
import sys

sys.dont_write_bytecode = True
import confirmed_ui

spec = spec_from_file_location("persistence", Path(__file__).with_name("android-confirmed-persistence.py"))
p = module_from_spec(spec)
spec.loader.exec_module(p)
actions, rotation, require = p.actions, p.rotation, p.require
EXPIRED = "Sesiunea nu mai este activă. Conectează-te din nou."
TITLE = "Sesiunea a expirat"
SWITCH = "Schimbă contul"
NAME = "Test Mobil"  # android-local.fill_registration(), cu adresa generată de confirmed_ui


def revoke(session):
    # Session.revoke also accepts an already expired session during cleanup.
    # Here we need evidence of an actual DELETE, not just a CSRF request with 401.
    statuses = []
    connection = p.HTTPConnection

    class ObservedConnection(connection):
        def getresponse(self):
            response = super().getresponse()
            statuses.append(response.status)
            return response

    p.HTTPConnection = ObservedConnection
    try:
        session.revoke()
    finally:
        p.HTTPConnection = connection
    require(statuses == [200, 204], "Revocarea explicită prin CSRF și DELETE nu s-a confirmat.")
    session.revoked = True


def expired_form(session):
    _, nodes = p.intents.wait_for(p.local, "TextView", TITLE, timeout=20)
    fields = rotation.fields(nodes)
    require(len(fields) == 1 and fields[0].get("content-desc") == "Parolă"
            and fields[0].get("text") == "" and fields[0].get("password") == "true"
            and fields[0].get("focused") == "false", "M039 — parola nu este goală și mascată.")
    expected = {TITLE, "Conectează-te din nou pentru a reveni la plan.", NAME,
                p.local.EMAIL, "Parolă", actions.LOGIN, SWITCH}
    allowed = {"", "Sarbato", "TM", "Înapoi", "Arată parola", *expected}
    texts = [" ".join(n.get("text", "").split()) for n in nodes]
    require(all(texts.count(value) == 1 for value in expected) and set(texts) <= allowed
            and all(n.get("content-desc", "") in allowed for n in nodes)
            and not any(n.get("class") == "android.widget.CheckBox" for n in nodes),
            "M039 — identitate incorectă, date de eveniment sau conținut străin.")
    icons = [n for n in nodes if n.get("class") == "android.widget.ImageButton"]
    switch = actions.button(nodes, SWITCH)
    require(len(icons) == 2 and {n.get("content-desc") for n in icons} == {"Înapoi", "Arată parola"}
            and all(n.get("enabled") == n.get("clickable") == "true"
                    for n in (*fields, *icons, actions.button(nodes, actions.LOGIN), switch)),
            "M039 — controale indisponibile după restaurare.")
    actions.active_entry(editor_id=202)
    p.qa.no_saved_session()
    actions.quiet(session)
    return switch


def exercise(session, process, original):
    p.qa.no_saved_session()
    require(not p.preference(), "Sesiune sau identificator preexistent.")
    actions.login(session, p.local.PASSWORD, remember=True, status=200)
    require(session.cookie, "Cookie de login absent.")
    p.events(session)
    require(session.saved and p.preference() == session.saved, "Sesiunea nu s-a salvat.")
    p.background_kill(process, original)
    require(not p.pid() and p.task() == original and p.preference() == session.saved,
            "Procesul, taskul sau preferințele nu permit revocarea.")
    revoke(session)
    actions.quiet(session)
    require(not p.pid() and p.task() == original and p.preference() == session.saved,
            "Starea locală s-a schimbat înainte de relansare.")
    require(b"Status: ok" in p.shell("am", "start", "-W", *p.roles.LAUNCH),
            "Relansarea MAIN/LAUNCHER a eșuat.")
    # Ținem răspunsul în așteptare până verificăm că nu reapare lista veche.
    loading = "Se încarcă evenimentele…"
    _, waiting = p.intents.wait_for(p.local, "TextView", loading, timeout=8)
    require(all(n.get(key, "") in ("", loading) for n in waiting for key in ("text", "content-desc")),
            "Date vizibile înainte de revalidarea sesiunii.")
    actions.exchange(session, "GET", "workspaces", 401, cookie=session.cookie)
    switch = expired_form(session)
    new_pid, _ = rotation.activity()
    require(new_pid != process and p.pid() == new_pid and p.task() == original,
            "Restaurarea nu a avut loc într-un proces nou în taskul inițial.")
    require(not p.preference(), "Sesiune sau identificator rămas după 401.")
    rotation.tap(switch)
    nodes, password, remember = actions.form(remember=True, address="")
    confirmed_ui._login(nodes, baseline=True)
    require(password.get("text") == "" and all(n.get("content-desc", "") in
            ("", "Sarbato", "Înapoi", "Email", "Parolă", "Arată parola") for n in nodes),
            "M018 — date rămase după schimbarea contului.")
    controls = [*rotation.fields(nodes), remember, actions.button(nodes, actions.LOGIN),
                actions.button(nodes, actions.RESET_OPEN), actions.button(nodes, actions.MAGIC_OPEN),
                actions.button(nodes, "Creează un cont")]
    require(all(n.get("enabled") == n.get("clickable") == "true" for n in controls),
            "Formularul nu a redevenit disponibil după revocare.")
    require(p.pid() == new_pid and p.task() == original and not p.preference(),
            "Proces sau task schimbat ori sesiune rămasă în M018.")
    p.qa.no_saved_session()
    actions.quiet(session)
    print("PASS M008 → M039 → M018 — revocare 204, proces nou, același task, /workspaces 401, "
          "identitate păstrată fără evenimente, parolă goală, Schimbă contul, formular gol "
          "fără sesiune sau cereri suplimentare.", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    # Private module instance. Keep the existing local proxy, session and failure cleanup.
    p.exercise = exercise
    try:
        p.run()
    except (rotation.Failure, p.intents.Failure, p.local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M008 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M008 — {type(error).__name__}")
