#!/usr/bin/env python3
"""M055 → M060 → participant → același grup → M055. localQa 500×1055."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("search_multi", Path(__file__).with_name("android-search-multi.py"))
multi = module_from_spec(spec)
spec.loader.exec_module(multi)
c, w, qa, require = multi.c, multi.w, multi.qa, multi.require
# Match the household only. Searching for the person's own name would allow
# the direct participant route to bypass the group under test.
TERM = "Verde"


def audit(owner, base, expected, routes):
    snapshot = multi.audit(owner, base, expected, routes)
    guest, group = snapshot[2:]
    member, = group["guests"]
    result, = multi.search(owner, base, TERM)
    require(result["type"] == "household" and result["id"] == group["id"]
            and result["title"] == multi.GROUP and result["href"] == "/guests?household=" + group["id"]
            and routes[3] == "/households/" + group["id"] and routes[2] == "/guests/" + guest["id"]
            and member["id"] == guest["id"] and member["householdId"] == group["id"]
            and member["workspaceId"] == group["workspaceId"] == guest["workspaceId"]
            and group["guestsCount"] == 1 and member["status"] == guest["status"] == "active"
            and member["firstName"] + " " + member["lastName"] == multi.GUEST
            and all(person[key] is None for person in (guest, member) for key in ("email", "phone"))
            and all(group[key] is None for key in ("address", "city", "country")),
            "M055 — grup, participant sau contacte neașteptate.")
    return snapshot


def capture(nodes, label):
    require(nodes and not any(re.search(r"@|://|token=|\+?\d[\d ().-]{6,}\d", n.get(key, ""))
                              for n in nodes for key in ("text", "content-desc", "hint", "state-description")),
            "M055 — captură oprită din cauza unor date neașteptate.")
    c.capture(label, multi.HEIGHT)


def row(nodes, title):
    control, = [n for n in nodes if n.get("clickable") == "true"
                and any(child.get("text") == title for child in n.iter("node"))]
    return multi.enabled(control)


def exercise(owner):
    c.step("M055 · conferință privată cu un grup fără date de contact")
    require(multi.ui.display() == ("500x1055", "200", "1.0", "no", False)
            and not qa.api._request(owner, "/workspaces"), "M055 — profil sau cont inițial diferit.")
    c.sign_in()
    base, expected, routes, _ = multi.fixture(owner)
    member = qa.api._request(owner, base + "/bootstrap")["membership"]
    require(member["roleTemplate"] == "couple_owner"
            and {"guest.read", "guest.read_pii", "planning.read", "rsvp.read"} <= set(member["capabilities"]),
            "M055 — proprietarul sau accesul la grup nu poate fi confirmat.")
    initial = audit(owner, base, expected, routes)
    group_id = initial[3]["id"]
    w.restore()
    w.enter_more()
    c.click(multi.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(multi.FIELD, TERM)

    # Check each actual Android request against the owner's fixture IDs.
    # Keep the identifiers, response bodies and UI hierarchy out of the audit.
    with multi._relay(c, qa) as listener:
        def read(path):
            qa.actions.exchange(listener, "GET", base[1:] + path, 200)

        def results(returned):
            read("/search?q=" + TERM)
            if "document.read" in member["capabilities"]:
                qa.actions.exchange(listener, "GET", "documents?workspaceId=" + base.split("/")[-1]
                                    + "&search=" + TERM, 200)
            nodes = w.wait_page("Căutare", "PARTICIPANȚI", multi.GROUP)
            field, = c.rotation.fields(nodes)
            texts = [n.get("text", "") for n in nodes]
            require(field.get("text") == TERM and texts.count(multi.GROUP) == 1
                    and not {multi.GUEST, multi.TASK, multi.EVENT}.intersection(texts)
                    and sum(n.get("content-desc") == multi.CLEAR for n in nodes) == 1,
                    "M055 — termen sau rezultate diferite.")
            link = row(nodes, multi.GROUP)
            qa.actions.quiet(listener)
            capture(nodes, "M055-returned" if returned else "M055")
            c.note("search", returned=returned, termRetained=True, exactHousehold=True, bounds=link.get("bounds"))
            return link

        def household(returned):
            read("/households?search=Echipa%20Verde")
            read("/guests?household=" + group_id + "&limit=100")
            nodes = w.wait_page(multi.GROUP, multi.GUEST, "Confirmări · 0 din 1")
            link = row(nodes, multi.GUEST)
            require(not c.rotation.fields(nodes) and sum(n.get("text") == multi.GUEST for n in nodes) == 1,
                    "M060 — alt membru sau alt ecran.")
            qa.actions.quiet(listener)
            capture(nodes, "M060-returned" if returned else "M060")
            c.note("household", returned=returned, exactHousehold=True, exactMember=True, bounds=link.get("bounds"))
            return link

        c.step("M055 · deschidere grup și participant")
        c.click("Caută")
        c.rotation.tap(results(False))
        read("/bootstrap")
        c.rotation.tap(household(False))
        read(routes[2])
        nodes = w.wait_page(multi.GUEST, multi.GROUP, "Adult", "Editează persoana", "Nu există comunicări.")
        qa.actions.quiet(listener)
        capture(nodes, "participant")
        c.note("participant", correctId=True, correctGroup=True, contacts=False)
        c.step("M055 · două reveniri, întâi la grup și apoi la același rezultat")
        c.back()
        household(True)
        c.back()
        results(True)

    c.back()
    w.more()
    require(audit(owner, base, expected, routes) == initial, "M055 — consultarea a modificat datele.")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    multi.runner.login.welcome()
    multi.runner.login.qa.no_saved_session()
    c.note("verified", returnedToGroup=True, returnedToSearch=True, unchanged=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-search-household.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        multi.runner.run(exercise, multi.HEIGHT)
        print("PASS M055 · grup, participant și reveniri cu termen păstrat.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
