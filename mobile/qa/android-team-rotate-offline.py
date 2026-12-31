#!/usr/bin/env python3
"""M204 → M041 → M204 · disconnect the first account read on return to portrait."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import select
import signal
import socket
import sys
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_resume_inflight import _relay, _turn

spec = spec_from_file_location("rotate_loss", Path(__file__).with_name("android-team-rotate-loss.py"))
loss = module_from_spec(spec)
spec.loader.exec_module(loss)
panel, fixture, ui, c, qa, rotation, require = (loss.panel, loss.fixture, loss.ui, loss.c, loss.qa,
                                           loss.rotation, loss.require)
OFFLINE = "Nu ai conexiune"
GUIDANCE = "Verifică internetul și încearcă din nou."
RETRY = "Încearcă din nou"
BUSY = "Se verifică…"


def disconnect(listener):
    # Close only this run's authenticated read, without forwarding it or inventing
    # an HTTP response. Compare the cookie only in memory on subsequent reads.
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        with client.makefile("rb") as stream:
            require(stream.readline(512).startswith(b"GET /api/v1/workspaces HTTP/"),
                    "La revenire se aștepta doar recitirea evenimentelor.")
            cookie = None
            remaining = 32768
            while True:
                line = stream.readline(remaining + 1)
                remaining -= len(line)
                require(remaining >= 0 and line.endswith(b"\r\n"), "Cerere incompletă.")
                if line == b"\r\n":
                    break
                if line[:7].lower() == b"cookie:":
                    require(cookie is None, "Sesiune duplicată.")
                    cookie = line[7:].strip()
            require(cookie and b"=" in cookie, "Sesiunea lipsește la revenire.")
            return cookie


def offline(nodes, activity, busy=False):
    loss.hidden(nodes)
    action = BUSY if busy else RETRY
    button = qa.actions.button(nodes, action)
    require(rotation.activity() == activity
            and sorted(" ".join(n.get("text").split()) for n in nodes if n.get("text")) ==
            sorted((OFFLINE, GUIDANCE, action))
            and all(n.get("content-desc", "") in ("", "Sarbato") for n in nodes)
            and button.get("enabled") == str(not busy).lower()
            and not any(n != button and n.get("clickable") == "true" for n in nodes),
            "M041 expune date, oferă altă acțiune sau permite o a doua reîncercare.")
    if not busy:
        panel.m.target(button, RETRY)
    return button


def restore(listener, base, *, cookie=None, activity=None):
    root = base.lstrip("/")
    reads = (("events", "workspaces"), ("account", "me"), ("access", root + "/bootstrap"),
             ("editor", root + "/members"), ("recipient", root + "/members"), ("tasks", root + "/tasks"))
    for label, route in reads:
        require(select.select([listener], [], [], 10)[0], "Recitirea selecției s-a oprit.")
        if activity is not None and label in ("events", "account", "access"):
            nodes = rotation.snapshot()
            offline(nodes, activity, busy=True)
            if label == "events":
                c.capture("M041-team-waiting", fixture.HEIGHT)
        if activity is not None and label == "editor":
            # Keep the draft invisible until the server confirms the team as well.
            # Detect the former fallback to Home without forwarding the wrong route.
            client, peer = listener.accept()
            with client:
                client.settimeout(5)
                if client.recv(128, socket.MSG_PEEK).startswith(f"GET /api/v1/{root}/dashboard ".encode()):
                    c.note("unexpected-home", selectionRestored=False)
                    raise rotation.Failure("Reîncercarea a deschis Acasă în locul panoului.")
                waiting = rotation.snapshot()
                loss.hidden(waiting)
                require(any(n.get("text") in (BUSY, "Verificăm accesul") for n in waiting),
                        "Editorul nu este protejat până la recitirea echipei.")
                qa.actions.exchange(SimpleNamespace(accept=lambda: (client, peer)), "GET", route, 200, cookie=cookie)
        else:
            qa.actions.exchange(listener, "GET", route, 200, cookie=cookie)
        c.note("android-read", resource=label, status=200, afterRetry=activity is not None)
    qa.actions.quiet(listener)


def rotate_offline(choice, base):
    original = rotation.activity()
    try:
        with _relay(c, qa) as listener:
            landscape = _turn(c, original, "1057x500")
            restore(listener, base)
            panel.landscape(choice)
            require(rotation.activity() == landscape, "Activitatea s-a schimbat în peisaj.")
            qa.actions.quiet(listener)
            c.step("M204 · revenire în portret fără conexiune")
            portrait = _turn(c, landscape, panel.BASE[0])
            cookie = disconnect(listener)
            dropped = 1
            # Android may reconnect once at the transport layer after an EOF.
            if select.select([listener], [], [], 1.5)[0]:
                require(secrets.compare_digest(disconnect(listener), cookie), "Sesiune diferită la reconectare.")
                dropped += 1
            nodes = c.screen(OFFLINE)
            offline(nodes, portrait)
            c.capture("M041-team-offline", fixture.HEIGHT)
            qa.actions.quiet(listener)
            c.note("offline", droppedWorkspaceReads=dropped, editorHidden=True, autoSubmit=False)
            c.step("M041 · o reîncercare explicită, aceeași sesiune și aceleași drepturi")
            rotation.tap(offline(rotation.snapshot(), portrait))
            restore(listener, base, cookie=cookie, activity=portrait)
            panel.portrait(choice, "offline-restored")
            require(rotation.activity() == portrait, "Reîncercarea a schimbat activitatea.")
            qa.actions.quiet(listener)
            c.note("restored", retries=1, sameSession=True, selectionPreserved=True,
                   changedAssigneePreserved=True, transfers=0, revocations=0)
    finally:
        if ui.display()[0] != panel.BASE[0]:
            ui.shell("wm", "size", panel.BASE[0])
            c.sleep(2)
        require(ui.display() == panel.BASE, "Profilul inițial nu a revenit.")


def exercise(owner, owner_id, base, actor, viewer, port):
    # Same synthetic accounts, one task, changed role, alternative assignee and
    # checkbox. The shared exercise cancels the confirmation and compares the
    # original task and both memberships before the separate fixture cleanup.
    previous = panel.rotate_panel
    try:
        panel.rotate_panel = lambda choice: rotate_offline(choice, base)
        panel.exercise(owner, owner_id, base, actor, viewer, port)
    finally:
        panel.rotate_panel = previous


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-rotate-offline.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    fixture.exercise = exercise
    try:
        fixture.run()
        print("PASS M204 · revenire fără conexiune, reîncercare și selecție păstrată fără transfer sau revocare.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
