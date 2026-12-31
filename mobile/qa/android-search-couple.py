#!/usr/bin/env python3
"""M055 → M060 · Familia Pop, două confirmări private și meniuri reale, 500×1055."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("attendance", Path(__file__).with_name("android-attendance-flow.py"))
attendance = module_from_spec(spec)
spec.loader.exec_module(attendance)
change = attendance.load("android-search-group-change")
group, multi = change.group, change.multi
c, w, qa, require = multi.c, multi.w, multi.qa, multi.require
# Use the search runner's session, port and output. Only borrow the two-person
# fixture and the guest-side RSVP request, never the check-in journey.
guest = attendance.guest
attendance.c, attendance.w = c, w
guest.c, guest.workspace, guest.qa, guest.rotation = c, w, qa, c.rotation
FAMILY, NAMES = "Familia Pop", ("Ioana Pop", "Mihai Pop")
MENUS, TERM = ("Vegetarian", "Clasic"), "Pop"
CONFIRMED, REPLIES = "✓ 2 persoane confirmate", "Vezi răspunsurile"


def fixture(owner):
    require(guest.GROUP == FAMILY and guest.NAMES == NAMES, "M060 — alte nume în datele sintetice.")
    base, household, members, recipient, version, link = guest.fixture(owner)
    membership = qa.api._request(owner, base + "/bootstrap")["membership"]
    require(membership["roleTemplate"] == "couple_owner" and {
        "guest.read", "guest.write", "guest.read_pii", "rsvp.read", "planning.read",
        "menu.read", "menu.write", "invitation.read", "transport.read", "accommodation.read", "seating.read"
    } <= set(membership["capabilities"]), "M060 — acces incomplet.")
    # TOKEN_ONLY, MANUAL, loopback only. No browser, recipient contact or campaign.
    event = attendance.confirm_guests(link, household, members)
    c.step("M060 · repartizarea meniurilor după răspunsul privat")
    for member, name in zip(members, MENUS, strict=True):
        menu = change.create(owner, base, "/menus", dict(name=name, audience="ADULT", status="ACTIVE"))
        selected = qa.api._request(owner, base + "/guest-menu-selections/" + member, method="PUT",
                                   csrf=qa.workspace.csrf(owner), body=dict(menuId=menu, selectionVersion=None))
        require(selected["guestId"] == member and selected["menuId"] == menu and selected["menuName"] == name
                and selected["source"] == "organizer", "M060 — selecție de meniu incorectă.")

    def audit():
        def items(path):
            return qa.api._request(owner, base + path)["items"]

        result, = [r for r in multi.search(owner, base, TERM) if r["type"] == "household"]
        summary, = items("/households?search=Familia%20Pop")
        people = items("/guests?household=" + household + "&limit=100")
        answer, = items("/rsvp-dashboard?limit=50&search=Familia%20Pop")
        target, = items("/invitation-recipients")
        site = qa.api._request(owner, base + "/invitation-site")
        require(result["id"] == summary["id"] == answer["householdId"] == household
                and result["title"] == summary["name"] == answer["householdName"] == FAMILY
                and result["href"] == "/guests?household=" + household
                and summary["guestsCount"] == len(answer["members"]) == 2 and summary["deletedAt"] is None
                and summary["invitationStatus"] == "RESPONDED" and answer["status"] == "confirmed"
                and answer["submission"]["source"] == "guest" and target["id"] == recipient
                and target["householdId"] == household and site["accessPolicy"] == "token_only"
                and target["invitationVersionId"] == site["published"]["id"] == version
                and not items("/campaigns"), "M060 — grup, răspuns sau distribuire neconforme.")
        require([p["id"] for p in people] == members, "M060 — componență sau ordine diferită.")
        for person, name, menu in zip(people, NAMES, MENUS, strict=True):
            reply, = [m for m in answer["members"] if m["guestId"] == person["id"]]
            require(base == "/workspaces/" + person["workspaceId"] and person["householdId"] == household
                    and person["firstName"] + " " + person["lastName"] == reply["name"] == name
                    and person["status"] == "active" and person["email"] is None and person["phone"] is None
                    and not person["needsTransport"] and not person["needsAccommodation"]
                    and person["rsvpStatus"] == reply["status"] == "confirmed"
                    and person["menuName"] == reply["menuName"] == menu
                    and reply["responses"] == [dict(eventId=event, attendance="confirmed")],
                    "M060 — persoană, răspuns, date de contact sau meniu diferit.")
        return summary, people, answer

    return audit


def result():
    nodes = w.wait_page("Căutare", "PARTICIPANȚI", FAMILY)
    field, = c.rotation.fields(nodes)
    link = group.row(nodes, FAMILY)
    require(field.get("text") == TERM and any(n.get("text") == "Grup" for n in link.iter("node")),
            "M055 — termen sau tip de rezultat diferit.")
    return link


def inspect_group():
    nodes = w.wait_page(FAMILY, CONFIRMED, *NAMES, "ORGANIZARE")
    for label in ("Înapoi", "Editează"):
        icon, = [n for n in nodes if n.get("content-desc") == label]
        multi.enabled(icon)
    rows = []
    for name, menu in zip(NAMES, MENUS, strict=True):
        row = group.row(nodes, name)
        texts = [n.get("text") for n in row.iter("node") if n.get("text")]
        require(texts == [name, menu + " · Participă"], "M060 — nume, meniu sau confirmare în alt rând.")
        rows.append(list(map(int, re.findall(r"-?\d+", row.get("bounds")))))
    require(rows[0][3] <= rows[1][1], "M060 — ordine inversă sau rânduri suprapuse.")
    group.capture(nodes, "M060")
    c.note("household", confirmed=2, assigned=2, ordered=True, rows=rows, size=[500, 1055])

    # Capture the untouched viewport above. Check lower controls even if the
    # additional organizer actions need scrolling beyond the concept's frame.
    actions = [("Invitație", "Cu răspuns"), ("Transport", "Solicitări · 0"), ("Cazare", "Solicitări · 0"),
               ("Mese", None), ("Adaugă persoană", None), (REPLIES, None)]
    for label, detail in actions:
        for _ in range(4):
            matches = [n for n in nodes if n.get("clickable") == "true"
                       and any(child.get("text") == label for child in n.iter("node"))]
            if matches:
                action, = matches
                _, top, _, bottom = map(int, re.findall(r"-?\d+", action.get("bounds")))
                if bottom - top >= 60 and bottom < multi.HEIGHT:
                    multi.enabled(action)
                    texts = [n.get("text") for n in action.iter("node") if n.get("text")]
                    require(texts == ([label, detail] if detail else [label]),
                            "M060 — etichetă de organizare diferită.")
                    c.note("action", label=label, bounds=action.get("bounds"))
                    if label == REPLIES:
                        c.rotation.tap(action)
                        return
                    break
            c.local.shell("input", "swipe", "482", "800", "482", "480", "650")
            c.sleep(.45)
            nodes = c.rotation.snapshot()
        else:
            raise c.rotation.Failure("M060 — acțiune inaccesibilă.")


def exercise(owner):
    c.step("M060 · profil de referință, grup sintetic fără contacte")
    require(multi.ui.display() == ("500x1055", "200", "1.0", "no", False), "M060 — profil diferit.")
    c.sign_in()
    audit = fixture(owner)
    before = audit()
    c.step("M055 · deschidere grup dintre rezultatele pentru numele de familie")
    w.restore()
    w.enter_more()
    c.click(multi.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(multi.FIELD, TERM)
    c.click("Caută")
    c.rotation.tap(result())
    c.step("M060 · membri, organizare și răspunsurile grupului")
    inspect_group()
    nodes = w.wait_page("Confirmări", FAMILY)
    detail = next(n.get("text") for n in group.row(nodes, FAMILY).iter("node") if " · " in n.get("text", ""))
    require(sorted(detail.splitlines()) == sorted(name + " · Participă" for name in NAMES),
            "M060 — răspunsurile afișate diferă de cele salvate.")
    c.back()
    w.wait_page(FAMILY, CONFIRMED, *NAMES)
    c.back()
    result()
    c.back()
    w.more()
    require(audit() == before, "M060 — consultarea a modificat datele.")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    multi.runner.login.welcome()
    multi.runner.login.qa.no_saved_session()
    c.note("verified", returnedToGroup=True, returnedToSearch=True, unchanged=True, campaigns=0, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-search-couple.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        multi.runner.run(exercise, multi.HEIGHT)
        print("PASS M060 · două confirmări, meniuri, etichete și reveniri.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M060", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
