#!/usr/bin/env python3
"""M056, M096, M055 · android-document-notice-access.py OUTPUT · localQa 500×1055."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import select
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request
from uuid import UUID
from xml.etree import ElementTree

sys.dont_write_bytecode = True
from android_resume_inflight import _relay

# The export fixture already creates a fresh event and two local accounts,
# uploads a private PDF as the partner, verifies its digest and owns cleanup.
spec = spec_from_file_location("search", Path(__file__).with_name("android-search-document-access.py"))
search = module_from_spec(spec)
spec.loader.exec_module(search)
fixture, c, w, qa, require = search.fixture, search.c, search.w, search.qa, search.require
local, login, rotation = search.local, search.login, search.rotation
TITLE = "Document verificat"
ALLOWED = "Fișierul a trecut verificarea de securitate."
DENIED = "Documentul nu mai este disponibil."
MARK = "Marchează ca citită"
SAME = "Vezi aceeași categorie"
ALL = "/activity?limit=50"
DOCUMENTS = ALL + "&category=documents"
INBOX = "/notifications"


def projection(partner, base, member, stored, name, *, initial):
    """Distinguish the scan of the StoredObject from the VaultDocument event."""
    def rows(route):
        page = qa.api._request(partner, base + route)
        require(not page.get("nextCursor"), "Altă pagină de rezultate neașteptată.")
        return page["items"]

    deadline = monotonic() + 40
    while True:
        notices = [r for r in rows(INBOX) if r["kind"] == "document_verified"]
        events = [r for r in rows(ALL) if r["action"] == "document_verified"]
        if notices and events:
            break
        if not initial or monotonic() >= deadline:
            c.note("projection-missing", initial=initial, notices=len(notices), events=len(events))
            raise rotation.Failure("Lipsește notificarea sau activitatea scanării.")
        sleep(.8)
    notice, = notices
    event, = events
    require(notice["workspaceId"] == base.split("/")[-1] and notice["module"] == "documents"
            and notice["title"] == TITLE and notice["actionUrl"] == "/documents" and notice["readAt"] is None
            and event["category"] == "documents" and event["entityType"] == "StoredObject"
            and event["entityId"] == stored and event["metadata"]["status"] == "AVAILABLE"
            and event["actorMembershipId"] == member and event["actorName"] and "@" not in event["actorName"]
            and rows(DOCUMENTS) == [event], "Scanarea nu corespunde singurului PDF al coorganizatorului.")
    body, summary = name in notice["body"], name in event["summary"]
    c.note("service-projection", initial=initial, nameInNotification=body, nameInHistory=summary,
           libraryLink=True, sameStoredObject=True, unread=True)
    if initial:
        require(body and summary, "Serviciul nu a produs datele necesare verificării mascării în Android.")
    return notice, event


def target(nodes):
    row, = [n for n in nodes if n.get("clickable") == "true"
            and any(child.get("text") == TITLE for child in n.iter("node"))]
    x, y, right, bottom = map(int, re.findall(r"-?\d+", row.get("bounds", "")))
    require(row.get("enabled") == "true" and min(right-x, bottom-y) >= 60
            and 0 <= x < right <= 500 and 0 <= y < bottom <= fixture.HEIGHT - 30,
            "Rândul scanării este inaccesibil sau decupat.")
    return row


def check(owner, partner, user, base, membership, messages, name, unchanged, key, late):
    require(not late and str(UUID(key)) == key and re.fullmatch(r"QA[0-9a-f]{16}\.pdf", name),
            "Document de probă nerecunoscut.")
    workspace = str(UUID(base.split("/")[-1]))
    scope = "?workspaceId=" + workspace
    detail = "/documents/" + key + scope
    bootstrap = base + "/bootstrap"
    term = name[:12]
    query = base + "/search?q=" + term

    def effective():
        data = qa.api._request(partner, bootstrap)
        actor = data["membership"]
        directory = qa.api._request(owner, base + "/members")
        member, = [row for row in directory["members"] if row["id"] == membership]
        grants = set(actor["capabilities"])
        require(data["workspace"]["id"] == workspace and data["workspace"]["status"] == "active"
                and len(directory["members"]) == 2 and not directory["invitations"]
                and actor["id"] == membership and member["userId"] == user and member["email"] == local.EMAIL
                and member["role"] == actor["roleTemplate"] == fixture.team.ROLE and member["status"] == "active"
                and set(member["capabilities"]) == grants and {"workspace.read", "planning.read"} <= grants
                and qa.inbox(local.EMAIL) == messages, "Altă apartenență sau alte drepturi în eveniment.")
        return member["version"], grants

    c.step("M056 și M096 · verificarea rezultatului scanării în ambele liste")
    unchanged()
    original = qa.api._request(owner, detail)
    version, grants = effective()
    file_version, = original["versions"]
    stored = str(UUID(file_version["storedObjectId"]))
    require(stored != key and search.READ in grants and original == qa.api._request(partner, detail)
            and not qa.api._request(partner, query)["items"], "Fișier sau termen inițial neizolat.")
    notice, event = projection(partner, base, membership, stored, name, initial=True)
    expected = version + 1, grants - {search.READ}

    def withdraw():
        unchanged()
        require(effective() == (version, grants), "Accesul s-a schimbat înaintea retragerii.")
        changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                                  csrf=qa.workspace.csrf(owner), body={"version": version,
                                  "capabilityOverrides": [{"capability": search.READ, "effect": "deny"}]})
        require(changed["id"] == membership and changed["userId"] == user
                and (changed["version"], set(changed["capabilities"])) == expected and effective() == expected,
                "Nu a fost retras exclusiv dreptul de citire a documentelor.")
        # Direct reads by the isolated partner session, never by Android.
        for path in ("/documents" + scope, detail):
            with partner.open(Request(qa.api._BASE + path), timeout=12) as response:
                problem = json.load(response)
                require(response.status == 403 and problem.get("code") == "FORBIDDEN"
                        and "data" not in problem and name not in json.dumps(problem),
                        "Serviciul nu a refuzat citirea documentului.")
        current = projection(partner, base, membership, stored, name, initial=False)
        fresh, history = current
        require(fresh["id"] == notice["id"] and fresh["version"] == notice["version"]
                and history["id"] == event["id"] and not qa.api._request(partner, query)["items"],
                "Alte date după retragerea accesului.")
        c.note("service-denied", listStatus=403, detailStatus=403, workspace=True, planning=True)
        return current

    def protected(nodes, *extra):
        search.hidden(nodes, name[:-4], ".pdf", key, stored, "/documents", "https://", "http://",
                      "X-Amz-", fixture.PRIVATE, *search.BLOCKED, *extra)

    w.restore()
    w.enter_more()
    identity = rotation.activity()
    with _relay(c, qa) as listener:
        def read(route):
            qa.actions.exchange(listener, "GET", route[1:], 200)

        def history(authorized):
            def listing(route):
                read(base + route)
                markers = ("Documente", "Toate categoriile") if route == DOCUMENTS else ()
                nodes = w.wait_page("Activitate", c.TITLE, TITLE, *markers)
                protected(nodes, "Deschide")
                row = target(nodes)
                require(rotation.activity() == identity and any(re.fullmatch(
                    re.escape(event["actorName"]) + r" · \d\d:\d\d", child.get("text", ""))
                    for child in row.iter("node")), "M096 — autor, oră sau activitate incorectă.")
                qa.actions.quiet(listener)
                return row

            c.click("Activitate")
            rotation.tap(listing(ALL))
            nodes = w.wait_page("Detalii activitate", TITLE, SAME)
            protected(nodes, "Deschide")
            qa.actions.quiet(listener)
            c.click(SAME)
            listing(DOCUMENTS)
            c.back()
            listing(ALL)
            c.back()
            w.more()
            qa.actions.quiet(listener)
            c.note("history", authorized=authorized, genericList=True, genericDetail=True,
                   genericCategory=True, individualLink=False, documentReads=0)

        def inbox():
            read(base + INBOX + "/unread-count")
            read(base + INBOX)
            nodes = w.wait_page("Notificări", c.TITLE, "Toate", "Necitite", TITLE)
            protected(nodes, "Deschide", ALLOWED, DENIED, MARK)
            target(nodes)
            qa.actions.quiet(listener)

        def open_notice(authorized):
            # Re-read the same visible row without reloading the stale inbox.
            nodes = rotation.snapshot()
            protected(nodes, "Deschide", ALLOWED, DENIED, MARK)
            require(rotation.activity() == identity and {"Notificări", c.TITLE, "Toate", "Necitite"}
                    <= {n.get("text") for n in nodes}, "M056 — lista nu mai este în prim-plan.")
            rotation.tap(target(nodes))
            require(select.select([listener], [], [], 12)[0] and rotation.activity() == identity,
                    "M056 — revalidare absentă.")
            # Hold the real bootstrap while checking the dialog AND the layer
            # below it. Never write the accessibility hierarchy to disk.
            for attempt in range(2):
                if attempt:
                    sleep(.3)
                raw = local.adb("exec-out", "uiautomator dump --windows /dev/stdout | cat")
                xml = re.search(rb"<displays\b.*?</displays>", raw, re.S)
                require(xml, "M056 — ferestre inaccesibile.")
                pending = [n for n in ElementTree.fromstring(xml[0]).iter("node") if n.get("package") == local.PKG]
                protected(pending, "Deschide", ALLOWED, DENIED, MARK)
                if {"Se verifică…", "Notificări", TITLE, "Toate", "Necitite"} <= {n.get("text") for n in pending}:
                    break
            else:
                raise rotation.Failure("M056 — lista de sub dialog nu este confirmată.")
            read(bootstrap)
            nodes = w.wait_page(TITLE, ALLOWED if authorized else DENIED, MARK)
            protected(nodes, DENIED if authorized else ALLOWED)
            if authorized:
                require(c.visible_control(nodes, "Deschide") is not None, "M056 — lipsește accesul permis.")
            else:
                protected(nodes, "Deschide")
            require(rotation.activity() == identity, "M056 — activitate recreată.")
            qa.actions.quiet(listener)
            c.note("notification", authorized=authorized, canOpen=authorized, nameVisible=False,
                   listUnderDialog=True, documentReads=0, bootstrap=True, sameActivity=True)
            c.back()
            inbox()

        try:
            c.step("M096 · istoricul scanării cu acces la document")
            history(True)
            c.step("M056 · notificarea scanării cu acces la document")
            c.click("Notificări")
            inbox()
            open_notice(True)
            c.step("M056 · retragerea citirii documentelor cu lista încă deschisă")
            after = withdraw()
            qa.actions.quiet(listener)
            open_notice(False)
            # The refreshed inbox now has the reduced grant set. The same
            # notification must stay unavailable without any additional GET.
            rotation.tap(target(rotation.snapshot()))
            qa.actions.quiet(listener)
            nodes = w.wait_page(TITLE, DENIED, MARK)
            protected(nodes, "Deschide", ALLOWED)
            qa.actions.quiet(listener)
            c.note("notification", authorized=False, canOpen=False, nameVisible=False,
                   documentReads=0, bootstrap=False, refreshed=True)
            c.back()
            inbox()
            c.back()
            w.more()
            qa.actions.quiet(listener)
            c.step("M096 · istoricul scanării după retragere")
            history(False)
            c.step("M055 · căutare după revalidarea drepturilor din notificare")
            c.click(search.FIELD)
            w.wait_page("Căutare", "Caută")
            c.fill(search.FIELD, term)
            c.click("Caută")
            read(query)
            qa.actions.quiet(listener)
            nodes = w.wait_page("Căutare", search.EMPTY)
            protected(nodes, "DOCUMENTE", "Nu am putut verifica documentele", "Reîncearcă căutarea")
            search.field(nodes, term)
            require(rotation.activity() == identity, "M055 — activitate recreată.")
            c.back()
            w.more()
            qa.actions.quiet(listener)
            c.note("search", retainedTerm=True, empty=True, documentReads=0)
        except (Exception, SystemExit, KeyboardInterrupt):
            login.stop_localqa()
            raise

    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()
    require(effective() == expected and qa.api._request(owner, detail) == original
            and projection(partner, base, membership, stored, name, initial=False) == after,
            "Documentul, istoricul, notificarea sau accesul s-au modificat.")
    c.note("verified-before-cleanup", fileUnchanged=True, stillUnread=True, logout=True, downloads=0)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(local.SERIAL == "emulator-5580" and local.PKG == "ro.sarbato.mobile.localqa"
                and not qa.private_env() and qa.actions.rotation is rotation, "Profil local incorect.")
        fixture.HEIGHT = 1055
        fixture.export = check
        fixture.run()
        print("PASS M056, M096, M055 · nume ascuns și acces la document retras.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M056, M096, M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        # The shared setup may use the generated filename as a page heading.
        events = {"apk", "step", "failure", "projection-missing", "service-projection", "service-denied", "history",
                  "notification", "search", "verified-before-cleanup", "removed", "document-cleanup", "team-cleanup"}
        audit = [row for row in c.diagnostics if row["event"] in events]
        (c.target / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
