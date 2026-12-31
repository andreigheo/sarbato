#!/usr/bin/env python3
"""G19/G09. android-studio-revocation.py OUTPUT [back|canvas]. Revoke only a new local co-organizer."""
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import select
import signal
import socket
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("studio_plan", Path(__file__).with_name("android-studio-plan-flow.py"))
studio = module_from_spec(spec)
spec.loader.exec_module(studio)
model, runner, c, w, qa, require = studio.model, studio.runner, studio.c, studio.w, studio.qa, studio.require
login, rotation, local = runner.login, runner.rotation, runner.local
CANVAS = sys.argv[2:] == ["canvas"]
ROLE, HEIGHT = "couple_partner", 1055 if CANVAS else 1054
NAMES, EXTRA = "Ana & Mihai", "Local"
SUBTITLE = "Atelier privat"
RETURN = "Înapoi în editor"
DENIED = "Acces restricționat"


def invite(owner, partner, user, base, initial):
    require(not qa.api._request(partner, "/workspaces"), "Coorganizatorul are deja un eveniment.")
    entry = qa.api._request(owner, base + "/team-invitations", method="POST", expected=201,
                            csrf=qa.workspace.csrf(owner), body=dict(email=local.EMAIL, roleTemplate=ROLE))
    require(entry["email"] == local.EMAIL and entry["role"] == ROLE and entry["status"] == "pending"
            and base == "/workspaces/" + entry["workspaceId"], "Invitație de echipă diferită.")
    # Only the one new local Mailpit message. Do not follow the link or pass it to Android.
    subject = "Invitație în " + c.TITLE
    current = qa.actions.wait_delivery(initial, subject, inbox=lambda: qa.inbox(local.EMAIL))
    identifier, = current.keys() - initial.keys()
    mail = qa.message(local.EMAIL, identifier, subject)
    tokens = re.findall(r"(?<!\S)http://127\.0\.0\.1:3000/invitation\?token=([A-Za-z0-9_-]{43})(?=\s|$)", mail)
    require(len(tokens) == 1, "Invitație locală absentă sau ambiguă.")
    accepted = qa.api._request(partner, "/team-invitations/" + tokens.pop() + "/accept",
                               method="POST", expected=201, csrf=qa.workspace.csrf(partner))
    membership = str(UUID(accepted["membershipId"]))
    row = qa.api._request(partner, base + "/bootstrap")["membership"]
    caps = set(row["capabilities"])
    require(base == "/workspaces/" + accepted["workspaceId"] and row["id"] == membership
            and row["roleTemplate"] == ROLE and qa.api._request(partner, "/me")["user"]["id"] == user
            and {"invitation.read", "invitation.write", "workspace.billing.read"} <= caps
            and "workspace.billing.manage" not in caps, "Permisiuni incorecte pentru coorganizator.")
    return membership, current


def revoke(owner, partner, user, base, membership):
    route = base + "/members"
    rows = qa.api._request(owner, route)["members"]
    require(len(rows) == 2 and any(m["id"] == membership and m["userId"] == user and m["email"] == local.EMAIL
            and m["status"] == "active" and m["role"] == ROLE for m in rows),
            "Nu se poate confirma identitatea membrului sintetic.")
    qa.api._request(owner, route + "/" + membership, method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
    remaining, = qa.api._request(owner, route)["members"]
    require(remaining["role"] == "couple_owner" and remaining["userId"] != user
            and not qa.api._request(partner, "/workspaces"), "Acces păstrat sau alt membru eliminat.")
    for path in ("/bootstrap", model.SITE, model.SITE + "/versions", "/billing"):
        with partner.open(Request(qa.api._BASE + base + path), timeout=12) as response:
            payload = json.load(response)
            require(response.status == 403 and payload.get("code") == "FORBIDDEN" and "data" not in payload,
                    "Acces păstrat după retragerea apartenenței.")
    c.note("revoked", endpoints=4, status=403)


def hide_canvas():
    c.step("M062 · coorganizator, nume modificat fără aplicare")
    title = c.controls(NAMES)
    require(title.get("class") == "android.widget.TextView" and title.get("clickable") == "true",
            "Numele de pe copertă nu sunt selectabile.")
    rotation.tap(title)
    field = c.controls("Nume", editor=True)
    require(field.get("text") == NAMES and field.get("clickable") == "true", "Nume inițial diferit.")
    rotation.tap(field)
    local.shell("input", "keyevent", "KEYCODE_MOVE_END")
    local.shell("input", "text", EXTRA)
    nodes = rotation.snapshot()
    field, = rotation.fields(nodes)
    require(field.get("focused") == "true" and field.get("text") == NAMES + EXTRA
            and any(n.get("class") == "android.widget.TextView" and n.get("text") == NAMES + EXTRA for n in nodes),
            "Editarea activă nu apare și în previzualizare.")
    c.capture("M062-pending", HEIGHT)
    activity = rotation.activity()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 12
    while True:
        dump = local.shell("dumpsys", "activity", login.roles.ENTRY)
        if (b"Local Activity " + activity[1] + b" State:" in dump
                and b"mStopped=true" in dump and b"mResumed=false" in dump):
            c.note("stopped", pending=True, version=1)
            return activity
        require(monotonic() < deadline, "Editorul nu a ajuns în fundal.")
        sleep(.3)


def no_event(nodes):
    forbidden = (c.TITLE, SUBTITLE, "Pachet Pro", "Invitația mea", "Schiță salvată", studio.WORKSHOP,
                 "Vezi prețul și opțiunile", "Deschide abonamentul", "Salvează schița",
                 NAMES, EXTRA, "Înapoi fără aplicare", "Schiță nesalvată", "Continuă editarea")
    require(nodes and not any(marker in n.get(key, "") for n in nodes for key in ("text", "content-desc")
                              for marker in forbidden), "Conținut al evenimentului rămas vizibil după refuz.")


def resume_canvas(channel, activity):
    # Queue the two real account reads separately; inspect the loading screen before releasing each.
    c.step("M062 · revenire după retragere, fără afișarea copiei locale")
    host, port = rotation.API
    require(qa.actions.rotation is rotation, "Instanțe de test diferite.")
    channel.close()
    try:
        with socket.create_server((host, 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            sleep(7)  # Let the previous direct NestJS keep-alive expire.
            require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH),
                    "Revenirea din fundal nu a reușit.")
            for path in ("workspaces", "me"):
                require(select.select([listener], [], [], 10)[0], "Lipsește recitirea contului.")
                nodes = rotation.snapshot()
                no_event(nodes)
                require(any(n.get("text") == "Se încarcă evenimentele…" for n in nodes),
                        "Ecran de încărcare absent înainte de revalidare.")
                qa.actions.exchange(listener, "GET", path, 200)
                c.note("revalidation", resource=path, status=200, editor_visible=False)
            qa.actions.quiet(listener)
            require(rotation.activity() == activity, "Revenirea a schimbat instanța aplicației.")
    finally:
        channel.enter_context(rotation.reverse(port))


def exercise(owner, partner, user, initial, channel):
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require({"team.invite", "team.remove", "invitation.write", "workspace.billing.read"} <= grants,
            "Proprietarul nu are drepturile de pregătire.")
    w.assert_empty(owner, base)
    payload = dict(slug="qa-revoke-" + uuid4().hex, accessPolicy="TOKEN_ONLY", defaultLanguage="ro",
                   availableLanguages=["ro"], settings=dict(template="bujor"),
                   document=dict(sections=[dict(id="hero", type="hero", title="Copertă", visible=True,
                                                content=dict(names=NAMES if CANVAS else c.TITLE, subtitle=SUBTITLE))]))
    qa.api._request(owner, base + model.SITE + "/draft", method="PUT", csrf=qa.workspace.csrf(owner), body=payload)
    draft = model.draft(owner, base, 1)
    require(draft["draft"]["document"] == payload["document"] and not draft["publishedAt"], "Altă schiță.")
    before = studio.billing(owner, base)
    membership, messages = invite(owner, partner, user, base, initial)
    require(model.draft(partner, base, 1) == draft and studio.billing(partner, base) == before,
            "Schița sau abonamentul coorganizatorului diferă.")
    c.step("M062 · coorganizator cu acces la Fir de bujor" if CANVAS else
           "M236 · coorganizator cu drept de consultare a beneficiilor")
    # The partner may see an invitation shortcut without a task-plan summary.
    login.stop_localqa()
    c.launch()
    rotation.tap(login.welcome())
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click(c.TITLE)
    w.enter_more()
    c.click("Studio de invitații")
    c.screen("Schiță salvată")
    if CANVAS:
        activity = hide_canvas()
        require(model.draft(owner, base, 1) == draft and draft["draft"]["settings"]["template"] == "bujor",
                "Editarea a schimbat versiunea de pe server sau modelul diferă.")
        c.step("M062 · retragerea accesului în fundal")
    else:
        c.click(studio.WORKSHOP)
        w.wait_page(studio.WORKSHOP, studio.DISABLED, studio.MANUAL)
        c.click("Vezi pachetul Pro")
        nodes = w.wait_page("Pachet Pro", c.TITLE)
        c.capture("M236-partner", HEIGHT)
        c.inspect_controls(("Generarea grafică nu este disponibilă în acest atelier.", RETURN), nodes)
        c.step("M236 · retragerea accesului în prim-plan")
    revoke(owner, partner, user, base, membership)
    # M236 must remain in the foreground. M062 must revalidate before restoring a pending name.
    if CANVAS:
        resume_canvas(channel, activity)
    elif sys.argv[2:] == ["back"]:
        c.back()
    else:
        c.click(RETURN)
    nodes = c.screen(DENIED)
    c.inspect_controls(("Acest cont nu are acces la eveniment.", "Schimbă contul", "Înapoi la evenimente"), nodes)
    for tree in (nodes, rotation.snapshot()):
        no_event(tree)
        require(not rotation.fields(tree), "Câmp activ după retragerea accesului.")
    c.capture("M062-denied" if CANVAS else "M236-denied", HEIGHT)
    c.click("Înapoi la evenimente")
    empty = c.screen(login.EMPTY)
    no_event(empty)
    login.stop_localqa()
    c.launch()
    rotation.tap(login.welcome())
    empty = c.screen(login.EMPTY)
    no_event(empty)
    if CANVAS:
        c.capture("M062-empty-restart", HEIGHT)
    require(model.draft(owner, base, 1) == draft and studio.billing(owner, base) == before
            and not qa.api._request(owner, base + "/invitation-recipients")["items"]
            and not qa.api._request(owner, base + "/campaigns")["items"] and qa.inbox(local.EMAIL) == messages,
            "Modificare de schiță, plată sau distribuire neașteptată.")
    c.note("verified", version=1, published=False, transactions=0, events_after_restart=0,
           campaigns=0, recipients=0, revoked_from_canvas=CANVAS)
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def run():
    w.installed_apk()
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        address = "owner" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16)) as (owner, _, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (partner, user, initial), ExitStack() as channel:
            channel.enter_context(rotation.reverse(port))
            try:
                exercise(owner, partner, user, initial, channel)
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["back"], ["canvas"]):
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M062 · acces retras în fundal, editor ascuns la revenire, o versiune și zero campanii."
              if CANVAS else "PASS M236 · acces revocat în prim-plan, schiță și abonament neschimbate.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL revocare Studio", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
