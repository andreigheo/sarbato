#!/usr/bin/env python3
"""M225. android-incident-detail.py OUTPUT. Private LOW incidents on a draft day plan."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("incident_day", Path(__file__).with_name("android-day-flow.py"))
day = module_from_spec(spec)
spec.loader.exec_module(day)
runner, qa, w, c, require = day.runner, day.qa, day.w, day.c, day.require
HEIGHT = 1050
TITLE = "Microfon defect"
DETAIL = "Semnal întrerupt la proba de sunet"
CONTROLS = ("Ecran", "Cablu", "Adaptor", "Conector")
FILTER = "Filtrează incidentele"
DONE = "Rezolvate sau închise"
REASON = "Motiv sau rezolvare"
STATES = {"OPEN": "Deschis", "ACKNOWLEDGED": "Preluat", "RESOLVED": "Rezolvat", "CLOSED": "Închis"}


def listing(state):
    return w.wait_page("Incidente", FILTER, TITLE, "Mică · " + STATES[state])


def filtered(nodes, previous, choice, count):
    c.rotation.tap(c.inspect_controls((previous,), nodes)[previous])
    c.click(choice)
    active = f"{choice} · {count} din 5"
    nodes = w.wait_page("Incidente", active)
    names = {node.get("text") for node in nodes} & {*CONTROLS, TITLE}
    if not count:
        require(not names, "Filtru gol cu incidente afișate.")
    elif choice == DONE:
        require(names == {TITLE}, "Alt incident în filtrul rezolvărilor.")
    elif choice == "Nerezolvate":
        require(TITLE not in names and names == set(CONTROLS), "Filtrul păstrează incidentul rezolvat.")
    else:
        require(TITLE in names, "Incident absent după resetarea filtrului.")
    c.note("filter", label=choice, count=count)
    return nodes, active


def enter(state):
    w.restore()
    day.coordination()
    w.wait_page(day.DAY, w.SESSION, "Program")
    c.click("Incidente")
    return listing(state)


def detail(nodes, state):
    c.rotation.tap(c.inspect_controls((TITLE,), nodes)[TITLE])
    nodes = w.wait_page(TITLE, DETAIL, prefix=STATES[state] + " · Mică · Tehnic · ")
    require(not any(n.get("text", "").startswith("Responsabil · ") for n in nodes), "Responsabil neașteptat.")
    return nodes


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner, dated=True)
    grants = runner.test_plan(owner, base, "PRO")
    require({"wedding_day.read", "wedding_day.write", "incident.read", "incident.read_sensitive",
             "incident.write", "incident.resolve"} <= grants, "Acces incomplet la incidente.")

    def get(path):
        return qa.api._request(owner, base + path)

    def create(path, **payload):
        req = Request(qa.api._BASE + base + path, method="POST", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                               "Idempotency-Key": str(uuid4())})
        with owner.open(req, timeout=16) as response:
            require(response.status == 201, "Crearea în plan nu a fost confirmată.")
            return json.load(response)["data"]

    c.step("M225 · plan în ciornă și cinci incidente tehnice neatribuite")
    info = get(day.CENTER)
    require(info["plan"] is None and not get(day.PLANS)["items"], "Program preexistent.")
    workspace = get("/bootstrap")["workspace"]
    session, = [e for e in info["availableEvents"] if e["title"] == w.SESSION]
    require(base == "/workspaces/" + workspace["id"], "Alt eveniment.")
    plan = create(day.PLANS, name=w.SESSION, weddingEventId=session["id"], timezone=workspace["timezone"],
                  operationalDate=workspace["eventDate"][:10])
    path = day.PLANS + "/" + str(UUID(plan["id"]))
    require(plan["workspaceId"] == workspace["id"] and plan["weddingEventId"] == session["id"]
            and plan["status"] == "DRAFT" and not plan["incidents"], "Program neașteptat.")
    endpoint = path + "/incidents"
    originals = {}
    for name in (*CONTROLS, TITLE):
        item = create(endpoint, title=name, descriptionPrivate=DETAIL if name == TITLE else "Control local",
                      severity="LOW", type="TECHNICAL")
        require(item["workspaceId"] == workspace["id"] and item["planId"] == plan["id"]
                and item["weddingEventId"] == session["id"] and item["title"] == name and item["status"] == "OPEN"
                and item["severity"] == "LOW" and item["assignedToMembershipId"] is None and not item["restricted"],
                "Incidentul nu este privat, local sau neatribuit.")
        originals[name] = item
    target = originals[TITLE]
    resource = "/event-day/incidents/" + str(UUID(target["id"]))
    history = []

    def audit(state):
        rows = get(endpoint)["items"]
        indexed = {r["title"]: r for r in rows}
        require(len(rows) == len(indexed) == 5 and all(indexed[key] == originals[key] for key in CONTROLS),
                "Alt incident a fost modificat.")
        row = get(resource)
        require(all(row[k] == v for k, v in indexed[TITLE].items()) and row["id"] == target["id"]
                and row["status"] == state and row["version"] == target["version"] + len(history)
                and row["severity"] == "LOW" and row["descriptionPrivate"] == DETAIL and not row["restricted"]
                and row["assignedToMembershipId"] is None and not row["assignments"] and not row["decisions"]
                and bool(row["acknowledgedAt"]) == (state != "OPEN")
                and bool(row["resolvedAt"]) == (state in ("RESOLVED", "CLOSED")),
                "Datele, versiunea sau starea incidentului diferă.")
        require([(v["updateType"], v["body"]) for v in row["updates"]] == history
                and all(v["workspaceId"] == workspace["id"] and v["incidentId"] == target["id"]
                        and v["authorUserId"] == str(runner.current_fixture[0]) for v in row["updates"]),
                "Istoric greșit sau duplicat.")
        ops = get(day.CENTER)["operations"]
        require(ops["openIncidents"] == (4 if state in ("RESOLVED", "CLOSED") else 5)
                and ops["criticalIncidents"] == 0, "Sumar incorect.")
        inbox = get("/notifications")
        require(not inbox["nextCursor"] and not any(v["kind"] == "critical_incident"
                or "/event-day?incident=" in (v.get("actionUrl") or "") for v in inbox["items"]),
                "Alertă de incident neașteptată.")
        c.note("incident", state=state, version=row["version"], history=len(history), alerts=0)
        return row

    state = "OPEN"
    original = audit(state)
    nodes = enter(state)
    for action, reason, next_state in (("Preia", "Verificare", "ACKNOWLEDGED"),
                                       ("Rezolvă", "MicrofonInlocuit", "RESOLVED"),
                                       ("Închide", "SunetConfirmat", "CLOSED")):
        c.step("M225 · " + action)
        detail(nodes, state)
        c.fill(REASON, reason)
        button = c.controls(action)
        if next_state == "RESOLVED":
            c.capture("M225", HEIGHT)
            c.rotation.tap(button)
            c.screen(action, "TextView")
            c.capture("M225-confirm", HEIGHT)
            c.dialog_button("Anulează")
            require(audit(state) == original, "Rezolvare la anulare.")
            require(c.controls(REASON, editor=True).get("text") == reason, "Rezolvarea s-a pierdut la anulare.")
            button = c.controls(action)
        c.rotation.tap(button)
        confirmation = c.screen(action, "TextView")
        require(any(node.get("text") == TITLE + "\n" + reason for node in confirmation),
                "Titlu sau motiv diferit la confirmare.")
        c.dialog_button("Confirmă")
        state = next_state
        nodes = listing(state)
        history.append(("RESOLUTION" if state == "RESOLVED" else "STATUS_CHANGE", reason))
        original = audit(state)
        if state == "RESOLVED":
            nodes, _ = filtered(nodes, FILTER, DONE, 1)
            c.capture("M225-resolved", HEIGHT)

    c.step("M225 · filtre și istoric după repornire")
    nodes = enter("CLOSED")
    previous = FILTER
    for label, count in (("Nerezolvate", 4), ("Critice nerezolvate", 0), ("Anulate", 0), ("Toate", 5), (DONE, 1)):
        nodes, previous = filtered(nodes, previous, label, count)
    nodes = detail(nodes, "CLOSED")
    c.inspect_controls(tuple(v for _, v in history) + ("Redeschide",), nodes)
    c.capture("M225-restored", HEIGHT)
    require(audit("CLOSED") == original, "Incident modificat la repornire.")
    final = get(path)
    require(final["status"] == "DRAFT" and not final["announcements"] and not final["contacts"]
            and len(final["incidents"]) == 5 and all(r["restricted"] and "descriptionPrivate" not in r
            for r in final["incidents"]), "Publicare, comunicare sau detalii private în sumar.")
    w.assert_empty(owner, base)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M225 · anulare, rezolvare, închidere, filtre și istoric fără alerte.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL incident", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
