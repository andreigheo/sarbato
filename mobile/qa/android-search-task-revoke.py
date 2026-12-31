#!/usr/bin/env python3
"""M055 · android-search-task-revoke.py OUTPUT · localQa 500×1055, în prim-plan."""
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from android_search_relay import search_paths
from android_resume_inflight import _relay

spec = spec_from_file_location("access", Path(__file__).with_name("android-search-access.py"))
access = module_from_spec(spec)
spec.loader.exec_module(access)
fixture, c, w, qa, require = access.fixture, access.c, access.w, access.qa, access.require
local, login, rotation, team = access.local, access.login, access.rotation, access.team
enabled = access.load("android-search-multi").enabled
TASK, GUEST, FIELD, TERM = access.TASK, access.GUEST, access.FIELD, access.TERM
READ = "task.read"


def row(nodes, title):
    item, = [n for n in nodes if n.get("clickable") == "true"
             and any(child.get("text") == title for child in n.iter("node"))]
    return enabled(item)


def safe(nodes):
    access.hidden(nodes, "Compară ofertele", "Verifică lista tehnică", "SARCINI", "Sarcină", "De făcut",
                  "Marchează ca finalizată", "Responsabil", "NOTIȚE", "Reîncearcă căutarea", "@", "://", "token=")


def exercise(owner, owner_id, partner, user, initial):
    c.step("M055 · conferință privată, sarcină și participant pentru același termen")
    with ExitStack() as cleanup:
        membership = messages = None

        def invite(base):
            nonlocal membership, messages
            data = qa.api._request(owner, base + "/members")
            root, = data["members"]
            account = qa.api._request(partner, "/me")["user"]
            require(not data["invitations"] and root["userId"] == owner_id != user
                    and root["role"] == "couple_owner" and root["status"] == "active"
                    and account["id"] == user and root["email"] != local.EMAIL == account["email"],
                    "M055 — conturile nu aparțin probei.")
            cleanup.callback(lambda: fixture.cleanup_failed_invite(
                owner, partner, base, root, local.EMAIL, user, membership))
            membership, messages = team.invite(owner, partner, user, base, initial)
            return partner

        base, owner_grants = w.prepare(owner, draft_author=invite)
        require({"team.update_role", "team.remove", "task.write", "task.delete", "guest.write",
                 "guest.archive", READ, access.SEARCH, access.GUEST_READ} <= owner_grants,
                "M055 — drepturile proprietarului nu permit pregătirea și curățarea.")

        def effective():
            data = qa.api._request(owner, base + "/members")
            current, = [r for r in data["members"] if r["id"] == membership]
            grants = fixture.grants(partner, base, membership)
            require(len(data["members"]) == 2 and not data["invitations"]
                    and current["userId"] == user and current["email"] == local.EMAIL
                    and current["role"] == team.ROLE and current["status"] == "active"
                    and set(current["capabilities"]) == grants and qa.inbox(local.EMAIL) == messages,
                    "M055 — apartenență, drepturi sau mesaje neașteptate.")
            return current["version"], grants

        version, initial_grants = effective()
        require({READ, access.SEARCH, access.GUEST_READ} <= initial_grants, "M055 — drepturi inițiale lipsă.")
        task, guest, group = access.seed(owner, base, cleanup)
        resources = ("/tasks/" + task, "/guests/" + guest, "/households/" + group)
        original = [qa.api._request(owner, base + path) for path in resources]
        require(original[0]["title"] == TASK and original[1]["householdId"] == group
                and not original[1]["communication"], "M055 — alte date inițiale.")

        def matches(account, task_visible):
            items = qa.api._request(account, base + access.QUERY)["items"]
            expected = {("guest", guest, GUEST)}
            if task_visible:
                expected.add(("task", task, TASK))
            require(len(items) == len(expected) and {(i["type"], i["id"], i["title"]) for i in items} == expected,
                    "M055 — rezultate diferite de drepturile efective.")

        matches(owner, True)
        matches(partner, True)
        c.sign_in(expected="Evenimentele mele")
        w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
        c.click(c.TITLE)
        w.home()
        w.enter_more()
        c.click(FIELD)
        w.wait_page("Căutare", "Caută")
        c.fill(FIELD, TERM)
        route = base[1:]
        with _relay(c, qa) as listener:
            try:
                c.click("Caută")
                for path in search_paths(base, TERM, initial_grants):
                    qa.actions.exchange(listener, "GET", path, 200)
                access.results(True)
                identity = rotation.activity()
                qa.actions.quiet(listener)
                c.step("M055 · retragerea citirii sarcinilor cu lista încă deschisă")
                require(effective() == (version, initial_grants), "M055 — apartenență modificată înainte de probă.")
                changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                                          csrf=qa.workspace.csrf(owner), body={"version": version,
                                          "capabilityOverrides": [{"capability": READ, "effect": "deny"}]})
                expected = version + 1, initial_grants - {READ}
                require(changed["id"] == membership and changed["userId"] == user
                        and (changed["version"], set(changed["capabilities"])) == expected
                        and effective() == expected, "M055 — alte drepturi modificate.")
                # Only this independent fixture session probes the service denials.
                for path in ("/tasks", resources[0]):
                    access.forbidden(partner, base + path)
                matches(partner, False)
                matches(owner, True)
                c.note("service-access", listStatus=403, detailStatus=403, planning=True, guest=True)

                c.step("M055 · apăsarea rezultatului vechi fără încărcarea sarcinii")
                nodes = rotation.snapshot()
                require(rotation.activity() == identity and [f.get("text") for f in rotation.fields(nodes)] == [TERM],
                        "M055 — nu mai este aceeași căutare în prim-plan.")
                qa.actions.quiet(listener)
                rotation.tap(row(nodes, TASK))
                # Only the bootstrap and a new filtered search are allowed. The
                # relay rejects any task read or write before sending it upstream.
                for path in (route + "/bootstrap", *search_paths(base, TERM, expected[1])):
                    require(select.select([listener], [], [], 12)[0], "M055 — revalidare incompletă.")
                    loading = rotation.snapshot()
                    safe(loading)
                    access.hidden(loading, GUEST, "PARTICIPANȚI", access.GROUP)
                    require(rotation.activity() == identity and any(n.get("text") == "Se verifică…" for n in loading),
                            "M055 — ecran de verificare absent.")
                    qa.actions.exchange(listener, "GET", path, 200)
                nodes = w.wait_page("Căutare", "PARTICIPANȚI", GUEST)
                safe(nodes)
                field, = rotation.fields(nodes)
                clear, = [n for n in nodes if n.get("content-desc") == access.CLEAR]
                require(field.get("text") == TERM and field.get("enabled") == "true"
                        and rotation.activity() == identity, "M055 — termen pierdut ori activitate schimbată.")
                enabled(clear)
                row(nodes, GUEST)
                qa.actions.quiet(listener)
                c.capture("M055-task-denied", fixture.HEIGHT)
                c.note("android-denied", sameActivity=True, retainedTerm=True, guestVisible=True,
                       staleTitle=False, bootstrap=1, refreshedSearch=1, taskReads=0, writes=0)
                rotation.tap(clear)
                fresh = w.wait_page("Căutare", "Caută")
                safe(fresh)
                access.hidden(fresh, TERM, access.CLEAR, "PARTICIPANȚI", "Daria")
                require([f.get("text", "") for f in rotation.fields(fresh)] == [""],
                        "M055 — termen rămas după golire.")
                c.back()
                w.more()
                qa.actions.quiet(listener)
            except (Exception, SystemExit, KeyboardInterrupt):
                login.stop_localqa()
                raise
        c.click("Schimbă evenimentul")
        w.wait_page("Evenimentele mele", c.TITLE)
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        require(effective() == expected and [qa.api._request(owner, base + path) for path in resources] == original,
                "M055 — resurse ori acces modificate înainte de curățare.")
        matches(partner, False)
        w.assert_empty(owner, base)
        c.note("verified-before-cleanup", logout=True, resourcesUnchanged=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(not qa.private_env() and qa.actions.rotation is rotation and fixture.HEIGHT == 1055
                and local.SERIAL == "emulator-5580" and local.PKG == "ro.sarbato.mobile.localqa",
                "M055 — profil local incorect.")
        info = local.mail("info")
        require(isinstance(info, dict) and info and not any(info.get(k) for k in
                ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled", "ForwardEnabled")),
                "M055 — livrare exclusiv în Mailpit neconfirmată.")
        fixture.exercise = exercise
        fixture.run()
        print("PASS M055 · titlu retras, termen păstrat, nicio citire a detaliului pe Android.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
