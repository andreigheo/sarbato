#!/usr/bin/env python3
"""M012 · HOME în timpul salvării, răspuns NestJS pierdut și recitire fără retrimitere."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import select
import signal
import socket
import sys
from time import monotonic, sleep
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("conflict", Path(__file__).with_name("android-budget-conflict.py"))
conflict = module_from_spec(spec)
spec.loader.exec_module(conflict)
summary, c, qa, require = conflict.summary, conflict.c, conflict.qa, conflict.require
login, local, rotation = c.login, c.local, c.rotation
PREFERENCES = sys.argv[2:] == ["preferences"]
FRAME = "M013" if PREFERENCES else "M012"


def verify_preferences():
    nodes = c.screen(summary.prefs.PAGE)
    for i, key in enumerate(summary.prefs.CHECKS):
        summary.prefs.check_box(c.visible_control(nodes, key), i in (0, 3))


def background(activity):
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 5
    while monotonic() < deadline:
        dump = local.shell("dumpsys", "activity", login.roles.ENTRY)
        if (b"Local Activity " + activity[1] + b" State:" in dump
                and b"mStopped=true" in dump and b"mResumed=false" in dump):
            c.note("stopped", patchPending=True)
            return
        sleep(.2)
    raise rotation.Failure(f"{FRAME} — formularul nu a trecut în fundal în timpul salvării.")


def lose_response(listener, base, draft, activity):
    """Reține cererea Android până la HOME. Răspunsul real rămâne exclusiv în memorie."""
    qa.actions.exchange(listener, "GET", "auth/csrf", 200)
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        header, payload = qa.actions.qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(header.startswith(f"PATCH /api/v1{base}/onboarding HTTP/".encode("ascii"))
                and re.findall(rb"(?im)^host:[ \t]*([^\r\n]+)", header) == [b"127.0.0.1:4000"]
                and re.findall(rb'(?im)^if-match:[ \t]*"([0-9]+)"\r?$', header) == [str(draft["version"]).encode()]
                and b"\r\ncookie:" in header.lower() and b"\r\nx-csrf-token:" in header.lower()
                and b"\r\ntransfer-encoding:" not in header.lower(), f"{FRAME} — cerere de salvare neașteptată.")
        if PREFERENCES:
            expected = dict(currentStep=draft["currentStep"],
                            existingProgress=dict(draft["existingProgress"], venue=True,
                                                  photoVideo=False, entertainment=False),
                            planningPreferences=dict(draft["planningPreferences"], weeklyTime="3-5"))
        else:
            expected = dict(currentStep=draft["currentStep"],
                            budget=dict(draft["budget"], budget="50001", currency="EUR"),
                            style=dict(draft["style"], styles=["garden", "traditional"]))
        require(payload == expected, f"{FRAME} — modificările telefonului nu corespund formularului.")
        background(activity)
        require(not select.select([client, listener], [], [], 0)[0],
                f"{FRAME} — conexiune închisă sau cerere suplimentară înainte de salvare.")
        with socket.create_connection(rotation.API, timeout=3) as api:
            api.settimeout(8)
            head = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
            api.sendall(head[:-2] + b"Connection: close\r\n\r\n" + raw[len(header):])
            response, result = qa.actions.qa.forward_json(api, SimpleNamespace(sendall=lambda _: None))
        require(response.split(b" ", 2)[1] == b"200", f"{FRAME} — serviciul nu a acceptat modificarea.")
        saved = result["data"]
        require(saved == dict(draft, **expected, version=draft["version"] + 1, updatedAt=saved["updatedAt"]),
                f"{FRAME} — versiune sau conținut diferit după salvare.")
        # Închiderea clientului fără niciun octet HTTP lasă rezultatul necunoscut telefonului.
    c.note("patch", status=200, before=draft["version"], after=saved["version"], responseDropped=True)
    qa.actions.quiet(listener)
    return saved


def protected():
    nodes = rotation.snapshot()
    private = (summary.prefs.PAGE, "Locație rezervată", "Lista începută", local.EMAIL, c.TITLE, summary.TITLE, summary.prefs.SUMMARY, "Bugetul și stilul",
               "PLANUL TĂU", "Brașov", "50.001", "50001", "Grădină", "Tradițional")
    require(nodes and not rotation.fields(nodes) and not any(
        marker in node.get(attr, "") for node in nodes for attr in ("text", "content-desc", "hint")
        for marker in private), f"{FRAME} — date expuse înaintea recitirii.")


def restore(listener, base, activity):
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH)
            and rotation.activity() == activity, f"{FRAME} — revenire în altă instanță Android.")
    for resource, path in (("workspaces", "workspaces"), ("me", "me"),
                           ("bootstrap", base[1:] + "/bootstrap"), ("draft", base[1:] + "/onboarding")):
        require(select.select([listener], [], [], 10)[0], f"{FRAME} — recitire lipsă.")
        if resource in ("workspaces", "bootstrap", "draft"):
            protected()
        # Se transmite doar GET-ul așteptat. Orice nouă încercare de scriere oprește proba.
        qa.actions.exchange(listener, "GET", path, 200)
        c.note("read", resource=resource, status=200)
    qa.actions.quiet(listener)
    nodes = c.screen(summary.prefs.SUMMARY)
    labels = ([summary.ROWS[3][0], "Locație rezervată · Rezumat săptămânal"] if PREFERENCES
              else [summary.ROWS[2][0], "50.001 EUR · Grădină, Tradițional"])
    row, = [n for n in nodes if n.get("clickable") == n.get("enabled") == "true"
            and [child.get("text") for child in n.iter("node") if child.get("text")]
            == labels]
    require(summary.TITLE in {n.get("text") for n in nodes} and not rotation.fields(nodes),
            f"{FRAME} — rezumatul nu corespunde nunții.")
    c.capture(f"{FRAME}-inflight-summary")
    rotation.tap(row)
    if PREFERENCES:
        verify_preferences()
    else:
        conflict.editor(*conflict.LOCAL)
    c.capture(f"{FRAME}-inflight-editor")
    qa.actions.quiet(listener)


def exercise(owner, port):
    c.step("M013 · locație rezervată" if PREFERENCES else "M012 · editarea sumei, monedei și stilurilor")
    with rotation.reverse(port):
        c.sign_in()
        base, draft = summary.prepare(owner)
        if PREFERENCES:
            rotation.tap(summary.reopen()[3])
            summary.prefs.page(True)
            c.click(summary.prefs.CHECKS[0])
            verify_preferences()
            c.capture("M013-inflight-local")
        else:
            rotation.tap(summary.reopen()[2])
            conflict.local_changes()
            (c.target / "M012-conflict-local.png").rename(c.target / "M012-inflight-local.png")
        summary.audit(owner, base, draft)
        activity = rotation.activity()

    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(12)
        sleep(7)  # Expiră conexiunile directe anterioare către instanța privată.
        qa.actions.quiet(listener)
        c.step(f"{FRAME} · HOME în timpul salvării și pierderea răspunsului")
        c.click(summary.prefs.VERIFY if PREFERENCES else "Continuă")
        saved = lose_response(listener, base, draft, activity)
        require(qa.api._request(owner, base + "/onboarding") == saved, f"{FRAME} — salvare neconfirmată pe server.")
        qa.actions.quiet(listener)
        c.step(f"{FRAME} · reverificarea accesului și recitirea schiței")
        restore(listener, base, activity)
        summary.audit(owner, base, saved)
        commercial = qa.api._request(owner, base + "/dashboard")["commercial"]
        require(commercial["currency"] == ("RON" if PREFERENCES else "EUR")
                and commercial["budget"]["targetTotalMinor"] == (5000000 if PREFERENCES else 5000100)
                and commercial["budget"]["configured"] is False, f"{FRAME} — estimarea citită de serviciu diferă.")
        for path in ("/payments", "/payment-schedules"):
            require(not qa.api._request(owner, base + path)["items"], f"{FRAME} — plăți sau scadențe neașteptate.")
        qa.actions.quiet(listener)
        c.note("verified", patches=1, retried=False, version=saved["version"], summary=True)

    with rotation.reverse(port):
        c.failure_logout()
        login.qa.no_saved_session()


def run(scenario=exercise):
    summary.w.installed_apk()
    with qa.private_api(journey=True):
        rotation.preflight(summary.HEIGHT, logout_only=bool(qa.private_env()))
        login.qa.no_saved_session()
        host, port = rotation.API
        require(qa.actions.rotation is rotation and host == "127.0.0.1" and port != 4000
                and qa.api._BASE == f"http://{host}:{port}/api/v1", f"{FRAME} — serviciu privat neidentificat.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages):
            try:
                scenario(owner, port)
                if not qa.private_env():
                    require(qa.inbox(local.EMAIL) == messages, f"{FRAME} — mesaj suplimentar.")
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
    if len(sys.argv) != 2 and not PREFERENCES:
        sys.exit("Utilizare — android-budget-inflight.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print(f"PASS {FRAME} · salvare unică, răspuns pierdut și rezumat recitit fără retrimitere.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print(f"FAIL {FRAME}", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
