#!/usr/bin/env python3
"""M055 · android-search-access.py OUTPUT · Sarbato localQa 500×1055, private API and Mailpit."""
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_search_relay import search_paths
from android_resume_inflight import _relay


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Reuse the two-account lifecycle and its ID-checked cleanup even after an
# interrupted invite. The Android session is the delegate, never the owner.
fixture = load("android-archive-access")
c, w, qa, require = fixture.c, fixture.w, fixture.qa, fixture.require
local, login, rotation, team = fixture.local, fixture.login, fixture.rotation, fixture.team
draft = load("android-calendar-draft")
draft.c, draft.runner = c, team.runner
TERM = "RitmQA"
TASK, GUEST, GROUP = "Compară ofertele " + TERM, "Daria " + TERM, "Echipa Verde"
FIELD, CLEAR = "Caută în eveniment", "Șterge căutarea"
GUEST_READ, SEARCH = "guest.read", "planning.read"
QUERY = "/search?q=" + TERM


def forbidden(partner, path):
    with partner.open(Request(qa.api._BASE + path), timeout=12) as response:
        body = json.load(response)
        require(response.status == 403 and body.get("code") == "FORBIDDEN" and "data" not in body,
                "M055 — serviciul nu a refuzat citirea sau a returnat date.")


def seed(owner, base, cleanup):
    """Only remove records returned by our own POSTs, in the same new workspace."""
    def create(route, payload):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                   "Idempotency-Key": str(uuid4())}
        request = Request(qa.api._BASE + base + route, method="POST", headers=headers,
                          data=json.dumps(payload).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "M055 — pregătire nereușită.")
            return str(UUID(json.load(response)["data"]["id"]))

    def remove(path, household=False):
        row = qa.api._request(owner, base + path)
        require(row["id"] == path.split("/")[-1] and row["version"] > 0,
                "M055 — identitate sau versiune neconfirmată la curățare.")
        if household:
            require(row["name"] == GROUP and [g["id"] for g in row["guests"]] == guest_ids,
                    "M055 — alt grup ori alt participant la curățare.")
        else:
            require(row["title"] == TASK, "M055 — altă sarcină la curățare.")
        headers = {"If-Match": str(row["version"]), "X-CSRF-Token": qa.workspace.csrf(owner)}
        with owner.open(Request(qa.api._BASE + base + path, method="DELETE", headers=headers), timeout=12) as response:
            require(response.status == 200, "M055 — curățare refuzată.")
            deleted = json.load(response)["data"]
            if household:
                require(deleted["archived"] and deleted["householdId"] == row["id"]
                        and deleted["affectedGuests"] == len(guest_ids), "M055 — grup nearhivat.")
            else:
                require(deleted["deleted"], "M055 — sarcină rămasă.")
        c.note("resource-cleanup", kind="household" if household else "task")

    def empty():
        require(not qa.api._request(owner, base + QUERY)["items"], "M055 — termen sintetic neizolat.")

    empty()
    cleanup.callback(empty)
    task = create("/tasks", dict(title=TASK, description="Verifică lista tehnică"))
    cleanup.callback(remove, "/tasks/" + task)
    guest_ids = []
    group = create("/households", dict(name=GROUP, side="COMMON", preferredLanguage="ro"))
    cleanup.callback(remove, "/households/" + group, True)
    guest = create("/guests", dict(firstName="Daria", lastName=TERM, householdId=group,
                                   email=None, phone=None, preferredLanguage="ro", side="COMMON"))
    guest_ids.append(guest)
    return task, guest, group


def hidden(nodes, *markers):
    require(nodes and not any(marker in node.get(attr, "") for node in nodes for marker in markers
                              for attr in ("text", "content-desc", "hint", "state-description")),
            "M055 — informație vizibilă după retragerea accesului.")


def results(guest):
    nodes = w.wait_page("Căutare", "SARCINI", TASK, *(("PARTICIPANȚI", GUEST) if guest else ()))
    field, = rotation.fields(nodes)
    require(field.get("text") == TERM and sum(n.get("content-desc") == CLEAR for n in nodes) == 1,
            "M055 — termen pierdut după revenire.")
    titles = [TASK, GUEST] if guest else [TASK]
    for title in titles:
        item, = [node for node in nodes if node.get("clickable") == "true"
                 and any(child.get("text") == title for child in node.iter("node"))]
        require(item.get("enabled") == "true", "M055 — rezultat inaccesibil.")
    if not guest:
        hidden(nodes, "Daria", "PARTICIPANȚI", "Participant", GROUP)
    hidden(nodes, "@", "://", "token=")
    c.capture("M055-before" if guest else "M055-guest-denied", fixture.HEIGHT)
    c.note("results", termRetained=True, task=True, guest=guest)


def resume(listener, base, identity, grants):
    allow_search = SEARCH in grants
    # Hold the real responses one at a time. Never log the hierarchy, headers
    # or bodies, including on failure. Reject any unplanned request.
    draft.resume(identity)
    markers = (TERM, "Daria", GROUP, FIELD, CLEAR, "Căutare", "Reîncearcă căutarea")
    for route in ("workspaces", "me", base[1:] + "/bootstrap"):
        require(select.select([listener], [], [], 12)[0], "M055 — verificare absentă la revenire.")
        nodes = rotation.snapshot()
        hidden(nodes, *markers, c.TITLE)
        require(not rotation.fields(nodes) and any(n.get("text") == "Se încarcă evenimentele…" for n in nodes),
                "M055 — ecran de încărcare absent.")
        qa.actions.exchange(listener, "GET", route, 200)
    c.note("revalidated", priorResultsHidden=True, sameActivity=True, planning=allow_search)
    if allow_search:
        for path in search_paths(base, TERM, grants):
            qa.actions.exchange(listener, "GET", path, 200)
        results(False)
    else:
        # SearchDraft.restore declines the draft. The delegate still owns
        # onboarding, so Home reads only that draft, never /dashboard or /search.
        qa.actions.exchange(listener, "GET", base[1:] + "/onboarding", 200)
        nodes = w.wait_page(c.TITLE, "ORGANIZARE", "Mai mult")
        hidden(nodes, *markers, "PLANUL TĂU")
        require(not rotation.fields(nodes), "M055 — câmp rămas după revenirea la Acasă.")
        menu = w.enter_more()
        hidden(menu, *markers, "@", "://", "token=")
        require(not rotation.fields(menu), "M055 — căutare disponibilă în meniu după refuz.")
        c.capture("M055-planning-denied", fixture.HEIGHT)
    qa.actions.quiet(listener)
    require(rotation.activity() == identity, "M055 — activitate schimbată la revenire.")
    c.note("android-after-resume", searches=int(allow_search), guestVisible=False, termVisible=allow_search)


def exercise(owner, owner_id, partner, user, initial):
    c.step("M055 · conferință privată cu un coorganizator sintetic")
    c.sign_in()
    with ExitStack() as cleanup:
        membership = messages = None

        def invite(workspace):
            nonlocal membership, messages
            directory = qa.api._request(owner, workspace + "/members")
            actor, = directory["members"]
            identity = qa.api._request(partner, "/me")["user"]
            require(actor["userId"] == owner_id != user and actor["role"] == "couple_owner"
                    and actor["status"] == "active" and not directory["invitations"]
                    and identity["id"] == user and identity["email"] == local.EMAIL != actor["email"],
                    "M055 — identitatea conturilor nu este confirmată.")
            cleanup.callback(lambda: fixture.cleanup_failed_invite(
                owner, partner, workspace, actor, local.EMAIL, user, membership))
            membership, messages = team.invite(owner, partner, user, workspace, initial)
            return partner

        base, grants = w.prepare(owner, draft_author=invite)
        require({"team.update_role", "team.remove", "guest.write", "guest.archive", "task.write",
                 "task.delete", SEARCH, GUEST_READ} <= grants, "M055 — drepturi de pregătire insuficiente.")

        def effective():
            directory = qa.api._request(owner, base + "/members")
            row, = [m for m in directory["members"] if m["id"] == membership]
            scopes = fixture.grants(partner, base, membership)
            require(len(directory["members"]) == 2 and not directory["invitations"]
                    and row["userId"] == user and row["email"] == local.EMAIL
                    and row["status"] == "active" and row["role"] == team.ROLE
                    and set(row["capabilities"]) == scopes and qa.inbox(local.EMAIL) == messages,
                    "M055 — apartenență, drepturi sau mesaje neașteptate.")
            return row["version"], scopes

        version, initial_grants = effective()
        require({SEARCH, GUEST_READ, "task.read", "workspace.update"} <= initial_grants,
                "M055 — coorganizator fără drepturile de pornire.")
        task, guest, group = seed(owner, base, cleanup)
        routes = ("/tasks/" + task, "/guests/" + guest, "/households/" + group)
        original = [qa.api._request(owner, base + path) for path in routes]
        require(original[1]["householdId"] == group and not original[1]["communication"],
                "M055 — participant asociat incorect.")

        def matches(account, guest_visible):
            items = qa.api._request(account, base + QUERY)["items"]
            expected = {("task", task, TASK)}
            if guest_visible:
                expected.add(("guest", guest, GUEST))
            require(len(items) == len(expected) and {(i["type"], i["id"], i["title"]) for i in items} == expected,
                    "M055 — filtrare incorectă la serviciu.")

        matches(owner, True)
        matches(partner, True)
        w.restore()
        w.enter_more()
        c.click(FIELD)
        w.wait_page("Căutare", "Caută")
        c.fill(FIELD, TERM)
        c.click("Caută")
        results(True)

        with _relay(c, qa) as listener:
            denied = []
            for right in (GUEST_READ, SEARCH):
                c.step("M055 · retragerea accesului la " + ("participanți" if not denied else "căutare"))
                identity = draft.background()
                require(effective() == (version, initial_grants - set(denied)), "M055 — membru schimbat.")
                # PATCH replaces all overrides. Keep the first denial in the second request.
                denied.append(right)
                changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                                          csrf=qa.workspace.csrf(owner), body={"version": version,
                                          "capabilityOverrides": [dict(capability=k, effect="deny") for k in denied]})
                version += 1
                expected = version, initial_grants - set(denied)
                require(changed["id"] == membership and changed["userId"] == user
                        and (changed["version"], set(changed["capabilities"])) == expected
                        and effective() == expected, "M055 — alte drepturi modificate.")
                forbidden(partner, base + "/guests/" + guest)
                if right == GUEST_READ:
                    matches(partner, False)
                else:
                    forbidden(partner, base + QUERY)
                matches(owner, True)
                c.note("service-access", guestStatus=403, searchStatus=200 if right == GUEST_READ else 403)
                resume(listener, base, identity, expected[1])

        c.click("Schimbă evenimentul")
        w.wait_page("Evenimentele mele", c.TITLE)
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        require(effective() == expected and [qa.api._request(owner, base + path) for path in routes] == original,
                "M055 — date modificate înainte de curățare.")
        w.assert_empty(owner, base)
        c.note("verified", logout=True, resourcesUnchanged=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(not qa.private_env() and qa.actions.rotation is rotation and fixture.HEIGHT == 1055,
                "M055 — profil local incorect.")
        info = local.mail("info")
        require(info and not any(info.get(k) for k in ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled",
                                                       "ForwardEnabled")), "M055 — livrare Mailpit neconfirmată.")
        fixture.exercise = exercise
        fixture.run()
        print("PASS M055 · participant ascuns, termen păstrat doar cu acces, date de probă curățate.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
