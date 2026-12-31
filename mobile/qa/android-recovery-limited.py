#!/usr/bin/env python3
"""M042 · coorganizator cu workspace.update și planning.read, fără planning.write."""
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
from android_recovery_network import disconnected, retry_result, RETRY_INFO
import android_recovery_profiles as page


def load(name, file):
    spec = spec_from_file_location(name, Path(__file__).with_name(file))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


generation = load("generation", "android-generation-flow.py")
runner, c, w, qa, require = generation.runner, generation.c, generation.w, generation.qa, generation.require
login, rotation, local = runner.login, runner.rotation, c.local
team = load("team", "android-studio-revocation.py")
team.c, team.qa, team.local = c, qa, local
WRITE = "planning.write"
REVIEW = "Cu ce începeți?"


def limit(owner, partner, user, membership, check):
    base = check.base
    route = base + "/members"

    def member():
        row, = [m for m in qa.api._request(owner, route)["members"] if m["userId"] == user]
        require(row["id"] == membership and row["email"] == local.EMAIL
                and row["role"] == team.ROLE and row["status"] == "active",
                "Coorganizatorul sintetic nu a fost identificat.")
        return row

    original = member()
    before = set(original["capabilities"])
    require({"workspace.update", "planning.read", WRITE} <= before, "Drepturi inițiale incomplete.")
    changed = qa.api._request(owner, route + "/" + membership, method="PATCH", csrf=qa.workspace.csrf(owner),
                              body=dict(version=original["version"], capabilityOverrides=[
                                  dict(capability=WRITE, effect="deny")]))
    current = member()
    listing, = qa.api._request(partner, "/workspaces")
    bootstrap = qa.api._request(partner, base + "/bootstrap")
    scoped = bootstrap["membership"]
    expected = before - {WRITE}
    listed = set(listing["capabilities"])
    require(changed["id"] == scoped["id"] == membership and changed["userId"] == user
            and changed["version"] == current["version"] == original["version"] + 1
            and changed["role"] == scoped["roleTemplate"] == listing["role"] == team.ROLE
            and listing["id"] == bootstrap["workspace"]["id"] == check.saved["workspaceId"]
            and listing["status"] == bootstrap["workspace"]["status"] == "active"
            and set(changed["capabilities"]) == set(current["capabilities"]) == set(scoped["capabilities"])
            == expected and listed in (before, expected), "Drepturile sau evenimentul diferă.")
    # Lista generală poate conține încă drepturile rolului. Android trebuie să respecte /bootstrap.
    c.note("M042-limited-grants", workspaceUpdate=True, planningRead=True, planningWrite=False,
           listingMatchesBootstrap=listed == expected, planningApply="planning.apply" in expected)
    if listed != expected:
        print("AVERTISMENT M042 · lista generală păstrează dreptul de editare retras în eveniment.", flush=True)
    require(qa.api._request(partner, base + "/onboarding") == check.draft
            and qa.api._request(partner, base + "/plan-proposals")["items"] == [check.proposal]
            and qa.api._request(partner, check.detail) == check.saved, "Propunere inaccesibilă sau diferită.")
    row = next(item for item in check.rows if item["included"])
    request = Request(qa.api._BASE + check.detail, method="PATCH",
                      data=json.dumps(dict(itemUpdates=[dict(id=row["id"], included=True)])).encode(),
                      headers={"Content-Type": "application/json", "If-Match": str(check.saved["version"]),
                               "X-CSRF-Token": qa.workspace.csrf(partner)})
    with partner.open(request, timeout=12) as response:
        body = json.load(response)
        require(response.status == 403 and body.get("code") == "FORBIDDEN"
                and body.get("requiredCapability") == WRITE and "data" not in body,
                "Modificarea propunerii nu a fost refuzată.")
    c.note("M042-limited-proposal", listing=200, detail=200, patch=403)
    check.unchanged("after-denial")


def recovery(nodes, explanation, image):
    controls = {key: role for key, role in page.CONTROLS.items() if key != page.MANUAL}
    expected = {"Sarbato": "ImageView", page.PAGE: "TextView", explanation: "TextView",
                page._identity(c): "TextView", **controls}
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    rect = page.ui.bounds(scroll.attrib)
    require(scroll.get("scrollable") == "false" and not rotation.fields(nodes),
            "Recuperarea nu se poate verifica integral în fereastra de referință.")
    boxes = {}
    for node in nodes:
        label = " ".join((node.get("content-desc") or node.get("text") or "").split())
        active = node.get("clickable") == "true"
        if not label and not active:
            continue
        require(label in expected and node.get("class") == "android.widget." + expected[label]
                and active == (label in controls) and login.roles.inside(node.attrib, rect),
                "Comandă nepermisă, text incorect sau rol inaccesibil.")
        box = x, y, r, b = page.ui.bounds(node.attrib)
        require(label not in boxes and all(r <= l0 or b <= t0 or x >= r0 or y >= b0
                                           for l0, t0, r0, b0 in boxes.values()), "Elemente suprapuse.")
        if active:
            require(node.get("focusable") == node.get("enabled") == "true" and min(r-x, b-y) >= 60,
                    "Comandă dezactivată sau sub 48 dp.")
        boxes[label] = box
    require(boxes.keys() == expected.keys(), "Recuperare incompletă.")
    c.capture(image)
    c.note("M042-limited-controls", image=image, manual=False, controls={k: boxes[k] for k in controls})


def exercise(owner, partner, user, initial):
    workspace = membership = messages = None

    def invite(base):
        nonlocal workspace, membership, messages
        require(not qa.api._request(partner, "/workspaces"), "Contul secundar nu este izolat.")
        initial_team = qa.api._request(owner, base + "/members")
        require(len(initial_team["members"]) == 1 and not initial_team["invitations"],
                "Evenimentul sintetic are deja colaboratori.")
        workspace = base
        membership, messages = team.invite(owner, partner, user, base, initial)
        return partner

    try:
        scenario(owner, partner, user, invite, lambda: (membership, messages))
    finally:
        if workspace is not None:
            original = sys.exc_info()[1]
            try:
                # The flow may fail between accepting the invitation and returning its ID.
                directory = qa.api._request(owner, workspace + "/members")
                for row in directory["invitations"]:
                    if (row["email"] == local.EMAIL and row["status"] == "pending" and row["role"] == team.ROLE
                            and workspace == "/workspaces/" + row["workspaceId"]):
                        qa.api._request(owner, workspace + "/team-invitations/" + str(UUID(row["id"])),
                                        method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
                for row in directory["members"]:
                    if row["userId"] == user and row["email"] == local.EMAIL and row["role"] == team.ROLE:
                        team.revoke(owner, partner, user, workspace, str(UUID(row["id"])))
                final = qa.api._request(owner, workspace + "/members")
                require(len(final["members"]) == 1 and not final["invitations"]
                        and not qa.api._request(partner, "/workspaces"), "Acces rămas după probă.")
                c.note("limited-cleanup", ownerOnly=True, invitations=0)
            except (Exception, SystemExit) as exc:
                c.note("limited-cleanup-failed", error=type(exc).__name__)
                if original is None:
                    raise


def scenario(owner, partner, user, invite, credentials):
    # Folosim pregătirea din recovery-access, care se oprește înainte de a aplica planul.
    generation.RECOVERY = "access"
    base, proposal = generation.exercise(owner, invite)
    membership, messages = credentials()
    # prepare() hands onboarding to the invited account. Only the draft author
    # can read it. Also confirm the owner sees the same shared proposal.
    check = generation.RecoveryCheck(partner, base, proposal)
    require(qa.api._request(owner, check.detail) == check.saved, "Propunerea diferă între conturi.")
    nodes = c.screen(REVIEW)
    check.selection(nodes, "before-denial")
    choices = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    require(len(choices) == 4 and all(n.get("enabled") == "true" for n in choices),
            "Selecția inițială nu permite editare.")
    c.step("M042 · restrângerea editării propunerii și recitirea accesului")
    limit(owner, partner, user, membership, check)
    w.restore()
    c.controls(page.PROPOSAL)
    c.step("M042 · recuperare fără conexiune și fără opțiunea de continuare manuală")
    with disconnected(c):
        c.click(page.PROPOSAL)
        recovery(c.screen(page.PAGE), page.DETAILS, "M042")
        c.click(page.RETRY)
        recovery(retry_result(c), RETRY_INFO, "M042-limited-retry")
        check.unchanged("offline-retry")
    c.step("M042 · revenire la selecția salvată fără drept de editare")
    c.click(page.RETRY)
    nodes = c.screen(REVIEW)
    check.selection(nodes, "limited")
    choices = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    require(len(choices) == 4 and all(n.get("enabled") == "false" for n in choices)
            and not any(n.get("text") == "Poți modifica sarcinile înainte să aplici planul." for n in nodes)
            and not any(n.get("content-desc", "").startswith("Modifică sarcina ") for n in nodes),
            "Selecția sau redenumirea sunt accesibile fără planning.write.")
    c.capture("M016-limited")
    c.back()
    w.wait_page(c.TITLE, "PLANUL TĂU", page.PROPOSAL)
    check.unchanged("after-return")
    require(qa.api._request(owner, check.detail) == check.saved and not qa.api._request(owner, base + "/tasks")["items"],
            "Propunerea proprietarului s-a schimbat după reconectare.")
    require(qa.inbox(local.EMAIL) == messages, "Mesaj suplimentar în căsuța privată.")
    c.failure_logout()
    login.qa.no_saved_session()
    c.note("M042-limited", disabledChoices=len(choices), unchanged=True, logout=True)


def run():
    w.installed_apk()
    require(not qa.private_env() and qa.actions.rotation is rotation, "Profilul necesită Mailpit local.")
    with qa.private_api(journey=True):
        rotation.preflight(1055)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța privată nu a fost identificată.")
        address = "owner" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16)) as (owner, owner_id, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (partner, user, initial), rotation.reverse(port):
            require(owner_id != user, "Conturi sintetice identice.")
            try:
                exercise(owner, partner, user, initial)
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-recovery-limited.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M042 · recuperare cu citire permisă, editare refuzată și selecție păstrată.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M042", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
