#!/usr/bin/env python3
"""Private G17 rehearsal. No plan publication, critical alert, assignment or announcement."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
HEIGHT = 1050 if sys.argv[2:] == ["detail"] else 1055
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require

DAY = "Coordonarea zilei"
ITEM, OTHER, PLACE = "ProbaSunet", "ProbaVideo", "Scena"
INCIDENT, DETAILS, NOTE = "CabluAudio", "SemnalSlab", "CabluRezerva"
DECISION = dict(title="RutaAudio", decision="FolosimRezerva", reason="SemnalInstabil", impactSummary="PauzaScurta")
DECIDE = "Înregistrează o decizie"
LINK = ITEM + " · " + PLACE
CENTER, PLANS = "/event-day/command-center", "/event-day/plans"


def coordination():
    w.enter_more()
    c.click("Instrumente și coordonare")
    w.wait_page("Organizare", "Calculator")
    c.click(DAY)


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner, dated=True)
    grants = runner.test_plan(owner, base, "PRO")
    require({"wedding_day.read", "wedding_day.write", "wedding_day.transition",
             "incident.read", "incident.read_sensitive", "incident.write", "incident.resolve"} <= grants,
            "Drepturi incomplete pentru coordonare.")

    def get(path):
        return qa.api._request(owner, base + path)

    center = get(CENTER)
    require(center["plan"] is None and not get(PLANS)["items"], "Program preexistent.")
    session, = [row for row in center["availableEvents"] if row["title"] == w.SESSION]
    w.assert_empty(owner, base)
    w.restore()
    c.step("M102 · program privat pe sesiunea conferinței")
    coordination()
    w.wait_page(DAY, "Nu există un program activ pentru acest eveniment.")
    c.click("Plan nou")
    choices = c.screen("Alege momentul")
    option, = [node for node in choices if node.get("package") == c.local.PKG
               and node.get("text", "").startswith(w.SESSION + " · ")]
    c.rotation.tap(option)
    w.wait_page("Plan nou", "Nume")
    require(c.controls("Nume", editor=True).get("text") == w.SESSION, "Moment selectat greșit.")
    c.click("Creează planul")
    nodes = w.wait_page(w.SESSION, "Ciornă", "Moment nou")
    c.inspect_controls(("Liste de verificare", "Incidente"), nodes)
    c.inspect_text("Programul nu are încă momente.")
    plan, = get(PLANS)["items"]
    plan_id = str(UUID(plan["id"]))
    route = PLANS + "/" + plan_id
    workspace_id = base.rsplit("/", 1)[1]
    require(plan["workspaceId"] == workspace_id and plan["weddingEventId"] == session["id"]
            and plan["status"] == "DRAFT" and plan["name"] == w.SESSION, "Program greșit.")

    def program():
        rows = get(route + "/run-of-show")["items"]
        require(all(row["workspaceId"] == workspace_id and row["planId"] == plan_id
                    and row["weddingEventId"] == session["id"] and not row["isGuestVisible"]
                    and not row["isCritical"] for row in rows), "Moment public sau în alt program.")
        return rows

    for index, title in enumerate((ITEM, OTHER)):
        c.click("Moment nou")
        w.wait_page("Moment nou", "Titlu")
        c.fill("Titlu", title)
        c.fill("Loc, opțional", PLACE)
        c.click("Data și ora")
        c.dialog_button("OK")
        c.dialog_button("OK")
        c.click("Adaugă în program")
        w.wait_page(w.SESSION, "Ciornă", "Moment nou")
        c.controls(title)
        rows = program()
        require(len(rows) == index + 1 and rows[index]["position"] == index
                and rows[index]["title"] == title and rows[index]["status"] == "NOT_STARTED"
                and rows[index]["locationName"] == PLACE, "Moment lipsă sau duplicat.")
    first, untouched = program()
    c.capture("program", HEIGHT)

    def verify_item(before, status):
        row, other = program()
        require(row["id"] == first["id"] and row["plannedStartAt"] == first["plannedStartAt"]
                and row["status"] == status and row["version"] == before["version"] + 1
                and other == untouched, "Tranziția a modificat alt moment sau ora planificată.")
        return row

    c.step("M223 · decalajul unui singur moment")
    c.click(ITEM)
    w.wait_page(ITEM, "Neînceput")
    c.click("Pregătit")
    c.dialog_button("Aplică")
    c.inspect_controls((ITEM,), w.wait_page(w.SESSION, "Ciornă"))
    ready = verify_item(first, "READY")
    c.click(ITEM)
    w.wait_page(ITEM, "Pregătit")
    c.fill("Motiv", "VerificareAudio")
    c.fill("Decalaj în minute", "15")
    c.capture("M223", HEIGHT)
    c.click("Aplică decalajul")
    c.dialog_button("Anulează")
    require(program() == [ready, untouched], "Anularea a schimbat programul.")
    c.click("Aplică decalajul")
    c.dialog_button("Aplică")
    c.inspect_controls((ITEM,), w.wait_page(w.SESSION, "Ciornă"))
    delayed = verify_item(ready, "DELAYED")
    require(delayed["delayEstimateMinutes"] == 15 and delayed["statusReason"] == "VerificareAudio",
            "Estimarea întârzierii nu a fost păstrată.")
    c.back()
    nodes = w.wait_page(DAY, w.SESSION, "Program")
    c.inspect_controls(("În pregătire · Ciornă", OTHER, "Întârzieri"), nodes)
    c.capture("M102", HEIGHT)
    center = get(CENTER)
    affected, = center["now"]["delayedItems"]
    require(center["plan"]["id"] == plan_id and affected["id"] == first["id"]
            and not center["operations"]["openIncidents"], "Coordonarea nu reflectă programul.")

    c.step("M104 · incident necritic și neatribuit, cu anulare")
    c.click("Incidente")
    w.wait_page("Incidente", "Nu există incidente înregistrate.")
    c.click("Incident nou")
    w.wait_page("Incident nou", "Titlu")
    title = c.controls("Titlu", editor=True)
    require(title.get("text", "") in ("", "Ce s-a întâmplat?"), "Titlu preexistent.")
    c.local.type_at(*c.intents.center(title), INCIDENT)
    require(c.controls("Titlu", editor=True).get("text") == INCIDENT, "Titlul nu a fost introdus.")
    c.click("Moment și loc, opțional")
    c.click(LINK)
    c.click("Tip · Altele")
    c.click("Program")
    c.inspect_controls(("Tip · Program", "Severitate · Mică", "Mică", "Medie", "Mare", "Critică"))
    for level in ("Medie", "Mică"):
        c.click(level)
        choices = c.inspect_controls(("Severitate · " + level, "Mică", "Medie", "Mare", "Critică"))
        require([value for value in ("Mică", "Medie", "Mare", "Critică") if choices[value].get("selected") == "true"]
                == [level], "Severitatea selectată nu corespunde.")
    c.fill("Descriere privată", DETAILS)
    c.capture("M104", HEIGHT)
    c.click("Înregistrează")
    c.screen("Înregistrezi incidentul?")
    c.dialog_button("Anulează")
    require(not get(route + "/incidents")["items"], "Incident creat fără confirmare.")
    c.click("Înregistrează")
    c.dialog_button("Înregistrează")
    w.wait_page("Incidente", INCIDENT, "Mică · Deschis")
    record, = get(route + "/incidents")["items"]
    incident_id = str(UUID(record["id"]))
    resource = "/event-day/incidents/" + incident_id

    decisions = []

    def audit(status, history):
        row, = get(route + "/incidents")["items"]
        detail = get(resource)
        require(row["id"] == detail["id"] == incident_id and row["version"] == detail["version"]
                and detail["workspaceId"] == workspace_id and detail["planId"] == plan_id
                and detail["relatedRunOfShowItemId"] == first["id"] and detail["title"] == INCIDENT
                and detail["descriptionPrivate"] == DETAILS and not detail["restricted"]
                and detail["assignedToMembershipId"] is None and detail["severity"] == "LOW"
                and detail["type"] == "SCHEDULE" and row["status"] == detail["status"] == status
                and not detail["assignments"] and detail["decisions"] == decisions, "Incident diferit.")
        require([(v["updateType"], v["body"]) for v in detail["updates"]] == history,
                "Istoric lipsă sau duplicat.")
        c.note("incident", status=status, version=detail["version"], updates=len(history))
        return detail

    history = []
    opened = audit("OPEN", history)
    require(get(CENTER)["operations"]["openIncidents"] == 1, "Incident deschis nenumărat.")
    c.click(INCIDENT)
    w.wait_page(INCIDENT, LINK, DETAILS)
    c.fill("Notă privată", NOTE)
    c.click("Adaugă nota")
    w.wait_page("Incidente", INCIDENT)
    history.append(("NOTE", NOTE))
    previous = audit("OPEN", history)
    require(previous["version"] == opened["version"], "Nota a modificat versiunea incidentului.")

    c.step("M225 · decizie, anulare și recitire fără schimbarea stării")
    c.click(INCIDENT)
    nodes = w.wait_page(INCIDENT, LINK, DETAILS)
    c.read_label(NOTE)
    c.controls(DECIDE)
    c.click(DECIDE)
    nodes = w.wait_page("Decizie", INCIDENT, "Titlu")
    labels = ("Titlu", "Decizia luată", "Motiv, opțional", "Impact, opțional")
    c.inspect_text(*labels)
    for label, value in zip(labels, DECISION.values(), strict=True):
        c.fill(label, value)
    c.click("Salvează decizia")
    c.screen("Înregistrezi decizia?")
    c.dialog_button("Anulează")
    require(audit("OPEN", history) == previous, "Anularea a schimbat incidentul.")
    c.inspect_controls((*DECISION.values(), "Salvează decizia"))
    c.capture("M225-decision", HEIGHT)
    c.click("Salvează decizia")
    c.dialog_button("Confirmă")
    w.wait_page("Incidente", INCIDENT, "Mică · Deschis")
    decision, = get(resource)["decisions"]
    require(decision["workspaceId"] == workspace_id and decision["planId"] == plan_id
            and decision["incidentId"] == incident_id and decision["decidedById"] == str(runner.current_fixture[0])
            and decision["decidedAt"] and all(decision[k] == v for k, v in DECISION.items()),
            "Decizie incompletă ori legată de alt incident.")
    decisions.append(decision)
    require(audit("OPEN", history)["version"] == previous["version"], "Decizia a modificat starea incidentului.")

    c.step("M225 · preluare, rezolvare și închidere")
    for action, reason, state, label in (
            ("Preia", "Verificare", "ACKNOWLEDGED", "Preluat"),
            ("Rezolvă", "CabluSchimbat", "RESOLVED", "Rezolvat"),
            ("Închide", "SunetConfirmat", "CLOSED", "Închis")):
        c.click(INCIDENT)
        nodes = w.wait_page(INCIDENT, LINK, DETAILS)
        c.read_label(NOTE)
        c.read_label("Decizie · " + DECISION["title"])
        c.fill("Motiv sau rezolvare", reason)
        if state == "RESOLVED":
            c.controls(action)
            c.capture("M225", HEIGHT)
            c.click(action)
            c.dialog_button("Anulează")
            require(audit("ACKNOWLEDGED", history) == previous, "Rezolvare fără confirmare.")
        c.click(action)
        c.dialog_button("Confirmă")
        w.wait_page("Incidente", INCIDENT, "Mică · " + label)
        history.append(("RESOLUTION" if state == "RESOLVED" else "STATUS_CHANGE", reason))
        current = audit(state, history)
        require(current["version"] == previous["version"] + 1 and current["acknowledgedAt"]
                and bool(current["resolvedAt"]) == (state != "ACKNOWLEDGED"), "Versiune sau date de stare greșite.")
        previous = current

    c.step("recitire după repornire, fără publicare sau mesaje")
    w.restore()
    coordination()
    w.wait_page(DAY, w.SESSION, "Program")
    c.click("Incidente")
    w.wait_page("Incidente", INCIDENT, "Mică · Închis")
    c.click(INCIDENT)
    w.wait_page(INCIDENT, LINK, DETAILS)
    c.read_label("SunetConfirmat")
    c.read_label("Motiv sau rezolvare")
    c.read_label("Decizie · " + DECISION["title"])
    detail = next((node.get("text", "") for node in c.rotation.snapshot()
                   if DECISION["decision"] in node.get("text", "")), "")
    require(detail.splitlines()[-3:] == list(DECISION.values())[1:], "Conținutul deciziei lipsește la revenire.")
    c.capture("restored-incident", HEIGHT)
    require(audit("CLOSED", history) == previous and program() == [delayed, untouched],
            "Istoricul sau programul s-a schimbat după repornire.")
    final = get(route)
    redacted, = final["incidents"]
    require(final["status"] == "DRAFT" and not final["announcements"] and not final["contacts"]
            and redacted["restricted"] and "descriptionPrivate" not in redacted
            and not redacted.get("updates") and not redacted.get("decisions")
            and get(CENTER)["operations"]["openIncidents"] == 0, "Programul privat sau sumarul este incorect.")
    w.assert_empty(owner, base)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS coordonare, decalaj izolat, incident privat, rezolvare și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL coordonare", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
