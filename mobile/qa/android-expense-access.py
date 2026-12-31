#!/usr/bin/env python3
"""M205 · android-expense-access.py OUTPUT [offline] · localQa, 500×1056, Mailpit local."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import select
import signal
import socket
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


team = load("android-studio-revocation")
edit = load("android-budget-edit-flow")
c, w, qa, require = team.c, team.w, team.qa, team.require
login, local, rotation = c.login, c.local, c.rotation
# Seed only the owner's ledger, using the same private API as the team invitation.
edit.qa = qa
HEIGHT = 1056
PAGE = "Cheltuială nouă"
AMOUNT, DESCRIPTION, NOTE = "127.50", "MicrofonScena", "NotaPrivataTest"
FIELDS = (("Sumă (RON)", AMOUNT), ("Descriere", DESCRIPTION), ("Notițe private, opțional", NOTE))
STATE = "Stare · Angajată"
OFFLINE = "Nu ai conexiune"
RETRY = "Încearcă din nou"


def background():
    identity = rotation.activity()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 12
    while monotonic() < deadline:
        dump = local.shell("dumpsys", "activity", login.roles.ENTRY)
        if (b"Local Activity " + identity[1] + b" State:" in dump
                and b"mStopped=true" in dump and b"mResumed=false" in dump):
            c.note("background", draft=True)
            return identity
        sleep(.25)
    raise rotation.Failure("Formularul nu a trecut în fundal.")


def resume(identity):
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH)
            and rotation.activity() == identity, "Procesul sau activitatea s-a schimbat.")


def hidden(nodes):
    private = (c.TITLE, edit.CATEGORY, edit.LINE, PAGE, DESCRIPTION, NOTE, "127.5", "127,5",
               STATE, "Sumă (RON)", "Notițe private", "Adaugă o cheltuială", "Buget total")
    require(nodes and not rotation.fields(nodes) and not any(
        word in node.get(attr, "") for node in nodes for attr in ("text", "content-desc", "hint")
        for word in private), "Date din buget ori formular vizibile fără acces.")


def interruption(identity):
    # With the membership still active, drop just the fresh account read.
    # Do not log request headers, bypass the account check or fabricate a reply.
    from android_resume_inflight import _relay
    from android_access_retry import drop_workspace_read
    with _relay(c, qa) as listener:
        resume(identity)
        require(select.select([listener], [], [], 12)[0], "Nu a fost cerută reverificarea.")
        hidden(rotation.snapshot())
        cookie = drop_workspace_read(listener)
        dropped = 1
        if select.select([listener], [], [], 1.5)[0]:
            require(secrets.compare_digest(cookie, drop_workspace_read(listener)), "Altă sesiune la recitire.")
            dropped += 1
        nodes = c.screen(OFFLINE)
        hidden(nodes)
        require({OFFLINE, RETRY, "Verifică internetul și încearcă din nou."}
                == {n.get("text") for n in nodes if n.get("text")}, "Ecran offline neașteptat.")
        c.capture("M041-expense-valid", HEIGHT)
        qa.actions.quiet(listener)
        c.note("interruption", editorHidden=True, dropped=dropped)
    rotation.tap(qa.actions.button(rotation.snapshot(), RETRY))
    w.wait_page(PAGE, edit.LINE, "Categorie", edit.CATEGORY, STATE)
    check_draft()
    require(rotation.activity() == identity, "Activitatea s-a schimbat după reconectare.")
    c.capture("M205-retry", HEIGHT)
    c.note("retry-restored", sameActivity=True, fields=len(FIELDS), state=True)


def check_draft():
    for label, value in FIELDS:
        field = c.controls(label, editor=True)
        require(field.get("text") == value and field.get("enabled") == "true",
                "Valoare lipsă sau schimbată în formular.")
    c.controls(STATE)
    c.controls("Salvează")
    c.controls("Sumă (RON)", editor=True)


def denied_reads(partner, base):
    for suffix in ("/budget", "/expenses"):
        with partner.open(Request(qa.api._BASE + base + suffix), timeout=12) as response:
            body = json.load(response)
            require(response.status == 403 and body.get("code") == "FORBIDDEN" and "data" not in body,
                    "Registrul a rămas accesibil după retragere.")
    c.note("denied-reads", budget=403, expenses=403)


def revoked_return(identity, offline):
    # The direct reverse has already been removed. Let the previous HTTP connection expire.
    rotation.port_free()
    sleep(7)
    if offline:
        resume(identity)
        nodes = c.screen(OFFLINE)
        hidden(nodes)
        expected = {OFFLINE, RETRY, "Verifică internetul și încearcă din nou."}
        require(expected <= {n.get("text") for n in nodes} and all(
            n.get(k, "").strip() in {"", "Sarbato", *expected}
            for n in nodes for k in ("text", "content-desc", "hint")), "Ecran offline neașteptat.")
        c.capture("M205-offline", HEIGHT)
        c.note("offline", hidden=True)
    # Inspect the UI before each real account response. Do not retain headers or payloads.
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(12)
        if offline:
            rotation.tap(qa.actions.button(rotation.snapshot(), RETRY))
        else:
            resume(identity)
        for path in ("workspaces", "me"):
            require(select.select([listener], [], [], 12)[0], "Lipsește recitirea contului.")
            nodes = rotation.snapshot()
            hidden(nodes)
            marker = "Se verifică…" if offline else "Se încarcă evenimentele…"
            require(any(n.get("text") == marker for n in nodes), "Lipsește protecția la revalidare.")
            qa.actions.exchange(listener, "GET", path, 200)
            c.note("revalidation", resource=path, hidden=True)
        nodes = c.screen(team.DENIED)
        hidden(nodes)
        require(rotation.activity() == identity and {local.EMAIL, "Acest cont nu are acces la eveniment.",
                "Înapoi la evenimente", "Schimbă contul"} <= {n.get("text") for n in nodes},
                "Cont sau mesaj de acces diferit.")
        qa.actions.quiet(listener)
        # The denial screen includes the account email. Record only the assertions.
        c.note("access-denied", sameActivity=True, sameAccount=True, hidden=True)


def exercise(owner, partner, user, initial, port, offline):
    c.step("M205 · buget privat și coorganizator cu drept de editare")
    with rotation.reverse(port):
        c.sign_in()
        membership = messages = invited_base = None

        def invite_author(workspace):
            nonlocal membership, messages, invited_base
            invited_base = workspace
            membership, messages = team.invite(owner, partner, user, workspace, initial)
            return partner

        try:
            base, grants = w.prepare(owner, draft_author=invite_author if offline else None)
            require({"team.invite", "team.remove", "budget.write", "expense.read", "payment.read"} <= grants,
                    "Drepturi insuficiente pentru pregătirea registrului.")
            category, item = edit.seed(owner, base, with_payment=False)
            saved = qa.api._request(owner, base + "/budget")
            group, = saved["categories"]
            row, = saved["items"]
            require(group["id"] == category == row["categoryId"] and row["id"] == item
                    and all(base == "/workspaces/" + obj["workspaceId"] for obj in (saved["plan"], group, row))
                    and saved["plan"]["currency"] == "RON" and row["estimatedMinor"] == 32000,
                    "Poziție ori eveniment inițial diferit.")

            def unchanged():
                require(qa.api._request(owner, base + "/budget") == saved and all(
                    not qa.api._request(owner, base + suffix)["items"]
                    for suffix in ("/expenses", "/payments", "/payment-schedules")),
                    "Buget modificat, cheltuială, plată sau tranșă nesolicitată.")
                c.note("ledger", unchanged=True, expenses=0, payments=0, schedules=0)

            unchanged()
            if not offline:
                invite_author(base)
            require(invited_base == base and membership, "Alt eveniment după invitație.")
            c.step("M205 · acces la buget cu configurare " + ("proprie" if offline else "a organizatorului"))
            scope = qa.api._request(partner, base + "/bootstrap")
            require(base == "/workspaces/" + scope["workspace"]["id"]
                    and scope["membership"]["id"] == membership
                    and {"budget.read", "expense.read", "expense.write"} <= set(scope["membership"]["capabilities"]),
                    "Accesul coorganizatorului nu a fost confirmat.")
            for resource in ("dashboard", "onboarding", "budget"):
                with partner.open(Request(qa.api._BASE + base + "/" + resource), timeout=12) as response:
                    c.note("partner-read", resource=resource, status=response.status, author=offline)
                    if resource == "onboarding" and not offline:
                        require(response.status in (403, 409) or 500 <= response.status < 600,
                                "Configurarea privată a altui autor nu trebuie expusă.")
                        require("data" not in json.load(response), "Date returnate la refuzul configurării.")
                    else:
                        require(response.status == 200, "Citire indisponibilă pentru coorganizator.")
            login.stop_localqa()
            c.launch()
            rotation.tap(login.welcome())
            w.wait_page("Evenimentele mele", c.TITLE)
            c.click(c.TITLE)
            home = w.wait_page(c.TITLE, "Buget", "PLANUL TĂU")
            warning = "Configurarea nu este disponibilă momentan."
            require(any(n.get("text") == warning for n in home) == (not offline),
                    "Starea configurării nu corespunde autorului.")
            c.click("Buget")
            # The compact category caption is shorter than the card's touch target.
            nodes = w.wait_page("Buget", c.TITLE, "Buget total", edit.CATEGORY, "750,00 RON")
            rotation.tap(rotation.label(nodes, edit.CATEGORY))
            w.wait_page(edit.CATEGORY, edit.LINE)
            c.click(edit.LINE)
            w.wait_page(edit.LINE, edit.CATEGORY, "Cheltuieli")
            c.click("Adaugă o cheltuială")
            w.wait_page(PAGE, edit.LINE, "Categorie", edit.CATEGORY)
            for label, value in FIELDS:
                if label == "Notițe private, opțional":
                    c.click("Detalii opționale")
                c.fill(label, value, placeholder="0,00" if label == "Sumă (RON)" else None)
            c.click("Ascunde detaliile")
            c.click("Detalii opționale · 1 din 3")
            c.click("Stare · Planificată")
            rotation.tap(rotation.label(c.screen("Stare"), "Angajată"))
            check_draft()
            c.capture("M205-edit", HEIGHT)
            unchanged()
            c.step("M205 · revenire cu acces valabil, fără salvare")
            identity = background()
            resume(identity)
            w.wait_page(PAGE, edit.LINE, "Categorie", edit.CATEGORY, STATE)
            check_draft()
            c.capture("M205-restored", HEIGHT)
            c.note("draft-restored", fields=len(FIELDS), state=True, sameActivity=True)
            unchanged()
            if offline:
                c.step("M205 · întrerupere temporară cu drepturile păstrate")
                interruption(background())
                unchanged()
            c.step("M205 · retragerea accesului în fundal")
            identity = background()
        finally:
            # Only the membership just accepted by the synthetic partner can be revoked.
            if membership:
                team.revoke(owner, partner, user, invited_base, membership)
        denied_reads(partner, base)
        unchanged()

    c.step("M205 · revenire fără rețea și reconectare" if offline else "M205 · revenire după retragere")
    revoked_return(identity, offline)
    with rotation.reverse(port):
        c.click("Înapoi la evenimente")
        hidden(c.screen(login.EMPTY))
        c.launch()
        rotation.tap(login.welcome())
        hidden(c.screen(login.EMPTY))
        require(not qa.api._request(partner, "/workspaces") and qa.inbox(local.EMAIL) == messages,
                "Eveniment reapărut sau mesaj suplimentar.")
        denied_reads(partner, base)
        unchanged()
        w.assert_empty(owner, base)
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        c.note("restart", events=0, logout=True, hidden=True)


def run(offline):
    w.installed_apk()
    require(not qa.private_env() and qa.actions.rotation is rotation, "Sunt necesare conturi noi și Mailpit local.")
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța privată nu a fost identificată.")
        address = "owner" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16)) as (owner, _, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (partner, user, initial):
            try:
                exercise(owner, partner, user, initial, port, offline)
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
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["offline"]):
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run(sys.argv[2:] == ["offline"])
        print("PASS M205 · formular reluat cu acces, ascuns după revocare, registru neschimbat.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M205", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
