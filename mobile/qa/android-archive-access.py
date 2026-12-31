#!/usr/bin/env python3
"""M108 și M228 · android-archive-access.py OUTPUT · localQa 500×1055, Mailpit local."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID

sys.dont_write_bytecode = True
from android_conference_closing import REQUESTS, open_row

spec = spec_from_file_location("archive_team", Path(__file__).with_name("android-studio-revocation.py"))
team = module_from_spec(spec)
spec.loader.exec_module(team)
c, w, qa, require = team.c, team.w, team.qa, team.require
login, local, rotation = team.login, team.local, team.rotation
HEIGHT = 1055
BUDGET, COPY = "Buget final", "Copie a datelor"
STATUS, RETURN = "Starea evenimentului", "Înapoi la exporturi"
REPORTS = "Exportă programul și rapoartele"
READ = "budget.read"


def grants(partner, base, membership):
    scope = qa.api._request(partner, base + "/bootstrap")
    event, member = scope["workspace"], scope["membership"]
    require(base == "/workspaces/" + event["id"] and event["status"] == "active"
            and event["eventType"] == "conference" and member["id"] == membership
            and member["roleTemplate"] == team.ROLE, "Alt eveniment sau alt coorganizator.")
    return set(member["capabilities"])


def denied_budget(partner, base):
    with partner.open(Request(qa.api._BASE + base + "/budget"), timeout=12) as response:
        body = json.load(response)
        require(response.status == 403 and body.get("code") == "FORBIDDEN" and "data" not in body,
                "Buget accesibil după retragerea dreptului.")
    c.note("budget-read", status=403, data=False)


def restrict_budget(owner, partner, user, base, membership, before):
    route = base + "/members"

    def checked(row):
        require(row["id"] == membership and row["userId"] == user and row["email"] == local.EMAIL
                and row["role"] == team.ROLE and row["status"] == "active",
                "Nu se confirmă identitatea coorganizatorului sintetic.")
        return row

    def current():
        rows = qa.api._request(owner, route)["members"]
        row, = [item for item in rows if item["userId"] == user]
        require(len(rows) == 2, "Echipă neașteptată.")
        return checked(row)

    member = current()
    require(READ in before and set(member["capabilities"]) == before, "Drepturi inițiale diferite.")
    version = member["version"]
    changed = qa.api._request(owner, route + "/" + membership, method="PATCH", csrf=qa.workspace.csrf(owner),
                              body=dict(version=version, capabilityOverrides=[dict(capability=READ, effect="deny")]))
    expected = before - {READ}
    require(all(row["version"] == version + 1 and set(row["capabilities"]) == expected
                for row in (checked(changed), current())) and grants(partner, base, membership) == expected,
            "Modificarea nu s-a limitat la citirea bugetului.")
    denied_budget(partner, base)
    listing, = qa.api._request(partner, "/workspaces")
    listed = set(listing["capabilities"])
    require(base == "/workspaces/" + listing["id"] and listing["role"] == team.ROLE
            and listing["status"] == "active" and listed in (before, expected),
            "Altă apartenență sau alte drepturi în lista evenimentelor.")
    c.note("grant-change", removed=[READ], ownerConfirmed=True, bootstrapConfirmed=True,
           listingMatchesBootstrap=listed == expected)
    if listed != expected:
        print("M108 · Lista generală păstrează dreptul vechi. Conferința refuză citirea bugetului.", flush=True)


def labels(nodes):
    return {n.get(key, "").strip() for n in nodes for key in ("text", "content-desc", "hint")}


def capture(nodes, name):
    require(not any("@" in value for value in labels(nodes)), "Captură omisă pentru protejarea adresei.")
    c.capture(name, HEIGHT)


def archive_and_status(budget):
    suffix = "partner" if budget else "no-budget"
    nodes = w.wait_page("Arhivă", c.TITLE)
    # Scan from the heading through the final report button so an off-screen row cannot pass as absent.
    seen = set()
    for attempt in range(5):
        seen.update(labels(nodes))
        require(not {COPY, "Solicită o copie", team.DENIED, "Am înțeles"}.intersection(seen)
                and (budget or BUDGET not in seen), "Comandă nepermisă în Arhivă.")
        if attempt == 0:
            capture(nodes, "M108-" + suffix)
        if REPORTS in seen and STATUS in seen:
            break
        local.shell("input", "swipe", "482", "830", "482", "525", "600")
        c.sleep(.4)
        nodes = rotation.snapshot()
    require({REPORTS, STATUS} <= seen and (BUDGET in seen) == budget, "Lista de exporturi nu corespunde rolului.")
    if attempt:
        capture(nodes, "M108-" + suffix + "-end")
    c.note("archive", role=team.ROLE, budget=budget, copy=False, reports=True)
    c.click(STATUS)
    nodes = w.wait_page("Arhivare", c.TITLE, "Eveniment activ")
    require(any(value.startswith("Arhivarea evenimentului nu este disponibilă") for value in labels(nodes))
            and COPY not in labels(nodes), "Stare incorectă a conferinței.")
    capture(nodes, "M228-" + suffix)
    c.controls(RETURN)
    return rotation.activity()


def hidden(nodes):
    forbidden = (c.TITLE, "Brasov", "Arhivă", "Arhivare", "Eveniment activ", BUDGET, COPY,
                 STATUS, RETURN, REPORTS, "Descarcă documente", "Solicită o copie")
    require(nodes and not rotation.fields(nodes) and not any(
        word in value for word in forbidden for value in labels(nodes)), "Date sau acțiuni rămase după refuz.")


def cleanup_failed_invite(owner, partner, base, actor, address, user, membership):
    """Resolve an interrupted POST from the owner's team, never by email alone."""
    route = base + "/members"

    def remaining():
        directory = qa.api._request(owner, route)
        current, = [row for row in directory["members"] if row["id"] == actor["id"]]
        require(current["userId"] == actor["userId"] != user and current["role"] == "couple_owner"
                and current["status"] == "active" and current["email"] == actor["email"] != address,
                "Proprietarul inițial nu mai poate fi confirmat.")
        return [row for row in directory["members"] if row["id"] != actor["id"]], directory["invitations"]

    members, pending = remaining()
    require(len(members) + len(pending) <= 1, "Echipă ambiguă la curățare.")
    if pending:
        invitation, = pending
        require(membership is None and invitation["status"] == "pending" and invitation["email"] == address
                and invitation["role"] == team.ROLE and base == "/workspaces/" + invitation["workspaceId"]
                and invitation["workspaceTitle"] == c.TITLE, "Invitația de probă nu poate fi identificată.")
        path = base + "/team-invitations/" + str(UUID(invitation["id"]))
    elif members:
        member, = members
        require(member["status"] == "active" and member["role"] == team.ROLE and member["email"] == address
                and member["userId"] == user and (membership is None or membership == member["id"]),
                "Apartenența de probă nu poate fi identificată.")
        path = route + "/" + str(UUID(member["id"]))
    else:
        path = None
    if path:
        qa.api._request(owner, path, method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
        require(remaining() == ([], []), "Curățarea echipei nu a fost confirmată.")
    require(not qa.api._request(partner, "/workspaces"), "Eveniment încă accesibil coorganizatorului.")
    c.note("team-cleanup", invitation=bool(pending), membership=bool(members), ownerOnly=True)


def exercise(owner, owner_id, partner, user, initial):
    membership = invited_base = messages = actor = None
    address = local.EMAIL

    def invite_author(workspace):
        nonlocal membership, invited_base, messages, actor
        directory = qa.api._request(owner, workspace + "/members")
        actor, = directory["members"]
        identity = qa.api._request(partner, "/me")["user"]
        require(not directory["invitations"] and actor["userId"] == owner_id != user
                and actor["role"] == "couple_owner" and actor["status"] == "active"
                and identity["id"] == user and identity["email"] == address
                and local.EMAIL == address and actor["email"] != address,
                "Echipa inițială nu aparține exclusiv probei.")
        invited_base = workspace
        membership, messages = team.invite(owner, partner, user, workspace, initial)
        return partner

    def no_exports():
        require(all(qa.api._request(account, REQUESTS)["items"] == [] for account in (owner, partner)),
                "Cerere de copie neașteptată.")
        c.note("data-requests", owner=0, partner=0)

    c.step("M108 · conferință privată cu un coorganizator")
    try:
        base, rights = w.prepare(owner, dated=True, draft_author=invite_author)
        require(membership and base == invited_base and {"team.read", "team.update_role", "team.remove"} <= rights,
                "Eveniment sau drepturi de pregătire diferite.")
        before = grants(partner, base, membership)
        require({READ, "wedding_day.read", "task.read"} <= before, "Drepturi inițiale insuficiente.")
        ledger = qa.api._request(owner, base + "/budget")
        require(ledger == qa.api._request(partner, base + "/budget"), "Bugetul inițial diferă.")
        no_exports()
        c.sign_in(expected="Evenimentele mele")
        w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
        c.click(c.TITLE)
        w.enter_more(c.TITLE, "După eveniment")
        c.click("După eveniment")
        open_row(c, w.wait_page("După eveniment", c.TITLE, "Lista finală"), "Arhivă")
        identity = archive_and_status(True)

        c.step("M228 · retragerea citirii bugetului în prim-plan")
        restrict_budget(owner, partner, user, base, membership, before)
        require(rotation.activity() == identity, "Activitatea s-a schimbat înainte de revenire.")
        c.click(RETURN)
        c.step("M108 · revenire fără buget și fără copia proprietarului")
        require(archive_and_status(False) == identity, "M228 a fost recreat.")
        no_exports()
        c.step("M228 · retragerea completă a accesului în prim-plan")
        team.revoke(owner, partner, user, invited_base, membership)
    except (Exception, SystemExit, KeyboardInterrupt):
        if invited_base:
            try:
                cleanup_failed_invite(owner, partner, invited_base, actor, address, user, membership)
            except (Exception, SystemExit) as cleanup_error:
                c.note("team-cleanup-not-confirmed", error=type(cleanup_error).__name__)
                print("M108 · Curățarea echipei nu a putut fi confirmată.", flush=True)
        raise

    denied_budget(partner, base)
    require(rotation.activity() == identity, "Altă activitate după revocare.")
    c.click(RETURN)
    nodes = c.screen(team.DENIED)
    hidden(nodes)
    require({local.EMAIL, "Acest cont nu are acces la eveniment.", "Înapoi la evenimente",
             "Schimbă contul"} <= labels(nodes), "Identitate sau comenzi diferite după refuz.")
    # Never capture denial or event selection. They display the account address.
    c.note("access-denied", sameAccount=True, hidden=True)
    c.click("Înapoi la evenimente")
    hidden(c.screen(login.EMPTY))
    require(not qa.api._request(partner, "/workspaces") and qa.inbox(local.EMAIL) == messages
            and qa.api._request(owner, base + "/budget") == ledger, "Acces reapărut, mesaj sau buget schimbat.")
    no_exports()
    w.assert_empty(owner, base)
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()
    c.note("verified", logout=True, eventCount=0, budgetUnchanged=True, newExports=0)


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
                qa.new_account(local.EMAIL, local.PASSWORD) as (partner, user, initial), rotation.reverse(port):
            require(owner_id != user, "Conturile de probă coincid.")
            try:
                exercise(owner, owner_id, partner, user, initial)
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
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M108/M228 · buget ascuns, acces retras, nicio cerere de copie.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M108/M228", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
