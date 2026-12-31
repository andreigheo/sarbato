#!/usr/bin/env python3
"""M020 → M041. Choose the third event offline and retry without selecting it again."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("events", Path(__file__).with_name("android-event-list.py"))
events = module_from_spec(spec)
spec.loader.exec_module(events)
c, w, qa, require = events.c, events.w, events.qa, events.require
local, login, rotation = c.local, events.runner.login, c.rotation
OFFLINE = "Nu ai conexiune"
INFO = "Verifică internetul și încearcă din nou."
RETRY = "Încearcă din nou"
CONFERENCE = events.EVENTS[2]


def offline_frame(activity):
    retry, nodes = c.intents.wait_for(local, "Button", RETRY, timeout=22)
    texts = [" ".join(n.get("text", "").split()) for n in nodes]
    require(all(texts.count(label) == 1 for label in (OFFLINE, INFO, RETRY))
            and set(texts) <= {"", OFFLINE, INFO, RETRY}
            and all(n.get("content-desc", "") in ("", "Sarbato") for n in nodes)
            and not rotation.fields(nodes) and [n for n in nodes if n.get("clickable") == "true"] == [retry],
            "Ecranul fără conexiune expune date sau oferă alte acțiuni.")
    require(rotation.activity() == activity, "Instanța Android s-a schimbat înainte de reîncercare.")
    return events.tappable(retry)


def exercise(owner, port):
    c.step("M020 · trei evenimente, alegerea conferinței fără conexiune")
    ids = events.prepare(owner)
    require(CONFERENCE.kind == "conference" and len(ids) == 3, "Conferința nu este al treilea eveniment.")
    with rotation.reverse(port):
        c.sign_in(expected=events.LIST)
        events.listing()
        c.capture("M020")
        activity = rotation.activity()
        # Drain the previous HTTP keep-alive while still on M020. Exiting this
        # context removes only the reverse established by this private run.
        sleep(7)
        _, cards = events.listing()
    rotation.port_free()
    rotation.tap(cards[2])
    offline_frame(activity)
    rotation.port_free()
    c.capture("M041")
    c.note("offline", selected=CONFERENCE.kind, position=3, same_instance=True, private_content=False)
    events.readback(owner, ids)

    c.step("M041 · reîncercare în aceeași instanță, fără o nouă alegere")
    with rotation.reverse(port):
        # Reconnection alone must not navigate away or replay an event choice.
        rotation.tap(offline_frame(activity))
        nodes = w.wait_page(CONFERENCE.title, "PLANUL TĂU", "Participanți")
        texts = {n.get("text") for n in nodes}
        subtitle = " · ".join((CONFERENCE.label, "Proprietar", CONFERENCE.display_date))
        require(rotation.activity() == activity and subtitle in texts
                and not texts.intersection({events.LIST, events.CREATE, "Invitația ta", "Publică invitația"})
                and all(other.title not in texts and other.display_date not in texts
                        for other in events.EVENTS if other != CONFERENCE),
                "A fost deschis alt eveniment sau au rămas datele listei.")
        active = qa.api._request(owner, "/workspaces/" + ids[CONFERENCE] + "/bootstrap")
        row = active["workspace"]
        require(row["id"] == ids[CONFERENCE] and row["eventType"] == CONFERENCE.kind
                and row["title"] == CONFERENCE.title and row["eventDate"] == CONFERENCE.date
                and row["status"] == "active" and active["membership"]["roleTemplate"] == "couple_owner",
                "Conferința sau accesul la aceasta nu se confirmă.")
        c.capture("M020-conference-retry")
        c.note("recovered", same_instance=True, exact_conference=True, selections=1, retries=1)
        c.step("M020 · revenire la listă și deconectare")
        c.click(events.SWITCH)
        events.listing()
        c.capture("M020-return")
        events.readback(owner, ids)
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        c.note("verified", workspaces=3, conference_invitation=False, returned=True, logout=True)
    rotation.port_free()


def run():
    w.installed_apk()
    with qa.private_api(journey=True):
        rotation.preflight(1055, logout_only=bool(qa.private_env()))
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages):
            try:
                exercise(owner, port)
                if messages is not None:
                    require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            except (Exception, SystemExit):
                try:
                    with rotation.reverse(port):
                        c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-event-list-offline.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M020 · conferință aleasă fără conexiune, reîncercare, revenire și deconectare.")
    except (Exception, SystemExit) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M020", c.stage, type(exc).__name__, lines)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
