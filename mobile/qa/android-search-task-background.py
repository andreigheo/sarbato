#!/usr/bin/env python3
"""M055 → M053 · revoke task.read under a translucent localQa activity, without onStop."""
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
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_resume_inflight import _relay
from android_search_relay import search_paths

spec = spec_from_file_location("revoke", Path(__file__).with_name("android-search-task-revoke.py"))
r = module_from_spec(spec)
spec.loader.exec_module(r)
access, fixture, c, w, qa, require = r.access, r.fixture, r.c, r.w, r.qa, r.require
local, login, rotation, team = r.local, r.login, r.rotation, r.team
PAUSE = local.PKG + "/ro.sarbato.mobile.PauseTestActivity"
NOTE = "Verifică lista tehnică"
DENIED, REASON = "Acces restricționat", "Acest cont nu are acces la sarcină."
HIDDEN = (r.TASK, NOTE, "Compară ofertele", "lista tehnică", r.TERM, "NOTIȚE", "Responsabil",
          "Marchează ca finalizată", "Redeschide sarcina", "Editează", "Alte acțiuni", "Reîncarcă sarcina")


def private_task(owner, base, cleanup):
    # No assignment, delivery or contact data. The delegate initially has private read permission.
    require(not qa.api._request(owner, base + access.QUERY)["items"], "M055 — termen deja prezent.")
    headers = {"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
               "X-CSRF-Token": qa.workspace.csrf(owner)}
    data = json.dumps(dict(title=r.TASK, description=NOTE, isPrivate=True)).encode()
    request = Request(qa.api._BASE + base + "/tasks", method="POST", headers=headers, data=data)
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "M053 — date de control neconfirmate.")
        initial = json.load(response)["data"]
    route = base + "/tasks/" + str(UUID(initial["id"]))
    require(initial["title"] == r.TASK and initial["description"] == NOTE and initial["isPrivate"] is True
            and initial["assigneeMembershipId"] is None and initial["status"] == "not_started",
            "M053 — sarcină inițială incorectă.")

    def remove():
        require(qa.api._request(owner, route) == initial, "M053 — date diferite la curățare.")
        request = Request(qa.api._BASE + route, method="DELETE",
                          headers={"If-Match": str(initial["version"]), "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(request, timeout=12) as result:
            require(result.status == 200 and json.load(result)["data"]["deleted"], "M053 — curățare refuzată.")
        require(not qa.api._request(owner, base + access.QUERY)["items"], "M055 — resursă rămasă.")
        c.note("task-cleanup", deleted=True)

    cleanup.callback(remove)
    return route, initial


def entry_content(identity, paused):
    # UI Automator can see only the overlay. Inspect the *underlying* local activity's native
    # ScrollView as well. Never print or retain a hierarchy, title, note, account or identifier.
    dump = local.shell("dumpsys", "activity", login.roles.ENTRY)
    blocks = re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
    marker = b"Local Activity " + identity[1] + b" State:"
    block, = [b for b in blocks if b.startswith(login.roles.ENTRY.encode() + b" ") and marker in b]
    require(b"pid=" + identity[0] in block and b"mStopped=false" in block
            and (b"mResumed=false" if paused else b"mResumed=true") in block,
            "M053 — aceeași activitate trebuie să fie în pauză, fără oprire." if paused
            else "M053 — instanță diferită înaintea pauzei.")
    lines = block.partition(b"View Hierarchy:")[2].splitlines()
    index, = [i for i, line in enumerate(lines) if line.lstrip().startswith(b"android.widget.ScrollView{")]
    indent = len(lines[index]) - len(lines[index].lstrip())
    children = []
    for line in lines[index + 1:]:
        if not line.strip() or len(line) - len(line.lstrip()) <= indent:
            break
        children.append(line.lstrip().partition(b"{")[0])
    require(children and children[0] == b"android.widget.LinearLayout", "M053 — structură nativă neidentificată.")
    if paused:
        require(len(children) == 1, "M053 — conținut păstrat sub fereastra translucidă.")
    else:
        require(children.count(b"android.widget.TextView") >= 3 and b"android.widget.ImageButton" in children,
                "M053 — conținutul inițial nu a fost identificat.")


def pause_detail(identity):
    entry_content(identity, paused=False)
    result = local.shell("am", "start", "-W", "-n", PAUSE)
    require(b"Status: ok" in result and PAUSE.encode() in result, "M053 — lipsește fereastra localQa.")
    nodes = c.screen("Pauză de test")
    access.hidden(nodes, *HIDDEN)
    entry_content(identity, paused=True)
    c.note("paused", sameActivity=True, stopped=False, underlyingContentEmpty=True)


def resume_denied(listener, base, identity):
    entry_content(identity, paused=True)
    qa.actions.quiet(listener)
    c.back()
    # Hold each real response while checking the loading screen for old controls.
    # No task read or write is forwarded.
    for path in ("workspaces", "me", base[1:] + "/bootstrap"):
        require(select.select([listener], [], [], 12)[0], "M053 — reverificarea accesului lipsește.")
        nodes = rotation.snapshot()
        access.hidden(nodes, *HIDDEN, c.TITLE)
        require(rotation.activity() == identity and not rotation.fields(nodes)
                and any(n.get("text") == "Se încarcă evenimentele…" for n in nodes),
                "M053 — activitate schimbată sau ecranul de verificare lipsește.")
        qa.actions.exchange(listener, "GET", path, 200)
    nodes = c.screen(DENIED)
    access.hidden(nodes, *HIDDEN, c.TITLE)
    require({REASON, local.EMAIL, "Înapoi la evenimente", "Schimbă contul"} <= {n.get("text") for n in nodes}
            and not rotation.fields(nodes) and rotation.activity() == identity,
            "M053 — refuz nespecific, cont diferit sau formular rămas.")
    qa.actions.quiet(listener)
    c.note("resumed-denied", sameActivity=True, taskReads=0, writes=0, revalidationReads=3,
           titleHidden=True, notesHidden=True)


def exercise(owner, owner_id, partner, user, initial):
    c.step("M055 · conferință privată cu două conturi sintetice")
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
                    "M055 — conturi neconfirmate.")
            cleanup.callback(lambda: fixture.cleanup_failed_invite(
                owner, partner, base, root, local.EMAIL, user, membership))
            membership, messages = team.invite(owner, partner, user, base, initial)
            return partner

        base, owner_grants = w.prepare(owner, draft_author=invite)
        require({"team.update_role", "team.remove", "task.write", "task.delete", r.READ, access.SEARCH}
                <= owner_grants, "M055 — drepturile proprietarului nu permit pregătirea și curățarea.")

        def effective():
            data = qa.api._request(owner, base + "/members")
            member, = [m for m in data["members"] if m["id"] == membership]
            grants = fixture.grants(partner, base, membership)
            require(len(data["members"]) == 2 and not data["invitations"] and member["userId"] == user
                    and member["email"] == local.EMAIL and member["role"] == team.ROLE and member["status"] == "active"
                    and set(member["capabilities"]) == grants and qa.inbox(local.EMAIL) == messages,
                    "M055 — identitate, drepturi sau mesaje neașteptate.")
            return member["version"], grants

        version, grants = effective()
        require({r.READ, "task.write", "task.read_private", access.SEARCH} <= grants,
                "M053 — coorganizator fără drepturile inițiale.")
        route, original = private_task(owner, base, cleanup)
        require(qa.api._request(partner, route) == original, "M053 — detaliul privat nu este accesibil inițial.")
        result, = qa.api._request(partner, base + access.QUERY)["items"]
        require(result["type"] == "task" and result["id"] == original["id"] and result["title"] == r.TASK,
                "M055 — alt rezultat decât sarcina sintetică.")
        c.sign_in(expected="Evenimentele mele")
        w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
        c.click(c.TITLE)
        w.home()
        w.enter_more()
        c.click(r.FIELD)
        w.wait_page("Căutare", "Caută")
        c.fill(r.FIELD, r.TERM)
        with _relay(c, qa) as listener:
            try:
                c.click("Caută")
                for path in search_paths(base, r.TERM, grants):
                    qa.actions.exchange(listener, "GET", path, 200)
                rows = w.wait_page("Căutare", "SARCINI", r.TASK)
                rotation.tap(r.row(rows, r.TASK))
                for path in (base + "/bootstrap", route):
                    qa.actions.exchange(listener, "GET", path[1:], 200)
                nodes = w.wait_page("Sarcină", r.TASK, NOTE)
                require(any(n.get("content-desc") == "Editează" for n in nodes), "M053 — comandă inițială absentă.")
                qa.actions.quiet(listener)
                identity = rotation.activity()
                c.step("M053 · pauză fără oprire și retragerea exclusivă a citirii")
                pause_detail(identity)
                require(effective() == (version, grants), "M053 — apartenență schimbată înaintea probei.")
                changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                                          csrf=qa.workspace.csrf(owner), body={"version": version,
                                          "capabilityOverrides": [{"capability": r.READ, "effect": "deny"}]})
                expected = version + 1, grants - {r.READ}
                require(changed["id"] == membership and changed["userId"] == user
                        and (changed["version"], set(changed["capabilities"])) == expected
                        and effective() == expected, "M053 — alte drepturi modificate.")
                for path in (base + "/tasks", route):
                    access.forbidden(partner, path)
                require(not qa.api._request(partner, base + access.QUERY)["items"]
                        and qa.api._request(owner, route) == original, "M055 — filtrare sau sarcină incorectă.")
                c.note("service-access", listStatus=403, detailStatus=403, results=0, writeGrantRetained=True)
                c.step("M053 · revenire cu acces restricționat la sarcină")
                resume_denied(listener, base, identity)
            except (Exception, SystemExit, KeyboardInterrupt):
                login.stop_localqa()
                raise
        c.click("Înapoi la evenimente")
        access.hidden(w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator"), *HIDDEN)
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        require(effective() == expected and qa.api._request(owner, route) == original,
                "M053 — drepturi sau date modificate înaintea curățării.")
        w.assert_empty(owner, base)
        c.note("verified-before-cleanup", logout=True, taskUnchanged=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-search-task-background.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(not qa.private_env() and qa.actions.rotation is rotation and fixture.HEIGHT == 1055
                and local.SERIAL == "emulator-5580" and local.PKG == "ro.sarbato.mobile.localqa",
                "M053 — profil local incorect.")
        info = local.mail("info")
        require(isinstance(info, dict) and info and not any(info.get(k) for k in
                ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled", "ForwardEnabled")),
                "M053 — livrare exclusiv în Mailpit neconfirmată.")
        fixture.exercise = exercise
        fixture.run()
        print("PASS M053 · pauză fără oprire, acces retras, titlu și notițe ascunse la revenire.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M053", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
