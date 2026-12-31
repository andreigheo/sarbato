#!/usr/bin/env python3
"""M062. Deliver the first real bootstrap response only after a second HOME and foreground."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
from types import SimpleNamespace
import json
import select
import signal
import socket
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("canvas_offline", Path(__file__).with_name("android-canvas-offline.py"))
setup = module_from_spec(spec)
spec.loader.exec_module(setup)
c, qa, studio, canvas = setup.c, setup.qa, setup.studio, setup.canvas
local, login, rotation, require = setup.local, setup.login, setup.rotation, setup.require
LOADING = "Se încarcă evenimentele…"


def foreground(activity):
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH),
            "Revenirea nu a reușit.")
    require(rotation.activity() == activity, "Revenirea a schimbat instanța Android.")


def waiting(label):
    nodes = rotation.snapshot()
    setup.protected(nodes)
    require(any(n.get("text") == label for n in nodes), "Lipsește verificarea accesului.")


def second_home(activity):
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 5
    while monotonic() < deadline:
        dump = local.shell("dumpsys", "activity", login.roles.ENTRY)
        if (b"Local Activity " + activity[1] + b" State:" in dump
                and b"mStopped=true" in dump and b"mResumed=false" in dump):
            c.note("second-stop", first_bootstrap_held=True)
            break
        sleep(.2)
    else:
        raise rotation.Failure("A doua trecere în fundal nu s-a încheiat.")
    foreground(activity)
    waiting(LOADING)
    canvas.capture("M062-second-return")


def delayed_bootstrap(listener, path, activity):
    # exchange validates the GET and the real NestJS status. Keep its exact response
    # in RAM, with the original Android socket still open across the second HOME.
    client, peer = listener.accept()
    with client:
        reply = bytearray()

        class Held:
            def __init__(self):
                self.settimeout = client.settimeout
                self.makefile = client.makefile
                self.sendall = reply.extend

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

        started = monotonic()
        qa.actions.exchange(SimpleNamespace(accept=lambda: (Held(), peer)), "GET", path, 200)
        require(reply, "Nu s-a primit răspunsul inițial.")
        c.note("bootstrap-held", cycle=1, status=200)
        second_home(activity)
        elapsed = monotonic() - started
        require(elapsed < 11 and not select.select([client], [], [], 0)[0],
                "Conexiunea inițială nu a rămas deschisă în timpul revenirii.")
        client.sendall(reply)
        reply.clear()
        c.note("bootstrap-released", cycle=1, after_second_return=True,
               elapsed_ms=round(elapsed * 1000), editor_visible=False)


def verify(workspace, activity):
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(12)
        sleep(7)  # let previous direct NestJS keep-alive connections expire
        qa.actions.quiet(listener)
        foreground(activity)
        base = "workspaces/" + workspace
        for cycle in (1, 2):
            for resource, path in (("workspaces", "workspaces"), ("me", "me"),
                                   ("bootstrap", base + "/bootstrap")):
                require(select.select([listener], [], [], 10)[0], "Lipsește o citire a contului.")
                if cycle == 1 and resource == "bootstrap":
                    delayed_bootstrap(listener, path, activity)
                    continue
                waiting(LOADING)
                if resource == "workspaces":
                    canvas.capture(f"M062-check-{cycle}")
                qa.actions.exchange(listener, "GET", path, 200)
                c.note("account-read", cycle=cycle, resource=resource, status=200, editor_visible=False)
        require(select.select([listener], [], [], 10)[0], "Lipsește recitirea schiței.")
        waiting(setup.BUSY)
        qa.actions.exchange(listener, "GET", base + "/invitation-site", 200)
        c.note("draft-read", cycle=2, status=200, editor_visible=False)
        c.screen(setup.driver.FIELD)
        require(rotation.activity() == activity, "Instanța nu s-a păstrat.")
        setup.editor(setup.PENDING)
        setup.driver.alignment("Stânga")
        canvas.capture("M062-resumed")
        qa.actions.quiet(listener)


def run():
    with qa.private_api(journey=True):
        canvas.preflight()
        require(qa.actions.rotation is rotation and canvas.SIZE == (500, 1055), "Profil diferit.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages):
            try:
                studio.step("M062 · nume provizoriu și prima trecere în fundal")
                with rotation.reverse(rotation.API[1]):
                    workspace = setup.wedding(owner)
                    activity = setup.background()
                studio.readback(owner, workspace, 0)
                studio.step("M062 · a doua revenire înaintea răspunsului inițial de acces")
                verify(workspace, activity)
                studio.readback(owner, workspace, 0)
                with rotation.reverse(rotation.API[1]):
                    canvas.toolbar("Înapoi fără aplicare")
                    c.screen("Modificări nesalvate")
                    c.back()
                    c.screen("Închizi invitația?")
                    c.click("Renunță la modificări")
                    c.dialog_button("Șterge")
                    studio.readback(owner, workspace, 0)
                    canvas.logout()
                require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
                c.note("verified", homes=2, account_checks=2, draft_reads=1, same_instance=True,
                       pending_name=True, versions=0, campaigns=0, recipients=0)
            except (Exception, SystemExit):
                try:
                    with rotation.reverse(rotation.API[1]):
                        c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android_canvas_second_home.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M062 · răspuns întârziat după al doilea HOME, acces reverificat și editor restabilit.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M062", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
