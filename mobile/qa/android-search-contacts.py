#!/usr/bin/env python3
"""M055 · android-search-contacts.py OUTPUT · localQa 500×1055, no screenshots."""
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import uuid4

sys.dont_write_bytecode = True
from android_search_relay import search_paths
spec = spec_from_file_location("search_access", Path(__file__).with_name("android-search-access.py"))
search = module_from_spec(spec)
spec.loader.exec_module(search)
c, w, qa, require = search.c, search.w, search.qa, search.require
fixture, team, local, rotation = search.fixture, search.team, search.local, search.rotation
PII = "guest.read_pii"
EMAIL, PHONE = "contact" + uuid4().hex[:12] + "@qa.test", "+12025550155"


def no_contacts(values):
    for value in values:
        require("@" not in value and EMAIL.split("@")[0] not in value.casefold()
                and PHONE[-7:] not in re.sub(r"\D", "", value),
                "M055 — date de contact în răspuns sau interfață.")


def inspect(nodes):
    no_contacts(n.get(key, "") for n in nodes for key in
                ("text", "content-desc", "hint", "state-description", "error"))


def results(returned):
    nodes = w.wait_page("Căutare", "SARCINI", search.TASK, "PARTICIPANȚI", search.GUEST, "Participant")
    inspect(nodes)
    field, = rotation.fields(nodes)
    require(field.get("text") == search.TERM and sum(n.get("content-desc") == search.CLEAR for n in nodes) == 1,
            "M055 — alt termen sau câmp indisponibil.")
    row, = [n for n in nodes if n.get("clickable") == "true" and
            any(child.get("text") == search.GUEST for child in n.iter("node"))]
    x, y, end, stop = map(int, re.findall(r"-?\d+", row.get("bounds")))
    require(row.get("enabled") == "true" and 0 <= x < end <= 500 and 0 <= y < stop <= fixture.HEIGHT
            and min(end-x, stop-y) >= 60 and any(child.get("text") == "Participant" for child in row.iter("node")),
            "M055 — participant inaccesibil sau identificat incorect.")
    c.note("search-results", returned=returned, termRetained=True, participant=True, contacts=False)
    return row


def android(base, route, group, grants):
    w.restore()
    w.enter_more()
    c.click(search.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(search.FIELD, search.TERM)
    # Fetch only the permitted search sources and the selected guest, never the household.
    with search._relay(c, qa) as listener:
        def read_search():
            for path in search_paths(base, search.TERM, grants):
                qa.actions.exchange(listener, "GET", path, 200)

        c.click("Caută")
        read_search()
        row = results(False)
        qa.actions.quiet(listener)
        rotation.tap(row)
        qa.actions.exchange(listener, "GET", base[1:] + "/bootstrap", 200)
        qa.actions.exchange(listener, "GET", base[1:] + route, 200)
        nodes = w.wait_page(search.GUEST, search.GROUP, "Adult", "Istoricul comunicărilor", "Nu există comunicări.")
        inspect(nodes)
        qa.actions.quiet(listener)
        c.note("participant", correctHousehold=True, contacts=False, householdRequest=False)
        c.back()
        read_search()
        results(True)
        qa.actions.quiet(listener)
        c.step("M055 · grup prin lista de membri fără contactele individuale")
        # A summary and a permission-filtered member list suffice. Never request
        # the full household endpoint, including during navigation back to search.
        clear, = [n for n in rotation.snapshot() if n.get("content-desc") == search.CLEAR]
        rotation.tap(clear)
        w.wait_page("Căutare", "Caută")
        c.fill(search.FIELD, "Verde")
        c.click("Caută")

        def find_group():
            for path in search_paths(base, "Verde", grants):
                qa.actions.exchange(listener, "GET", path, 200)
            matches = w.wait_page("Căutare", "PARTICIPANȚI", search.GROUP)
            inspect(matches)
            item, = [n for n in matches if n.get("clickable") == "true"
                     and any(x.get("text") == search.GROUP for x in n.iter("node"))]
            qa.actions.quiet(listener)
            return item

        rotation.tap(find_group())
        qa.actions.exchange(listener, "GET", base[1:] + "/bootstrap", 200)
        for suffix in ("/households?search=Echipa%20Verde", "/guests?household=" + group + "&limit=100"):
            qa.actions.exchange(listener, "GET", base[1:] + suffix, 200)
        inspect(w.wait_page(search.GROUP, search.GUEST))
        qa.actions.quiet(listener)
        c.back()
        find_group()
        c.note("group", filteredMembers=True, householdDetailReads=0, contacts=False)
    c.back()
    w.more()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    search.login.welcome()
    search.login.qa.no_saved_session()


def exercise(owner, owner_id, partner, user, initial):
    c.step("M055 · coorganizator cu acces la participanți, fără date de contact")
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
                    "M055 — identitate sau echipă neașteptată.")
            cleanup.callback(lambda: fixture.cleanup_failed_invite(
                owner, partner, workspace, actor, local.EMAIL, user, membership))
            membership, messages = team.invite(owner, partner, user, workspace, initial)
            return partner

        base, grants = w.prepare(owner, draft_author=invite)
        require({PII, search.GUEST_READ, search.SEARCH, "guest.write", "guest.archive", "task.write",
                 "task.delete", "team.update_role", "team.remove"} <= grants, "M055 — drepturi insuficiente.")

        def effective():
            directory = qa.api._request(owner, base + "/members")
            member, = [row for row in directory["members"] if row["id"] == membership]
            scopes = fixture.grants(partner, base, membership)
            require(len(directory["members"]) == 2 and not directory["invitations"]
                    and member["userId"] == user and member["email"] == local.EMAIL and member["status"] == "active"
                    and member["role"] == team.ROLE and set(member["capabilities"]) == scopes
                    and qa.inbox(local.EMAIL) == messages, "M055 — echipă sau mesaje schimbate.")
            return member["version"], scopes

        version, before = effective()
        require({search.SEARCH, search.GUEST_READ, PII, "task.read"} <= before, "M055 — drepturi inițiale incorecte.")
        changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH", csrf=qa.workspace.csrf(owner),
                                  body=dict(version=version, capabilityOverrides=[dict(capability=PII, effect="deny")]))
        expected = version + 1, before - {PII}
        require(changed["id"] == membership and changed["userId"] == user
                and (changed["version"], set(changed["capabilities"])) == expected == effective(),
                "M055 — retragere neconfirmată sau alte drepturi schimbate.")
        c.note("grants", guestRead=True, guestReadPii=False, bootstrapConfirmed=True)

        task, guest, group = search.seed(owner, base, cleanup)
        route = "/guests/" + guest
        url = base + route
        row = qa.api._request(owner, url)
        require(row["id"] == guest and row["householdId"] == group and row["workspaceId"] == base.split("/")[-1]
                and row["email"] is None and row["phone"] is None and not row["communication"],
                "M055 — alt participant înaintea probei.")

        def contacts(version, email, phone):
            headers = {"Content-Type": "application/json", "If-Match": str(version),
                       "X-CSRF-Token": qa.workspace.csrf(owner)}
            req = Request(qa.api._BASE + url, method="PATCH", headers=headers,
                          data=json.dumps(dict(email=email, phone=phone)).encode())
            with owner.open(req, timeout=16) as response:
                require(response.status == 200 and json.load(response)["data"]["id"] == guest,
                        "M055 — modificarea contactelor sintetice a eșuat.")

        def clear_contacts():
            # The shared cleanup archives the group. Clear our two values first,
            # including if the initial PATCH succeeded but its response was lost.
            current = qa.api._request(owner, url)
            if current == row:
                return
            require(current["id"] == guest and current["workspaceId"] == row["workspaceId"]
                    and current["householdId"] == group and current["version"] == row["version"] + 1
                    and current["email"] == EMAIL and current["phone"] == PHONE,
                    "M055 — participant sau versiune diferită la curățare.")
            contacts(current["version"], None, None)
            cleared = qa.api._request(owner, url)
            require(cleared["email"] is None and cleared["phone"] is None
                    and cleared["version"] == current["version"] + 1, "M055 — contacte rămase.")
            c.note("contact-cleanup", cleared=True)

        cleanup.callback(clear_contacts)
        contacts(row["version"], EMAIL, PHONE)
        original = qa.api._request(owner, url)
        require(original["version"] == row["version"] + 1 and original["email"] == EMAIL and original["phone"] == PHONE,
                "M055 — contactele nu sunt disponibile proprietarului.")

        def verify_service():
            found = qa.api._request(partner, base + search.QUERY)
            detail = qa.api._request(partner, url)
            no_contacts([json.dumps(found), json.dumps(detail)])
            require(len(found["items"]) == 2 and {(item["type"], item["id"], item["title"]) for item in found["items"]}
                    == {("guest", guest, search.GUEST), ("task", task, search.TASK)},
                    "M055 — rezultate incomplete sau alt participant.")
            require(detail == dict(original, email=None, phone=None),
                    "M055 — contacte returnate sau alte date ale fișei schimbate.")
            c.note("service", ownerContacts=True, searchContacts=False, emailNull=True, phoneNull=True)

        verify_service()
        c.step("M055 · rezultatul, fișa persoanei și revenirea fără contacte")
        android(base, route, group, expected[1])
        verify_service()
        require(effective() == expected and qa.api._request(owner, url) == original,
                "M055 — fișă sau drepturi modificate de consultare.")
        w.assert_empty(owner, base)
    c.note("verified", logout=True, contactsUnchanged=True, cleanup=True)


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
                                                       "ForwardEnabled")), "M055 — Mailpit local neconfirmat.")
        fixture.exercise = exercise
        fixture.run()
        print("PASS M055 · participant vizibil fără contacte, fișă și revenire verificate.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
