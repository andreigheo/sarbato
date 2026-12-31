#!/usr/bin/env python3
"""M211 → M041 → M018 · real co-organizer removal while an unsaved synthetic scan is in memory."""
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import select
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID

sys.dont_write_bytecode = True
from android_access_retry import drop_workspace_read
from android_resume_inflight import _relay
import android_scan_return as privacy


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scan = load("android-scan-flow")
access = load("android-expense-access")
runner, c, w, qa, require = scan.runner, scan.c, scan.w, scan.qa, scan.require
login, rotation, local = runner.login, runner.rotation, c.local
# Both helpers must use the scan runner's account, private API and activity.
access.c, access.login, access.rotation, access.local = c, login, rotation, local
team = access.team
team.c, team.qa, team.local = c, qa, local
HEIGHT = 1056
FILE = "Document-scanat.pdf"
DESCRIPTION = "NotaScanarePrivata"
PREVIEW = "Previzualizarea scanării PDF"
RIGHTS = {"document.read", "document.write", "document.upload"}


def hidden(nodes):
    markers = (c.TITLE, FILE, DESCRIPTION, PREVIEW, "Pagina îndreptată", "Fotografia documentului",
               "Document nou", "Document scanat", "Scanează documentul", "Folosește scanarea",
               "Renunță la fotografie", "Scanează din nou", "Salvează", "Clasificare privată", "O pagină A4")
    require(nodes and not rotation.fields(nodes) and not any(
        marker in node.get(field, "") for node in nodes for field in ("text", "content-desc", "hint")
        for marker in markers), "M211 — schiță sau informații private vizibile după retragere.")


def denied(partner, path):
    with partner.open(Request(qa.api._BASE + path), timeout=12) as response:
        body = json.load(response)
        require(response.status == 403 and body.get("code") == "FORBIDDEN" and "data" not in body,
                "M211 — lista documentelor a rămas accesibilă după retragere.")
    c.note("scan-documents-denied", status=403, data=False)


def revoked_return(activity):
    c.step("M211 · schiță ascunsă fără conexiune, după retragerea accesului")
    with _relay(c, qa) as listener:
        access.resume(activity)
        require(select.select([listener], [], [], 12)[0], "M211 — reverificarea nu a început.")
        privacy._protected(c, rotation.snapshot(), activity, (privacy.LOADING,))
        cookie = drop_workspace_read(listener)
        dropped = 1
        if select.select([listener], [], [], 1.5)[0]:
            require(secrets.compare_digest(cookie, drop_workspace_read(listener)), "M211 — sesiune schimbată.")
            dropped += 1
        privacy._offline(c, qa, c.screen(privacy.OFFLINE), activity)
        c.capture("M041-scan-revoked", HEIGHT)
        qa.actions.quiet(listener)
        c.note("scan-revoked-offline", droppedWorkspaceReads=dropped, hidden=True)
        c.step("M041 · reverificarea contului fără acces la scanare")
        rotation.tap(privacy._offline(c, qa, rotation.snapshot(), activity))
        # No bootstrap or document call is allowed once the workspace is gone.
        for route in ("workspaces", "me"):
            require(select.select([listener], [], [], 12)[0], "M211 — recitire absentă.")
            privacy._offline(c, qa, rotation.snapshot(), activity, busy=True)
            if route == "me":
                c.capture("M041-scan-revoked-waiting", HEIGHT)
            qa.actions.exchange(listener, "GET", route, 200, cookie=cookie)
            c.note("scan-revalidation", resource=route, hidden=True, status=200)
        nodes = c.screen(team.DENIED)
        hidden(nodes)
        require(rotation.activity() == activity and {local.EMAIL, "Acest cont nu are acces la eveniment.",
                "Înapoi la evenimente", "Schimbă contul"} <= {n.get("text") for n in nodes},
                "M018 — cont, activitate sau mesaj de refuz diferit.")
        qa.actions.quiet(listener)
        # M018 contains the account address. Keep only the assertions.
        c.note("scan-access-denied", sameActivity=True, sameAccount=True, hidden=True, retries=1)


def exercise(owner, partner, user, initial):
    c.step("M211 · conferință privată și coorganizator autorizat")
    c.sign_in()
    with ExitStack() as membership_cleanup:
        membership = messages = None

        def invite(base):
            nonlocal membership, messages
            membership, messages = team.invite(owner, partner, user, base, initial)
            membership_cleanup.callback(team.revoke, owner, partner, user, base, membership)
            return partner

        base, _ = w.prepare(owner, draft_author=invite)
        grants = runner.test_plan(owner, base, "PLUS")
        workspace = str(UUID(base.split("/")[-1]))
        path = "/documents?workspaceId=" + workspace
        scoped = qa.api._request(partner, base + "/bootstrap")
        require(base == "/workspaces/" + workspace and scoped["workspace"]["id"] == workspace
                and scoped["membership"]["id"] == membership and scoped["membership"]["roleTemplate"] == team.ROLE
                and RIGHTS | {"team.remove"} <= grants and RIGHTS <= set(scoped["membership"]["capabilities"])
                and not qa.api._request(partner, path)["items"], "M211 — acces inițial sau dosar diferit.")

        def empty():
            require(not qa.api._request(owner, path)["items"], "M211 — document salvat fără confirmare.")
            scan.media.no_upload(owner, base)

        empty()
        w.restore()
        w.enter_more()
        c.click("Documente")
        w.wait_page("Documente", scan.OPEN, "Nu am găsit documente.")
        image = scan.make_png()
        scan.media.make_png = lambda: image
        with scan.media.local_png() as name:
            uri = scan.source_uri(name, image)
            try:
                c.step("M211 · scanare sintetică privată, fără salvare")
                scan.choose(name)
                scan.crop()
                c.click("Folosește scanarea")
                w.wait_page("Document nou", FILE)
                original = scan.check_pdf("M211-access-before", PREVIEW, 18)
                c.click("Titlu, descriere și dosar")
                c.fill("Descriere, opțional", DESCRIPTION)
                c.step("M211 · revenire cu acces valabil la aceeași schiță")
                identity = access.background()
                access.resume(identity)
                w.wait_page("Document nou", FILE, "Ascunde detaliile")
                restored = scan.check_pdf("M211-access-restored", PREVIEW, 18)
                require(rotation.activity() == identity and original == restored
                        and c.controls("Descriere, opțional", editor=True).get("text") == DESCRIPTION
                        and c.controls("Clasificare privată · organizatori").get("checked") == "true",
                        "M211 — PDF, descriere sau clasificare pierdută cu acces valabil.")
                c.note("scan-authorized-return", sameActivity=True, samePreview=True, private=True, description=True)
                scan.source_uri(name, image, uri)
                empty()
                c.step("M211 · retragerea coorganizatorului cu schița în fundal")
                identity = access.background()
                membership_cleanup.close()
                denied(partner, path)
                revoked_return(identity)
                scan.source_uri(name, image, uri)
            finally:
                scan.close_picker()
        c.click("Înapoi la evenimente")
        hidden(c.screen(login.EMPTY))
        c.launch()
        rotation.tap(login.welcome())
        hidden(c.screen(login.EMPTY))
        require(not qa.api._request(partner, "/workspaces") and qa.inbox(local.EMAIL) == messages,
                "M211 — eveniment reapărut sau mesaj suplimentar.")
        denied(partner, path)
        empty()
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        c.note("scan-revocation-restart", hidden=True, events=0, documents=0, logout=True)


def run():
    w.installed_apk()
    require(not qa.private_env() and qa.actions.rotation is rotation, "Sunt necesare conturi noi și Mailpit local.")
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța privată nu a fost identificată.")
        address = "owner" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16)) as (owner, owner_id, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (partner, user, initial), \
                rotation.reverse(port), ExitStack() as stack:
            require(owner_id != user, "M211 — conturi identice.")
            runner.current_fixture = owner_id, owner, stack
            try:
                exercise(owner, partner, user, initial)
            except (Exception, SystemExit, KeyboardInterrupt):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-scan-access.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M211 · schiță păstrată cu acces valabil, ascunsă după retragere, fără încărcare.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M211", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
