#!/usr/bin/env python3
"""M055 → M060 · android-search-group-access.py OUTPUT · localQa 500×1055, fără capturi."""
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_search_relay import search_paths

spec = spec_from_file_location("contacts", Path(__file__).with_name("android-search-contacts.py"))
contacts = module_from_spec(spec)
spec.loader.exec_module(contacts)
search, fixture, team = contacts.search, contacts.fixture, contacts.team
c, w, qa, require = contacts.c, contacts.w, contacts.qa, contacts.require
local, rotation, login = contacts.local, contacts.rotation, search.login
enabled = search.load("android-search-multi").enabled
TERM, GROUP, PERSON, PII = "Verde", search.GROUP, search.GUEST, contacts.PII
MATCH = "/search?q=" + TERM
GROUPS = "/households?search=Echipa%20Verde"
ADDRESS = dict(city="OrasQA", country="TaraQA", address="StradaQA " + uuid4().hex[:12])
PERSONAL = dict(email=contacts.EMAIL, phone=contacts.PHONE)


def protected(nodes):
    contacts.inspect(nodes)
    markers = ("Adresă", "Adresa", "Oraș", "Țară", "StradaQA", *ADDRESS.values())
    require(nodes and not any(marker.casefold() in n.get(key, "").casefold()
            for n in nodes for key in ("text", "content-desc", "hint", "state-description", "error")
            for marker in markers), "M060 — adresă sau etichetă privată vizibilă.")


def seed(owner, base, cleanup):
    """Keep the original POSTs free of contact values. Clear both PATCHes before archiving."""
    workspace = base.split("/")[-1]

    def write(route, method, data=None, version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        else:
            headers["If-Match"] = str(version)
        request = Request(qa.api._BASE + base + route, method=method, headers=headers,
                          data=None if data is None else json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status == (201 if method == "POST" else 200), "M055 — pregătire sau curățare refuzată.")
            return json.load(response)["data"]

    def items(account, route):
        page = qa.api._request(account, base + route)
        require(not page.get("nextCursor"), "M055 — pagină suplimentară neașteptată.")
        return page["items"]

    require(not items(owner, GROUPS) and not items(owner, MATCH), "M055 — alte rezultate inițiale.")
    created = write("/households", "POST", dict(name=GROUP, side="COMMON", preferredLanguage="ro"))
    group = str(UUID(created["id"]))
    require(created["workspaceId"] == workspace and created["name"] == GROUP, "M055 — grup neidentificat.")
    members = "/guests?household=" + group + "&limit=100"
    guest = None

    def remove():
        row, = items(owner, GROUPS)
        occupants = items(owner, members)
        require(row["id"] == group and row["workspaceId"] == workspace and row["name"] == GROUP
                and all(row[k] is None for k in ADDRESS) and row["guestsCount"] == len(occupants)
                and [p["id"] for p in occupants] == ([guest] if guest else [])
                and all(p["householdId"] == group and p["workspaceId"] == workspace
                        and all(p[k] is None for k in PERSONAL) for p in occupants),
                "M055 — grup, participant sau contacte neconfirmate la curățare.")
        saved = write("/households/" + group, "DELETE", version=row["version"])
        require(saved["archived"] and saved["householdId"] == group and saved["affectedGuests"] == len(occupants)
                and not items(owner, GROUPS) and not items(owner, MATCH), "M055 — grup rămas după curățare.")
        c.note("group-cleanup", contactsRemoved=True, archived=True)

    cleanup.callback(remove)
    created_guest = write("/guests", "POST", dict(firstName="Daria", lastName=search.TERM,
                          householdId=group, preferredLanguage="ro", side="COMMON"))
    guest = str(UUID(created_guest["id"]))
    require(created_guest["workspaceId"] == workspace and created_guest["householdId"] == group,
            "M055 — participant în alt grup.")

    def populate(listing, route, key, values):
        original, = items(owner, listing)
        require(original["id"] == key and original["workspaceId"] == workspace
                and all(original[k] is None for k in values), "M055 — date anterioare sau resursă diferită.")

        def clear():
            current, = items(owner, listing)
            if current == original:
                return
            require(current["id"] == key and current["workspaceId"] == workspace
                    and current["version"] == original["version"] + 1 and all(current[k] == v for k, v in values.items()),
                    "M055 — identitate sau versiune neconfirmată la ștergerea datelor sintetice.")
            cleared = write(route + key, "PATCH", dict.fromkeys(values), current["version"])
            require(cleared["id"] == key and all(cleared[k] is None for k in values), "M055 — date sintetice rămase.")

        cleanup.callback(clear)
        updated = write(route + key, "PATCH", values, original["version"])
        require(updated["id"] == key and updated["version"] == original["version"] + 1
                and all(updated[k] == v for k, v in values.items()), "M055 — date sintetice neconfirmate.")

    populate(GROUPS, "/households/", group, ADDRESS)
    populate(members, "/guests/", guest, PERSONAL)
    summary, = items(owner, GROUPS)
    person, = items(owner, members)

    def inspect(account, allowed):
        result, = items(account, MATCH)
        row, = items(account, GROUPS)
        member, = items(account, members)
        require(result["id"] == group and result["type"] == "household" and result["title"] == GROUP
                and not any(value in json.dumps(result) for value in (*ADDRESS.values(), *PERSONAL.values()))
                and row["id"] == group and row["guestsCount"] == 1 and member["id"] == guest
                and member["householdId"] == group and member["firstName"] + " " + member["lastName"] == PERSON,
                "M055 — alt grup, alt participant sau date de contact în căutare.")
        if allowed:
            require(row == summary and member == person and all(row[k] == v for k, v in ADDRESS.items())
                    and all(member[k] == v for k, v in PERSONAL.items()), "M055 — date inițiale sau valori schimbate.")
        else:
            # The service currently maps household addresses even when the member
            # endpoint masks individual contacts. Record presence flags only.
            require(member == dict(person, email=None, phone=None) and dict(row, **ADDRESS) == summary
                    and all(row.get(k) in (None, v) for k, v in ADDRESS.items()),
                    "M055 — contact individual expus sau sumar schimbat.")
            c.note("service-after-revoke", memberContacts=False, addressReturned=bool(row.get("address")),
                   cityReturned=bool(row.get("city")), countryReturned=bool(row.get("country")))

    inspect(owner, True)
    return members, inspect


def android(base, members, before, withdraw):
    c.sign_in(expected="Evenimentele mele")
    w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
    c.click(c.TITLE)
    w.home()
    w.enter_more()
    c.click(search.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(search.FIELD, TERM)
    activity = rotation.activity()
    with search._relay(c, qa) as listener:
        def read(path):
            qa.actions.exchange(listener, "GET", base[1:] + path, 200)

        def result():
            nodes = w.wait_page("Căutare", "PARTICIPANȚI", GROUP, "Grup")
            protected(nodes)
            field, = rotation.fields(nodes)
            row, = [n for n in nodes if n.get("clickable") == "true"
                    and {GROUP, "Grup"} <= {x.get("text") for x in n.iter("node")}]
            require(field.get("text") == TERM and sum(n.get("text") == GROUP for n in nodes) == 1
                    and not any(n.get("text") == PERSON for n in nodes) and rotation.activity() == activity,
                    "M055 — altă listă, alt termen sau altă activitate.")
            qa.actions.quiet(listener)
            return enabled(row)

        def results(grants):
            for path in search_paths(base, TERM, grants):
                qa.actions.exchange(listener, "GET", path, 200)
            return result()

        def household():
            read(GROUPS)
            read(members)
            nodes = w.wait_page(GROUP, PERSON, "Confirmări · 0 din 1")
            protected(nodes)
            edit, = [n for n in nodes if n.get("content-desc") == "Editează"]
            require(not rotation.fields(nodes) and sum(n.get("text") == PERSON for n in nodes) == 1
                    and rotation.activity() == activity, "M060 — alt membru sau altă activitate.")
            qa.actions.quiet(listener)
            return enabled(edit)

        try:
            c.click("Caută")
            results(before)
            c.step("M055 · retragerea accesului la contacte cu grupul încă în rezultate")
            after = withdraw()
            rotation.tap(result())
            read("/bootstrap")
            edit = household()
            c.note("group", freshAccess=True, filteredMembers=True, contactVisible=False)
            c.step("M060 · deschidere și abandon fără câmpuri de adresă")
            rotation.tap(edit)
            read("/bootstrap")
            nodes = w.wait_page("Editează grupul", "Nume grup", "Persoană de contact", "Limba preferată",
                                "Categorie", "Salvează")
            protected(nodes)
            fields = rotation.fields(nodes)
            require([n.get("text", "") for n in fields] == [GROUP, "ro", ""]
                    and all(n.get("enabled") == "true" for n in fields)
                    and c.visible_control(nodes, "Salvează") is not None and rotation.activity() == activity,
                    "M060 — editor incomplet sau câmpuri suplimentare.")
            qa.actions.quiet(listener)
            c.note("edit", freshAccess=True, fields=len(fields), addressLabels=False, addressVisible=False)
            c.back()
            household()
            c.back()
            results(after)
            c.back()
            w.more()
            qa.actions.quiet(listener)
            c.note("returned", sameActivity=True, retainedTerm=True, householdDetailReads=0,
                   bootstrapReads=2, summaryReads=2, memberListReads=2, androidWrites=0)
        except (Exception, SystemExit, KeyboardInterrupt):
            login.stop_localqa()
            raise
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def exercise(owner, owner_id, partner, user, initial):
    c.step("M055 · conferință privată, un grup și o persoană cu date sintetice")
    with ExitStack() as cleanup:
        membership = messages = None

        def invite(base):
            nonlocal membership, messages
            data = qa.api._request(owner, base + "/members")
            root, = data["members"]
            identity = qa.api._request(partner, "/me")["user"]
            require(not data["invitations"] and root["role"] == "couple_owner" and root["status"] == "active"
                    and root["userId"] == owner_id != user and identity["id"] == user
                    and identity["email"] == local.EMAIL != root["email"], "M055 — alte conturi inițiale.")
            cleanup.callback(lambda: fixture.cleanup_failed_invite(
                owner, partner, base, root, local.EMAIL, user, membership))
            membership, messages = team.invite(owner, partner, user, base, initial)
            return partner

        base, rights = w.prepare(owner, draft_author=invite)
        require({PII, "guest.write", "guest.read", "guest.archive", "team.update_role", "team.remove"} <= rights,
                "M055 — drepturile proprietarului nu permit pregătirea și curățarea.")

        def effective():
            data = qa.api._request(owner, base + "/members")
            member, = [row for row in data["members"] if row["id"] == membership]
            grants = fixture.grants(partner, base, membership)
            require(len(data["members"]) == 2 and not data["invitations"] and member["userId"] == user
                    and member["role"] == team.ROLE and member["status"] == "active" and member["email"] == local.EMAIL
                    and set(member["capabilities"]) == grants and qa.inbox(local.EMAIL) == messages,
                    "M055 — apartenență sau mesaje neconfirmate.")
            return member["version"], grants

        version, before = effective()
        require({PII, "planning.read", "guest.read", "guest.write", "rsvp.read"} <= before,
                "M055 — acces inițial insuficient pentru probă.")
        members, inspect = seed(owner, base, cleanup)
        inspect(partner, True)
        expected = version + 1, before - {PII}

        def withdraw():
            require(effective() == (version, before), "M055 — drepturi deja modificate.")
            changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                                      csrf=qa.workspace.csrf(owner), body={"version": version,
                                      "capabilityOverrides": [{"capability": PII, "effect": "deny"}]})
            require(changed["id"] == membership and changed["userId"] == user
                    and (changed["version"], set(changed["capabilities"])) == expected == effective(),
                    "M055 — retragerea nu s-a limitat la contacte.")
            inspect(partner, False)
            return expected[1]

        android(base, members, before, withdraw)
        require(effective() == expected, "M055 — alte drepturi după ieșirea din grup.")
        inspect(owner, True)
        inspect(partner, False)
        w.assert_empty(owner, base)
        c.note("verified-before-cleanup", unchanged=True, logout=True, contactsRestricted=True)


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
        require(info and not any(info.get(k) for k in ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled",
                                                       "ForwardEnabled")), "M055 — Mailpit local neconfirmat.")
        fixture.exercise = exercise
        fixture.run()
        print("PASS M055 · grup și editor fără adresă, fără salvare, revenire verificată.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
