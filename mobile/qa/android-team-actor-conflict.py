#!/usr/bin/env python3
"""M203 · android-team-actor-conflict.py OUTPUT · localQa 500×1057, three synthetic accounts."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import socket
import sys
from time import monotonic, sleep
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("rights", Path(__file__).with_name("android-team-rights-conflict.py"))
rights = module_from_spec(spec)
spec.loader.exec_module(rights)
fixture, m, c, qa = rights.fixture, rights.m, rights.c, rights.qa
local, login, rotation, require = fixture.local, fixture.login, fixture.rotation, fixture.require
WRITE, SAVE = rights.WRITE, rights.SAVE


def no_request(listener, wait=.6):
    # Fail closed. Do not read credentials, forward a request or invent a response.
    if select.select([listener], [], [], wait)[0]:
        c.note("unexpected-android-request", forwarded=False)
        raise rotation.Failure("M203 — cerere suplimentară blocată.")


def denied(listener, identity):
    deadline = monotonic() + 12
    while monotonic() < deadline:
        no_request(listener, .2)
        nodes = rotation.snapshot()
        labels = {n.get("text") for n in nodes}
        if "Acces restricționat" in labels:
            fixture.hidden(nodes)
            require(rotation.activity() == identity and not rotation.fields(nodes)
                    and {local.EMAIL, "Drepturile tale s-au schimbat. Modificarea nu a fost trimisă.",
                         "Redeschide evenimentul pentru a vedea drepturile actuale.", "Înapoi la evenimente",
                         "Schimbă contul"} <= labels and not {SAVE, m.ALLOW, m.KEEP, "Permisiuni"} & labels,
                    "M203 — alt cont sau editor rămas vizibil după refuz.")
            no_request(listener)
            c.note("denied", sameActivity=True, actorIdentified=True, editorHidden=True,
                   memberReadsAfterConfirm=1, csrfAfterConfirm=0, androidWrites=0)
            return
    raise rotation.Failure("M203 — refuzul nu a apărut.")


def exercise(owner, owner_id, base, actor, viewer, port):
    partner, actor_id, _ = actor
    colleague, viewer_id, _ = viewer
    route = base + "/members"
    initial = fixture.directory(owner, base, owner_id)
    root, = initial["members"]
    require(not initial["invitations"] and "team.update_role" in root["capabilities"]
            and len({owner_id, actor_id, viewer_id}) == 3, "M203 — echipă inițială neconfirmată.")
    delegated, actor_mail = fixture.invite(owner, base, actor, local.EMAIL, fixture.PARTNER)
    limited, viewer_mail = fixture.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    actor_grants = set(delegated["capabilities"])
    viewer_grants = set(limited["capabilities"])
    require({"team.read", "team.update_role", "task.read", "planning.read", WRITE} <= actor_grants
            and {"workspace.read", "task.read"} <= viewer_grants
            and not viewer_grants.intersection({WRITE, "team.update_role", "team.read"}),
            "M203 — rolurile reale nu permit această probă.")
    members = fixture.directory(owner, base, owner_id)
    actor_version = fixture.check_member(members, actor_id, local.EMAIL, fixture.PARTNER, delegated)
    viewer_version = fixture.check_member(members, viewer_id, m.COLLEAGUE, "viewer", limited)
    actor_key = str(UUID(delegated["id"]))
    expected = actor_grants - {WRITE}

    def effective(phase, revoked):
        data = fixture.directory(owner, base, owner_id)
        current_root, = [row for row in data["members"] if row["id"] == root["id"]]
        require(len(data["members"]) == 3 and not data["invitations"]
                and current_root["version"] == root["version"]
                and set(current_root["capabilities"]) == set(root["capabilities"]),
                "M203 — proprietar sau echipă modificată.")
        observed = {}
        for account, user, address, role, original, version, grants in (
                (partner, actor_id, local.EMAIL, fixture.PARTNER, actor_key,
                 actor_version + int(revoked), expected if revoked else actor_grants),
                (colleague, viewer_id, m.COLLEAGUE, "viewer", limited["id"], viewer_version, viewer_grants)):
            access = qa.api._request(account, base + "/bootstrap")
            workspace, member = access["workspace"], access["membership"]
            require(base == "/workspaces/" + workspace["id"] and workspace["status"] == "active"
                    and workspace["eventType"] == "conference" and workspace["title"] == c.TITLE
                    and member["id"] == original and set(member["capabilities"]) == grants
                    and fixture.check_member(data, user, address, role, member) == version,
                    "M203 — drepturile sau versiunea unui membru nu corespund.")
            observed[user] = member
        # Also check the exact directory the Android actor is entitled to read.
        visible = qa.api._request(partner, route)
        require(len(visible["members"]) == 3 and not visible["invitations"]
                and fixture.check_member(visible, actor_id, local.EMAIL, fixture.PARTNER, observed[actor_id])
                == actor_version + int(revoked)
                and fixture.check_member(visible, viewer_id, m.COLLEAGUE, "viewer", observed[viewer_id]) == viewer_version
                and qa.inbox(local.EMAIL) == actor_mail and qa.inbox(m.COLLEAGUE) == viewer_mail,
                "M203 — director diferit pentru coorganizator sau mesaj suplimentar.")
        c.note("effective", phase=phase, actorVersion=actor_version + int(revoked), actorTaskWrite=not revoked,
               actorUpdateRole=True, viewerVersion=viewer_version, viewerTaskWrite=False, newMail=0)

    effective("before", False)
    c.step("M203 · coorganizator activ, vizualizator fără drept de editare")
    with rotation.reverse(port):
        c.sign_in(expected="Evenimentele mele")
        rotation.tap(m.row_for(c.TITLE, "event"))
        c.screen("PLANUL TĂU")
        c.click("Mai mult")
        c.screen("Mai mult")

    # Remove the direct route BEFORE opening the team. One verified read at
    # entry proves that the protected path is in use before any permission edit.
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        try:
            sleep(7)  # Let the previous private API keep-alive expire.
            no_request(listener)
            c.click("Echipă")
            qa.actions.exchange(listener, "GET", route[1:], 200)
            c.screen("Membri")
            rotation.tap(rights.rights())
            m.checked(m.KEEP, False)
            m.group("Plan", "Doar citire")
            rotation.tap(m.checked(m.ALLOW, False))
            m.checked(m.ALLOW, True)
            m.group("Plan", "Editare", False)
            m.press(SAVE)
            rights.confirmation()
            identity = rotation.activity()
            no_request(listener)
            effective("confirmation", False)

            c.step("M203 · proprietarul retrage doar editarea sarcinilor coorganizatorului")
            # Only the owner's separate fixture session may change a membership.
            changed = qa.api._request(owner, route + "/" + actor_key, method="PATCH",
                                      csrf=qa.workspace.csrf(owner), body={"version": actor_version,
                                      "capabilityOverrides": [{"capability": WRITE, "effect": "deny"}]})
            require(changed["id"] == actor_key and changed["userId"] == actor_id
                    and changed["version"] == actor_version + 1 and set(changed["capabilities"]) == expected,
                    "M203 — retragere diferită de cea prevăzută.")
            effective("withdrawn", True)
            require(rotation.activity() == identity, "M203 — activitate recreată în timpul modificării.")
            rights.confirmation()
            no_request(listener)

            c.step("M203 · refuzul excepției fără modificarea vizualizatorului")
            c.dialog_button(SAVE)
            # exchange checks the exact verb and route before contacting the
            # private service. No Android team write can pass through this relay.
            qa.actions.exchange(listener, "GET", route[1:], 200)
            denied(listener, identity)
            effective("denied", True)
            no_request(listener)

            # restricted() clears the selected event but not the membership.
            c.click("Înapoi la evenimente")
            for path in ("workspaces", "me"):
                qa.actions.exchange(listener, "GET", path, 200)
            nodes = c.screen(c.TITLE)
            require("Evenimentele mele" in {n.get("text") for n in nodes}
                    and not any(m.COLLEAGUE in n.get("text", "") for n in nodes),
                    "M203 — eveniment pierdut sau coleg încă vizibil.")
            no_request(listener)
            c.click("Deconectare")
            qa.actions.exchange(listener, "GET", "auth/csrf", 200)
            qa.actions.exchange(listener, "DELETE", "auth/session", 204)
            login.welcome()
            login.qa.no_saved_session()
            effective("logout", True)
            no_request(listener)
            c.note("verified-before-cleanup", eventRetained=True, viewerUnchanged=True, logout=True)
        except (Exception, SystemExit, KeyboardInterrupt):
            # The common runner restores the direct route for failure logout.
            # Stop the old process while it is still isolated, before any
            # queued requests could be retried on that route.
            login.stop_localqa()
            try:
                scope = qa.api._request(partner, base + "/bootstrap")
                effective("failure", WRITE not in scope["membership"]["capabilities"])
            except (Exception, SystemExit):
                c.note("failure-readback-not-confirmed")
            raise


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        fixture.exercise = exercise
        fixture.run()
        print("PASS M203 · drept retras înainte de confirmare, vizualizator neschimbat, echipă curățată.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M203", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
