#!/usr/bin/env python3
"""M265–267. Start through android-isolated-db.sh --platform-support-readonly OUTPUT."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("services", Path(__file__).with_name("android-platform-services-flow.py"))
services = module_from_spec(spec)
spec.loader.exec_module(services)
admin = services.admin
READ = {"platform.support.read", "platform.security.read"}
AREAS = {
    "Suport": ("M265", "support-cases", "Acces local", "Document arhivat"),
    "Incidente": ("M266", "incidents", "Încărcare locală", "Transfer arhivat"),
    "Alerte": ("M267", "security-alerts", "Semnal local", "Semnal arhivat"),
}
OPEN, ALL = "Doar deschise", "Toate"
RAW = "qa@example.test 0000000000"
MASK = "•••@••• [număr ascuns]"
FORBIDDEN = {"Preia cazul", "Adaugă o notă internă", "Verifică nota", "Închide cazul",
             "Acțiune", "Motiv", "Verifică acțiunea", "Decizie", "Motivul deciziei", "Salvează", "Confirmă", "Atribuie"}
READ_ONLY = "Doar consultare. Serviciul nu oferă actualizări pentru acest tip de înregistrare."


def verify(owner, user):
    def get(route):
        return admin.qa.api._request(owner, "/platform/" + route)

    me = admin.qa.api._request(owner, "/me")
    admin.require(me["user"]["id"] == user and me["user"]["email"] == admin.local.EMAIL
                  and me["contexts"] == dict(workspaces=True, vendorOrganizations=False, platform=True)
                  and set(me["globalCapabilities"]) == READ, "Profil diferit.")
    history = get("operation-history/support")
    admin.require(history["userId"] == user and history["environment"] == "test" and history["canAudit"] is False
                  and history["permissions"] == [] and history["items"] == [], "Istoric neașteptat.")
    records = {}
    for _, route, active, closed in AREAS.values():
        first, second = get(route)["items"]
        records[route] = first, second
        support = route == "support-cases"
        label = "subject" if support else "title"
        body = "description" if support else "summary"
        admin.require(first[label] == active and second[label] == closed
                      and first["status"] == ("DETECTED" if route == "incidents" else "OPEN")
                      and second["status"] == ("CLOSED" if support else "RESOLVED")
                      and first[body] == "Exemplu local " + RAW and first["version"] == second["version"] == 1
                      and not first["resolvedAt"] and second["resolvedAt"], "Înregistrare neașteptată.")
        if support:
            for row in (first, second):
                detail = get(route + "/" + str(UUID(row["id"])))
                notes = detail.pop("notes")
                admin.require(detail == row and not detail["assignedUserId"], "Detaliu diferit de listă.")
                if row is first:
                    note, = notes
                    admin.require(note["body"] == "Mesaj local " + RAW and note["private"] is True
                                  and note["caseId"] == first["id"] and note["authorUserId"] == user,
                                  "Notă diferită.")
                    records["note"] = note
                else:
                    admin.require(notes == [] and detail["closedAt"], "Arhivă diferită.")
        elif route == "incidents":
            admin.require(not first["ownerUserId"] and first["startedAt"], "Incident neașteptat.")
        else:
            admin.require(first["occurrenceCount"] == 3 and first["firstSeenAt"] < first["lastSeenAt"],
                          "Apariții diferite.")
    return records


def safe(nodes):
    # Accessibility only, in memory. Never log text, identifiers, notes or screenshots.
    for node in nodes:
        value = node.get("text", "") + " " + node.get("content-desc", "")
        admin.require(node.get("text") not in FORBIDDEN and not any(
            s in value for s in (*RAW.split(), admin.local.EMAIL)), "Control sau date nepermise.")


def listing(title, opened=False, query=""):
    _, _, active, closed = AREAS[title]
    none = opened and query == "arhivat"
    count = 1 if opened or query else 2
    nodes = admin.page(title, OPEN, ALL, admin.SEARCH, admin.NONE if none else f"Rezultate · {count}")
    safe(nodes)
    field, = admin.rotation.fields(nodes)
    admin.require(field.get("text", "") == query, "Căutare pierdută.")
    for label, selected in ((OPEN, opened), (ALL, not opened)):
        tab, = [n for n in nodes if n.get("text") == label]
        admin.require(tab.get("selected") == str(selected).lower() and tab.get("enabled") == str(not selected).lower(), "Selecția filtrului diferă.")
    expected = () if none else (closed,) if query else (active,) if opened else (active, closed)
    admin.require(all(n.get("text") not in {active, closed}.difference(expected) for n in nodes),
                  "Rezultat diferit de filtru.")
    if expected:
        admin.c.inspect_controls(expected, nodes)


def detail(title):
    _, _, active, _ = AREAS[title]
    c = admin.c
    nodes = admin.page(title, active, "Detectat" if title == "Incidente" else "Deschis")
    safe(nodes)
    if title == "Suport":
        markers = ("Neatribuit", "Note · 1", "Mesaj local " + MASK, "Vezi istoricul")
    elif title == "Incidente":
        markers = ("Fără responsabil", "Istoric", "Raportat", READ_ONLY, admin.REFRESH)
    else:
        markers = ("Apariții · 3", "Istoric", "Prima apariție", "Ultima apariție", READ_ONLY, admin.REFRESH)
    c.inspect_controls(("Exemplu local " + MASK, *markers), nodes)
    safe(admin.rotation.snapshot())


def inspect_area(title):
    c = admin.c
    c.click(title)
    listing(title)
    if title == "Suport":
        admin.history(title, admin.HISTORY)
        listing(title)
    c.click(OPEN)
    listing(title, True)
    c.fill(admin.SEARCH, "arhivat")
    c.click("Caută")
    listing(title, True, "arhivat")
    c.click(ALL)
    listing(title, False, "arhivat")
    c.click(admin.CLEAR)
    listing(title)
    c.click(OPEN)
    listing(title, True)
    c.click(admin.REFRESH)
    listing(title, True)
    c.click(AREAS[title][2])
    detail(title)
    if title == "Suport":
        admin.history(title, "Vezi istoricul")
    else:
        c.click(admin.REFRESH)
    detail(title)
    c.back()
    listing(title, True)
    c.back()
    services.dashboard(*AREAS)


def exercise(owner, user, workspace):
    admin.stage = "fixture"
    before = verify(owner, user)
    services.enter()
    services.dashboard(*AREAS)
    for title, (frame, *_) in AREAS.items():
        admin.stage = frame
        inspect_area(title)
        admin.completed.append(frame)
    admin.stage = "readback"
    admin.require(verify(owner, user) == before, "Date modificate după consultare.")
    services.leave()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(2)
    admin.READ = READ
    admin.HEIGHT = 1056
    admin.exercise = exercise
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    target = Path(sys.argv[1])
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = dict(visual="UNVERIFIED_FLAG_SECURE", captures=0, completed=admin.completed, scope="read-only")
    try:
        admin.run()
        report.update(functional="PASS", adminActions=0)
        print("PASS M265–267 funcțional, fără capturi sau verdict vizual.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        report.update(functional="FAIL", stage=admin.stage, error=type(exc).__name__, lines=frames)
        print("FAIL administrare", admin.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (target / "audit.json").write_text(json.dumps(report, indent=2))
