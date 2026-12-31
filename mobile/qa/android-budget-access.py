#!/usr/bin/env python3
"""M012 · pierderea accesului în timp ce coorganizatorul editează o schiță privată."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import signal
import socket
import sys
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


summary = load("android-setup-summary")
c, qa, w, require = summary.c, summary.qa, summary.w, summary.require
login, local, rotation = c.login, c.local, c.rotation
# Folosim fluxul de coorganizator cu aceeași identitate localQa și aceeași instanță privată.
team = load("android-studio-revocation")
team.c, team.qa, team.local = c, qa, local
PREFERENCES = sys.argv[2:] == ["preferences"]
SUMMARY = sys.argv[2:] == ["summary"]
RESUME = {"first-access": ("M022", 1, "Reia de la locație"), "second-access": ("M023", 2, "Reia de la buget")}.get(sys.argv[2] if len(sys.argv) > 2 else "")
FRAME = RESUME[0] if RESUME else "M014" if SUMMARY else "M013" if PREFERENCES else "M012"
PAGE = summary.prefs.SUMMARY if SUMMARY else summary.prefs.PAGE if PREFERENCES else summary.ROWS[2][0]


def denied_write(listener, base, saved):
    """Verifică exclusiv în memorie cererea telefonului și răspunsul serviciului local."""
    qa.actions.exchange(listener, "GET", "auth/csrf", 200)
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        header, payload = qa.actions.qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        route = f"POST /api/v1{base}/onboarding/complete" if SUMMARY else f"PATCH /api/v1{base}/onboarding"
        require(header.startswith(f"{route} HTTP/".encode("ascii"))
                and re.findall(rb"(?im)^host:[ \t]*([^\r\n]+)", header) == [b"127.0.0.1:4000"]
                and re.findall(rb'(?im)^if-match:[ \t]*"([0-9]+)"\r?$', header) == [str(saved["version"]).encode()]
                and b"\r\ncookie:" in header.lower() and b"\r\nx-csrf-token:" in header.lower()
                and b"\r\ntransfer-encoding:" not in header.lower(),
                "Cererea nu corespunde schiței private sau versiunii deschise.")
        if SUMMARY:
            require(b"\r\nidempotency-key:" in header.lower(), "Lipsește cheia finalizării.")
            expected = {}
        elif PREFERENCES:
            expected = dict(currentStep=saved["currentStep"],
                            existingProgress=dict(saved["existingProgress"], venue=True,
                                                  photoVideo=False, entertainment=False),
                            planningPreferences=dict(saved["planningPreferences"], weeklyTime="3-5"))
        else:
            expected = dict(currentStep=saved["currentStep"],
                            budget=dict(saved["budget"], budget="50001"),
                            style=dict(saved["style"], styles=["garden", "traditional"]))
        require(payload == expected, "Cererea nu conține exact modificările din formular.")
        with socket.create_connection(rotation.API, timeout=4) as api:
            api.settimeout(10)
            head = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
            api.sendall(head[:-2] + b"Connection: close\r\n\r\n" + raw[len(header):])
            response, result = qa.actions.qa.forward_json(api, client)
        require(response.split(b" ", 2)[1] == b"403" and result.get("code") == "FORBIDDEN"
                and "data" not in result, "Salvarea nu a fost refuzată pentru lipsa accesului.")
    c.note("android-complete" if SUMMARY else "android-patch", status=403, version=saved["version"], changes=[key for key in expected if key != "currentStep"])


def hidden(nodes):
    markers = ("Continuă configurarea", "Reia de la locație", "Reia de la buget", "Locație rezervată", "Lista începută", "Ce ați rezolvat?", "Pasul 4 din 4", c.TITLE, summary.TITLE, "Brașov", summary.WHEN, summary.prefs.SUMMARY, PAGE,
               "Buget estimat", "Pasul 3 din 4", "Grădină", "Tradițional", "Monedă · RON",
               "Salvează și ieși", "50.001", "50001", "50.000", "50000")
    require(nodes and not rotation.fields(nodes) and not any(
        marker in node.get(attr, "") for node in nodes for attr in ("text", "content-desc", "hint")
        for marker in markers), "Date sau câmpuri de editare vizibile după retragerea accesului.")


def exercise(owner, partner, user, initial, port):
    c.step(f"{FRAME} · coorganizator cu schiță proprie")
    with rotation.reverse(port):
        c.sign_in()
        membership = messages = None

        def invite_author(base):
            nonlocal membership, messages
            membership, messages = team.invite(owner, partner, user, base, initial)
            return partner

        base, saved = summary.prepare(owner, draft_author=invite_author, steps=RESUME[1] if RESUME else 4)
        require("workspace.update" in qa.api._request(partner, base + "/bootstrap")["membership"]["capabilities"]
                and qa.api._request(partner, base + "/onboarding") == saved,
                "Coorganizatorul nu poate edita aceeași schiță.")
        if RESUME:
            summary.resume.restore_setup(RESUME[2])
            button = c.controls(RESUME[2])
        elif SUMMARY:
            summary.reopen()
            capabilities = qa.api._request(partner, base + "/bootstrap")["membership"]["capabilities"]
            label = summary.GENERATE if {"planning.generate", "planning.read"} <= set(capabilities) else "Finalizează configurarea"
            button = c.controls(label)
        elif PREFERENCES:
            rotation.tap(summary.reopen()[3])
            summary.prefs.page(True)
            c.click(summary.prefs.CHECKS[0])
            nodes = c.screen(PAGE)
            for i, key in enumerate(summary.prefs.CHECKS):
                summary.prefs.check_box(c.visible_control(nodes, key), i in (0, 3))
        else:
            rotation.tap(summary.reopen()[2])
            field, = rotation.fields(c.screen(PAGE))
            require(field.get("text") == "50.000", "Valoare inițială diferită.")
            rotation.tap(field)
            local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL", "KEYCODE_1")
            c.click("Tradițional")
            nodes = c.screen(PAGE)
            field, = rotation.fields(nodes)
            require(field.get("text") == "50.001" and [n.get("text") for n in nodes
                    if n.get("checked") == "true"] == ["Grădină", "Tradițional"], "Editare locală absentă.")
        c.capture(f"{FRAME}-access-edit")
        c.step(f"{FRAME} · proprietarul retrage accesul în timpul editării")
        require(qa.api._request(partner, base + "/onboarding") == saved, "Schița a fost salvată înainte de revocare.")
        team.revoke(owner, partner, user, base, membership)

    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        c.sleep(7)  # Se închide conexiunea directă anterioară către instanța privată.
        if RESUME:
            c.step(f"{FRAME} · citire refuzată la reluare")
            rotation.tap(button)
            qa.actions.exchange(listener, "GET", base.lstrip("/") + "/onboarding", 403)
            c.note("denied", method="GET", status=403)
        else:
            c.step(f"{FRAME} · o singură salvare refuzată și ascunderea datelor")
            if SUMMARY:
                rotation.tap(button)
            else:
                summary.resume.save_exit()
            denied_write(listener, base, saved)
        nodes = c.screen(team.DENIED)
        hidden(nodes)
        c.inspect_controls(("Acest cont nu are acces la eveniment.", "Schimbă contul", "Înapoi la evenimente"), nodes)
        hidden(rotation.snapshot())
        c.capture(f"{FRAME}-access-denied")
        qa.actions.quiet(listener)

    with rotation.reverse(port):
        c.step(f"{FRAME} · lista goală și repornirea după retragerea accesului")
        c.click("Înapoi la evenimente")
        hidden(c.screen(login.EMPTY))
        login.stop_localqa()
        c.launch()
        rotation.tap(login.welcome())
        hidden(c.screen(login.EMPTY))
        c.capture(f"{FRAME}-access-restarted")
        require(qa.api._request(partner, "/workspaces") == [] and qa.inbox(local.EMAIL) == messages,
                "Eveniment reapărut sau mesaj suplimentar.")
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        c.note("restart", eventsAfterRestart=0, logout=True)
        # Only the author can read the draft. Restore membership after Android logout to audit it.
        restored, _ = team.invite(owner, partner, user, base, messages)
        require(qa.api._request(partner, base + "/onboarding") == saved, "Schița privată s-a modificat.")
        team.revoke(owner, partner, user, base, restored)
        c.note("finished", requests=1, writes=0, version=saved["version"], unchanged=True)


def run():
    w.installed_apk()
    require(not qa.private_env() and qa.actions.rotation is rotation, "Profilul necesită Mailpit local.")
    with qa.private_api(journey=True):
        rotation.preflight(summary.HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța privată nu a fost identificată.")
        address = "owner" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16)) as (owner, _, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (partner, user, initial):
            try:
                exercise(owner, partner, user, initial, port)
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
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print(f"PASS {FRAME} · acces retras, cerere refuzată, schiță intactă și date ascunse după repornire.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print(f"FAIL {FRAME}", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
