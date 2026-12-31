#!/usr/bin/env python3
"""M056 · android-notifications-access.py OUTPUT · Sarbato localQa 500×1055."""
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import select
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID
from xml.etree import ElementTree

sys.dont_write_bytecode = True
from android_resume_inflight import _relay


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixture = load("android-archive-access")
c, w, qa, require = fixture.c, fixture.w, fixture.qa, fixture.require
local, login, rotation, team = fixture.local, fixture.login, fixture.rotation, fixture.team
notices = load("android-notifications-flow")
# All account, projection and UI helpers must share the same private API.
notices.c, notices.w, notices.qa, notices.require = c, w, qa, require
ASSIGNED, TASK, READ = notices.ASSIGNED, "AtelierPrivatQA", "task.read"
SELF_ASSIGN = sys.argv[2:] == ["self"]


def hidden(nodes, *extra):
    forbidden = (TASK, "Marchează ca citită", "Marchează ca necitită", "Șterge notificarea",
                 "Sarcina nu mai este disponibilă.", "Marchează ca finalizată", *extra)
    labels = {n.get(key, "").strip().casefold() for n in nodes
              for key in ("text", "content-desc", "hint", "state-description")}
    # Event selection can legitimately offer "Deschide o invitație".
    require(nodes and "deschide" not in labels and not any(marker.casefold() in label
            for label in labels for marker in forbidden), "M056 — titlu sau comenzi de detaliu expuse.")


def tap_assignment():
    nodes = rotation.snapshot()
    hidden(nodes)
    require({"Notificări", "Toate", "Necitite", c.TITLE} <= {n.get("text") for n in nodes},
            "M056 — lista nu mai este în prim-plan.")
    row, = [n for n in nodes if n.get("clickable") == "true"
            and any(child.get("text") == ASSIGNED for child in n.iter("node"))]
    left, top, right, bottom = map(int, re.findall(r"-?\d+", row.get("bounds", "")))
    require(row.get("enabled") == "true" and min(right - left, bottom - top) >= 60
            and 0 <= left < right <= 500 and 0 <= top < bottom <= fixture.HEIGHT,
            "M056 — notificarea nu poate fi apăsată integral.")
    rotation.tap(row)


def pending(listener, activity):
    # A dump of the focused dialog alone would hide a leaked detail underneath.
    # Use the app's nodes in memory, without screenshots, files or XML logging.
    require(select.select([listener], [], [], 12)[0] and rotation.activity() == activity,
            "M056 — cerere absentă sau activitate recreată.")
    raw = local.adb("exec-out", "uiautomator dump --windows /dev/stdout | cat")
    xml = re.search(rb"<displays\b.*?</displays>", raw, re.S)
    require(xml, "M056 — ferestrele nu au putut fi inspectate.")
    nodes = [n for n in ElementTree.fromstring(xml[0]).iter("node") if n.get("package") == local.PKG]
    hidden(nodes)
    require({"Se verifică…", "Notificări", "Toate", "Necitite", ASSIGNED} <= {n.get("text") for n in nodes},
            "M056 — dialogul și lista de dedesubt nu sunt confirmate împreună.")


def seed(owner, partner, base, member, cleanup):
    require(not qa.api._request(owner, base + "/tasks")["items"], "M056 — sarcini inițiale neașteptate.")
    # Keep the original cross-account projection as a separate test. For the
    # self-assignment control, the owner remains the creator for safe cleanup.
    initial = dict(title=TASK) if SELF_ASSIGN else dict(title=TASK, isPrivate=True, assigneeMembershipId=member)
    task = notices.create(owner, base + "/tasks", initial)
    key = str(UUID(task["id"]))
    path = base + "/tasks/" + key

    def checked(account):
        row = qa.api._request(account, path)
        require(row["id"] == key and row["version"] == task["version"] and row["title"] == TASK
                and row["assigneeMembershipId"] == member and row["isPrivate"] is True,
                "M056 — identitatea sau conținutul sarcinii private s-a schimbat.")
        return row

    def remove():
        row = qa.api._request(owner, path)
        require(row["id"] == key and row["title"] == TASK and row["assigneeMembershipId"] in (None, member),
                "M056 — curățare oprită, sarcina nu mai aparține probei.")
        headers = {"If-Match": str(row["version"]), "X-CSRF-Token": qa.workspace.csrf(owner)}
        with owner.open(Request(qa.api._BASE + path, method="DELETE", headers=headers), timeout=12) as response:
            require(response.status == 200 and json.load(response)["data"]["deleted"], "M056 — curățare refuzată.")
        c.note("task-cleanup", deleted=True)

    cleanup.callback(remove)
    if SELF_ASSIGN:
        require(task["assigneeMembershipId"] is None and not task["isPrivate"],
                "M056 — sarcina a fost deja atribuită.")
        data = json.dumps(dict(assigneeMembershipId=member, isPrivate=True)).encode()
        request = Request(qa.api._BASE + path, method="PATCH", data=data,
                          headers={"Content-Type": "application/json", "If-Match": str(task["version"]),
                                   "X-CSRF-Token": qa.workspace.csrf(partner)})
        with partner.open(request, timeout=16) as response:
            require(response.status == 200, "M056 — coorganizatorul nu și-a atribuit sarcina.")
            saved = json.load(response)["data"]
        require(saved["version"] == task["version"] + 1 and saved["id"] == key,
                "M056 — altă sarcină sau versiune.")
        task = saved
        c.note("self-assigned", private=True, sameTask=True)
    original = checked(owner)
    checked(partner)
    rows = notices.wait_projection(partner, base, {"task_assigned"})
    notice, = [row for row in rows.values() if row["kind"] == "task_assigned"]
    require(notice["module"] == "planning" and notice["actionUrl"] == "/plan?task=" + key
            and notice["body"] == TASK and notice["readAt"] is None and notice["title"] in ("Ai primit un task", ASSIGNED),
            "M056 — proiecția atribuirii nu indică sarcina privată.")

    def unchanged():
        require(checked(owner) == original and notices.inbox(partner, base).get(notice["id"]) == notice,
                "M056 — sarcina sau notificarea necitită a fost modificată.")

    return path, unchanged


def exercise(owner, owner_id, partner, user, initial):
    c.step("M056 · conferință privată cu un coorganizator sintetic")
    with ExitStack() as cleanup:
        membership = messages = None

        def invite(base):
            nonlocal membership, messages
            directory = qa.api._request(owner, base + "/members")
            root, = directory["members"]
            account = qa.api._request(partner, "/me")["user"]
            require(not directory["invitations"] and root["userId"] == owner_id != user
                    and root["role"] == "couple_owner" and root["status"] == "active"
                    and account["id"] == user and root["email"] != local.EMAIL == account["email"],
                    "M056 — conturile nu aparțin probei.")
            cleanup.callback(lambda: fixture.cleanup_failed_invite(
                owner, partner, base, root, local.EMAIL, user, membership))
            membership, messages = team.invite(owner, partner, user, base, initial)
            return partner

        base, rights = w.prepare(owner, draft_author=invite)
        require({"team.update_role", "team.remove", "task.write", "task.delete", READ} <= rights,
                "M056 — drepturi insuficiente pentru pregătire și curățare.")

        def effective():
            directory = qa.api._request(owner, base + "/members")
            member, = [r for r in directory["members"] if r["id"] == membership]
            grants = fixture.grants(partner, base, membership)
            require(len(directory["members"]) == 2 and not directory["invitations"]
                    and member["userId"] == user and member["email"] == local.EMAIL
                    and member["role"] == team.ROLE and member["status"] == "active"
                    and set(member["capabilities"]) == grants and "workspace.read" in grants,
                    "M056 — apartenență sau drepturi diferite în conferință.")
            return member["version"], grants

        version, before = effective()
        require(READ in before, "M056 — coorganizatorul nu poate citi sarcina inițială.")
        path, unchanged = seed(owner, partner, base, membership, cleanup)
        c.sign_in(expected="Evenimentele mele")
        w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
        c.click(c.TITLE)
        w.home()
        notices.open_inbox()
        activity = rotation.activity()
        with _relay(c, qa) as listener:
            try:
                c.step("M056 · citirea autorizată a sarcinii private din notificare")
                tap_assignment()
                qa.actions.exchange(listener, "GET", path[1:], 200)
                nodes = w.wait_page(ASSIGNED, TASK, "Deschide", "Marchează ca citită")
                require(c.visible_control(nodes, "Deschide") is not None, "M056 — deschidere indisponibilă.")
                qa.actions.quiet(listener)
                c.note("authorized", taskStatus=200, privateTitle=True, canOpen=True)
                c.back()
                for route in ("/notifications/unread-count", "/notifications"):
                    qa.actions.exchange(listener, "GET", base[1:] + route, 200)
                hidden(w.wait_page("Notificări", c.TITLE, ASSIGNED))
                unchanged()
                qa.actions.quiet(listener)

                c.step("M056 · retragerea citirii sarcinii cu lista încă deschisă")
                require(effective() == (version, before), "M056 — drepturile s-au schimbat înaintea probei.")
                changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                                          csrf=qa.workspace.csrf(owner), body={"version": version,
                                          "capabilityOverrides": [{"capability": READ, "effect": "deny"}]})
                expected = version + 1, before - {READ}
                require(changed["id"] == membership and changed["userId"] == user
                        and (changed["version"], set(changed["capabilities"])) == expected
                        and effective() == expected, "M056 — alte drepturi modificate.")
                with partner.open(Request(qa.api._BASE + path), timeout=12) as response:
                    problem = json.load(response)
                    require(response.status == 403 and problem.get("code") == "FORBIDDEN"
                            and "data" not in problem and TASK not in json.dumps(problem),
                            "M056 — refuzul serviciului nu protejează sarcina.")
                unchanged()
                require(rotation.activity() == activity, "M056 — ecran recreat înainte de apăsare.")
                qa.actions.quiet(listener)
                c.step("M056 · redeschiderea notificării vechi după pierderea dreptului")
                tap_assignment()
                pending(listener, activity)
                qa.actions.exchange(listener, "GET", path[1:], 403)
                denied = c.screen(team.DENIED)
                hidden(denied, ASSIGNED, "Notificări", c.TITLE)
                require(rotation.activity() == activity and {local.EMAIL, "Înapoi la evenimente",
                        "Acest cont nu are acces la sarcină."} <=
                        {n.get("text") for n in denied}, "M056 — alt cont sau altă activitate după refuz.")
                qa.actions.quiet(listener)
                c.note("denied", taskStatus=403, sameActivity=True, listUnderDialog=True,
                       privateTitle=False, canOpen=False, notificationWrites=0)

                c.click("Înapoi la evenimente")
                for route in ("workspaces", "me"):
                    qa.actions.exchange(listener, "GET", route, 200)
                hidden(w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator"), ASSIGNED)
                qa.actions.quiet(listener)
                c.click("Deconectare")
                qa.actions.exchange(listener, "GET", "auth/csrf", 200)
                qa.actions.exchange(listener, "DELETE", "auth/session", 204)
                login.welcome()
                login.qa.no_saved_session()
                qa.actions.quiet(listener)
            except (Exception, SystemExit, KeyboardInterrupt):
                login.stop_localqa()
                raise
        unchanged()
        require(effective() == expected and qa.inbox(local.EMAIL) == messages,
                "M056 — acces sau livrare neașteptată după deconectare.")
        w.assert_empty(owner, base)
        c.note("verified-before-cleanup", eventRetained=True, taskUnchanged=True, stillUnread=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2 and not SELF_ASSIGN:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(not qa.private_env() and qa.actions.rotation is rotation and fixture.HEIGHT == 1055
                and local.SERIAL == "emulator-5580" and local.PKG == "ro.sarbato.mobile.localqa",
                "M056 — profil local incorect.")
        info = local.mail("info")
        require(isinstance(info, dict) and info and not any(info.get(k) for k in
                ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled", "ForwardEnabled")),
                "M056 — livrare exclusiv în Mailpit neconfirmată.")
        fixture.exercise = exercise
        fixture.run()
        print("PASS M056 · sarcină privată protejată după refuz, eveniment păstrat.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M056", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
