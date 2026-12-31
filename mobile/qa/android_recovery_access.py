"""M042 · retragerea accesului coorganizatorului în prim-plan sau în fundal, fără conexiune."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import select
import socket
from time import monotonic
from types import SimpleNamespace
from urllib.request import Request
from uuid import UUID

from android_proposal_profiles import tasks


def _background(runner):
    c, rotation = runner.c, runner.rotation
    activity = rotation.activity()
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    for _ in range(25):
        state = c.local.shell("dumpsys", "activity", runner.login.roles.ENTRY)
        if (b"Local Activity " + activity[1] + b" State:" in state
                and b"mStopped=true" in state and b"mResumed=false" in state):
            c.note("M042-stopped")
            return activity
        c.sleep(.2)
    raise rotation.Failure("M042 — activitatea nu a ajuns în fundal.")


def _resume(runner, activity):
    runner.require(b"Status: ok" in runner.local.shell("am", "start", "-W", *runner.login.roles.LAUNCH)
                   and runner.rotation.activity() == activity, "M042 — altă instanță la revenire.")


def _denied_proposals(runner, partner, route, detail):
    for path in (route, detail):
        with partner.open(Request(runner.qa.api._BASE + path), timeout=12) as response:
            body = json.load(response)
            runner.require(response.status == 403 and body.get("code") == "FORBIDDEN" and "data" not in body,
                           "M042 — date despre propunere accesibile după retragere.")
    runner.c.note("M042-proposal-denied", listing=403, detail=403, data=False)


def _offline_page(runner, pending=False):
    # Butonul offline și reîncercarea propunerii au aceeași etichetă.
    # Verificăm exclusiv conținutul paginii fără conexiune, inclusiv în timpul citirilor.
    title = "Nu ai conexiune"
    label = "Se verifică…" if pending else "Încearcă din nou"
    nodes = runner.rotation.snapshot() if pending else runner.c.screen(title)
    expected = {title, label, "Verifică internetul și încearcă din nou."}
    runner.require(expected <= {n.get("text") for n in nodes} and not runner.rotation.fields(nodes)
                   and all(n.get(k, "").strip() in {"", "Sarbato", *expected}
                           for n in nodes for k in ("text", "content-desc", "hint")),
                   "M042 — informații private vizibile sau stare offline incorectă.")
    button = runner.qa.actions.button(nodes, label)
    runner.require(button.get("enabled") == ("false" if pending else "true")
                   and (pending or button.get("clickable") == "true"),
                   "M042 — starea butonului offline nu corespunde.")
    return button


def _return_after_denial(runner, listener, hidden, restricted):
    c, qa, rotation, require = runner.c, runner.qa, runner.rotation, runner.require
    c.step("M042 · revenire după refuz înaintea răspunsului cu lista evenimentelor")
    activity = _background(runner)
    qa.actions.quiet(listener)
    _resume(runner, activity)

    # exchange validează ruta, metoda și statusul NestJS. Oprim doar primul
    # răspuns înaintea primului octet transmis, fără a stoca antete sau corp.
    client, peer = listener.accept()
    with client:
        started = monotonic()

        class Gate:
            settimeout = client.settimeout
            makefile = client.makefile
            checked = False

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def sendall(self, data):
                if not self.checked:
                    nodes = rotation.snapshot()
                    hidden(nodes)
                    require(any(n.get("text") == "Se încarcă evenimentele…" for n in nodes)
                            and all("@" not in n.get(k, "") for n in nodes for k in ("text", "content-desc", "hint")),
                            "M042 — lipsește verificarea la revenire.")
                    c.capture("M042-access-pending")
                    elapsed = monotonic() - started
                    require(elapsed < 11 and not select.select([client, listener], [], [], 0)[0],
                            "M042 — conexiune închisă sau cerere suplimentară în așteptare.")
                    c.note("M042-access-held", resource="workspaces", status=200, hidden=True,
                           sameActivity=True, elapsedMs=round(elapsed * 1000))
                    self.checked = True
                client.sendall(data)

        gate = Gate()
        relay = SimpleNamespace(accept=lambda: (gate, peer), fileno=listener.fileno)
        qa.actions.exchange(relay, "GET", "workspaces", 200)
        require(gate.checked, "M042 — lipsă verificare în așteptare.")
    qa.actions.exchange(listener, "GET", "me", 200)
    restricted()
    require(rotation.activity() == activity, "M042 — activitate schimbată după recitire.")
    qa.actions.quiet(listener)
    c.note("M042-access-returned", restricted=True, accountReads=2)


def _exercise(runner, generate, team, owner, partner, user, initial, port, offline):
    c, qa, w, rotation, login = runner.c, runner.qa, runner.w, runner.rotation, runner.login
    require = runner.require
    membership = messages = None

    def invite(base):
        nonlocal membership, messages
        membership, messages = team.invite(owner, partner, user, base, initial)
        return partner

    with rotation.reverse(port):
        base, proposal = generate(owner, invite)
        route = base + "/plan-proposals"
        detail = route + "/" + str(UUID(proposal["id"]))
        saved = qa.api._request(owner, detail)
        titles = [item["title"] for item in tasks(saved)]
        require(membership and titles and proposal["status"] == "ready_for_review"
                and qa.api._request(partner, base + "/onboarding")["status"] == "ready"
                and qa.api._request(partner, route)["items"] == [proposal]
                and qa.api._request(partner, detail) == saved
                and not qa.api._request(owner, base + "/tasks")["items"], "Propunere inițială incorectă.")
        w.restore()
        c.controls("Propunerea de plan")

    c.step("M042 · propunere inaccesibilă înainte de retragerea accesului")
    rotation.port_free()
    c.sleep(7)  # Se închide conexiunea reutilizabilă cu instanța privată.
    c.click("Propunerea de plan")
    nodes = c.screen("Planul nu e gata")
    identity, = [n.get("text") for n in nodes if n.get("text", "").startswith(c.TITLE + " · ")]
    day = identity.removeprefix(c.TITLE + " · ")
    require(day and day[0].isdigit() and all("@" not in n.get(k, "") for n in nodes
                                            for k in ("text", "content-desc", "hint")),
            "M042 — dată absentă sau adresă vizibilă în ecranul de recuperare.")
    retry = "Încearcă din nou"
    c.controls(retry)
    c.capture("M042-access-before")
    c.step("M042 · retragerea accesului în fundal" if offline else "M042 · retragerea accesului cu ecranul deschis")
    if offline:
        activity = _background(runner)
    team.revoke(owner, partner, user, base, membership)
    _denied_proposals(runner, partner, route, detail)

    def hidden(nodes):
        forbidden = (c.TITLE, day, "Planul nu e gata", "Am salvat detaliile evenimentului",
                     retry, "Continuă manual", "Înapoi acasă", "Propunerea de plan", "Cu ce începeți?",
                     "Sarcini selectate", "Aplică planul", "PLANUL TĂU", *titles)
        require(nodes and not rotation.fields(nodes) and not any(
            marker in n.get(key, "") for n in nodes for key in ("text", "content-desc", "hint") for marker in forbidden
        ), "Date sau comenzi ale evenimentului vizibile după refuz.")

    def restricted():
        nodes = c.screen(team.DENIED)
        hidden(nodes)
        # Textul de explicație nu este o țintă tactilă. Adresa rămâne exclusiv în memorie.
        require({c.local.EMAIL, "Acest cont nu are acces la eveniment."} <= {n.get("text") for n in nodes},
                "M042 — alt cont sau mesaj de refuz absent.")
        c.inspect_controls(("Schimbă contul", "Înapoi la evenimente"), nodes)
        hidden(rotation.snapshot())
        c.note("M042-restricted", sameAccount=True, hidden=True, actions=2)

    if offline:
        c.step("M042 · revenire fără rețea după retragere")
        rotation.port_free()
        _resume(runner, activity)
        _offline_page(runner)
        c.capture("M042-access-offline")
        c.note("M042-access-offline", sameActivity=True, hidden=True)

    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        if offline:
            c.step("M042 · reconectare și verificarea contului înainte de afișare")
            qa.actions.quiet(listener)
            rotation.tap(_offline_page(runner))
            for path in ("workspaces", "me"):
                require(select.select([listener], [], [], 12)[0], "M042 — lipsește recitirea contului.")
                _offline_page(runner, pending=True)
                qa.actions.exchange(listener, "GET", path, 200)
                c.note("M042-access-revalidated", resource=path, status=200, hidden=True)
            restricted()
            require(rotation.activity() == activity, "M042 — instanță schimbată după reconectare.")
            qa.actions.quiet(listener)
        else:
            c.step("M042 · reîncercare după revocare")
            button = c.controls(retry)
            require(button.get("class") == "android.widget.Button" and button.get("clickable") == "true",
                    "Comanda de reîncercare nu este disponibilă.")
            qa.actions.quiet(listener)
            rotation.tap(button)
            qa.actions.exchange(listener, "GET", base.lstrip("/") + "/onboarding", 403)
            c.note("M042-denied", method="GET", resource="onboarding", status=403)
            restricted()
            qa.actions.quiet(listener)
            _return_after_denial(runner, listener, hidden, restricted)

    with rotation.reverse(port):
        c.step("M042 · listă goală, repornire și deconectare")
        c.click("Înapoi la evenimente")
        hidden(c.screen(login.EMPTY))
        login.stop_localqa()
        c.launch()
        rotation.tap(login.welcome())
        empty = c.screen(login.EMPTY)
        hidden(empty)
        require(all("@" not in n.get(k, "") for n in empty for k in ("text", "content-desc", "hint")),
                "M042 — adresa contului apare în lista goală.")
        c.capture("M042-access-restarted")
        require(qa.api._request(partner, "/workspaces") == [] and qa.inbox(c.local.EMAIL) == messages,
                "Eveniment reapărut sau mesaj suplimentar.")
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
    require(qa.api._request(owner, route)["items"] == [proposal]
            and qa.api._request(owner, detail) == saved
            and not qa.api._request(owner, base + "/tasks")["items"], "Propunere modificată sau aplicată.")
    c.note("M042-verified", offline=offline, restart=True, logout=True, unchanged=True, proposals=1, tasks=0)


def run(runner, generate, offline=False):
    c, qa, rotation, login = runner.c, runner.qa, runner.rotation, runner.login
    spec = spec_from_file_location("team", Path(__file__).with_name("android-studio-revocation.py"))
    team = module_from_spec(spec)
    spec.loader.exec_module(team)
    team.c, team.qa, team.local = c, qa, c.local
    runner.w.installed_apk()
    runner.require(not qa.private_env() and qa.actions.rotation is rotation, "Profilul necesită Mailpit local.")
    with qa.private_api(journey=True):
        rotation.preflight(1055)
        login.qa.no_saved_session()
        host, port = rotation.API
        runner.require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                       "Instanța privată nu a fost identificată.")
        address = "owner" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16)) as (owner, _, _), \
                qa.new_account(c.local.EMAIL, c.local.PASSWORD) as (partner, user, initial):
            try:
                _exercise(runner, generate, team, owner, partner, user, initial, port, offline)
            except (Exception, SystemExit):
                try:
                    with rotation.reverse(port):
                        c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()
