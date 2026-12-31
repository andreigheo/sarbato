#!/usr/bin/env python3
"""Private day-plan checks. Pass 'shift' for the M223 schedule rehearsal."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
from urllib.request import Request
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_day", Path(__file__).with_name("android-day-flow.py"))
day = module_from_spec(spec)
spec.loader.exec_module(day)
runner, c, w, qa, require = day.runner, day.c, day.w, day.qa, day.require
OTHER_ZONE = sys.argv[2:] == ["zone"]
SHIFT = OTHER_ZONE or sys.argv[2:] == ["shift"]
HEIGHT = 1050 if SHIFT else 1055
LISTS, LIST, CHECK, DESC = "Liste de verificare", "Inchidere", "Alimentare", "PrizaScenei"
TITLES = (day.ITEM, day.OTHER, "ProbaLumini")
REST = "Include toate momentele următoare care nu au început"


def center():
    w.restore()
    day.coordination()
    w.wait_page(day.DAY, w.SESSION, "Program")


def schedule():
    w.wait_page(w.SESSION, "Ciornă", "Moment nou")


def checklist(get, route, plan):
    c.step("M102 · listă de închidere în planul privat")
    member, = get("/members")["members"]
    require(member["status"] == "active" and member["userId"] == str(runner.current_fixture[0])
            and member["name"], "Proprietar de test neașteptat.")
    endpoint = route + "/checklists"
    center()
    c.click("Verificări")
    w.wait_page(LISTS, "Nu ai încă puncte de verificat.")
    c.click("Listă nouă")
    w.wait_page("Listă nouă", "Denumire")
    c.fill("Denumire", LIST)
    c.click("Listă pentru închiderea evenimentului")
    c.click("Creează lista")
    w.wait_page(LISTS, LIST, "Nu ai încă puncte de verificat.")
    group, = get(endpoint)["items"]
    require(group["workspaceId"] == plan["workspaceId"] and group["planId"] == plan["id"]
            and group["title"] == LIST and group["type"] == "CLOSING" and group["position"] == 0
            and not group["items"], "Listă greșită.")
    c.click("Adaugă o verificare")
    w.wait_page("Verificare nouă", LIST, "Titlu")
    c.fill("Titlu", CHECK)
    c.fill("Descriere, opțional", DESC)
    c.click("Responsabil · Neatribuit")
    c.click(member["name"])
    c.click("Prioritate · Mică")
    c.click("Medie")
    c.inspect_controls(("Responsabil · " + member["name"], "Prioritate · Medie"))
    c.click("Termen, opțional")
    c.dialog_button("OK")
    c.dialog_button("OK")
    c.click("Salvează")

    def read(status):
        current, = get(endpoint)["items"]
        row, = current["items"]
        require(current["id"] == group["id"] == row["checklistId"] and row["workspaceId"] == plan["workspaceId"]
                and row["title"] == CHECK and row["description"] == DESC and row["position"] == 0
                and row["priority"] == "MEDIUM" and row["assignedMembershipId"] == member["id"]
                and row["dueAt"] and row["status"] == status, "Punct incorect sau mutat.")
        require(row["completedById"] == (str(runner.current_fixture[0]) if status == "COMPLETED" else None)
                and bool(row["completedAt"]) == (status == "COMPLETED"), "Finalizare incorectă.")
        stats = get(day.CENTER)["operations"]
        require(stats["openChecklistItems"] == int(status in ("OPEN", "IN_PROGRESS"))
                and stats["blockedChecklistItems"] == int(status == "BLOCKED"), "Contoare incorecte.")
        c.note("check", status=status, version=row["version"])
        return row

    def listed(status):
        done = int(status in ("COMPLETED", "SKIPPED"))
        w.wait_page(LISTS, LIST, CHECK, f"Încheiate sau omise · {done} din 1")
        return read(status)

    previous = listed("OPEN")
    for action, state in (("Începe", "IN_PROGRESS"), ("Blochează", "BLOCKED"), ("Deblochează", "OPEN"),
                          ("Omite", "SKIPPED"), ("Redeschide", "OPEN"), ("Finalizează", "COMPLETED")):
        c.step("Verificări · " + action)
        c.click(CHECK)
        nodes = w.wait_page(CHECK, DESC)
        c.inspect_controls((action,), nodes)
        if state in ("BLOCKED", "SKIPPED"):
            c.fill("Motiv pentru blocare sau omitere", "AccesTehnic")
            c.click(action)
            c.dialog_button("Anulează")
            require(read(previous["status"]) == previous, "Anularea a schimbat verificarea.")
        c.click(action)
        c.dialog_button("Confirmă")
        row = listed(state)
        require(row["version"] == previous["version"] + 1 and row["id"] == previous["id"]
                and row["dueAt"] == previous["dueAt"], "Versiune sau termen incorect.")
        if state in ("BLOCKED", "COMPLETED"):
            c.capture("checks-" + state.lower(), HEIGHT)
        previous = row
    center()
    c.click("Program")
    schedule()
    c.click(LISTS)
    require(listed("COMPLETED") == previous, "Finalizare pierdută după repornire.")
    c.click(CHECK)
    nodes = w.wait_page(CHECK, DESC, "Redeschide", prefix="Finalizat · ")
    require(not any(n.get("text") in ("Începe", "Finalizează", "Omite", "Blochează") for n in nodes),
            "Acțiune nepermisă după finalizare.")


def shift(get, write, route, plan, start):
    c.step("M223 · trei intervale distincte pe același plan")
    endpoint = route + "/run-of-show"
    for index, minute in enumerate((0, 15, 60)):
        def stamp(offset):
            at = start + timedelta(minutes=minute + offset)
            return at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        write(endpoint + "/items", dict(title=TITLES[index], position=index, locationName=day.PLACE,
                                        plannedStartAt=stamp(0), plannedEndAt=stamp(10),
                                        isGuestVisible=False, isCritical=False))

    def read():
        rows = get(endpoint)["items"]
        require(tuple(row["title"] for row in rows) == TITLES and all(
            row["workspaceId"] == plan["workspaceId"] and row["weddingEventId"] == plan["weddingEventId"]
            and row["planId"] == plan["id"] and row["position"] == i and row["status"] == "NOT_STARTED"
            and not row["isGuestVisible"] and not row["isCritical"] and not row["actualStartAt"]
            and not row["actualEndAt"] for i, row in enumerate(rows)), "Intervale neașteptate.")
        return rows

    def preview(index, group=False, minutes=15):
        if group:
            c.click("Decalează programul")
            choices = c.screen("Începând cu")
            target, = [n for n in choices if n.get("package") == c.local.PKG
                       and n.get("text", "").endswith(" · " + TITLES[index])]
            c.rotation.tap(target)
        else:
            c.click(TITLES[index])
            w.wait_page(TITLES[index], "Neînceput")
            c.click("Decalează orele planificate")
        nodes = w.wait_page("Decalează programul", TITLES[index], "Întârziere în minute")
        if OTHER_ZONE:
            require(any("Europe/Lisbon" in n.get("text", "") for n in nodes), "Fusul planului lipsește.")
        duration = "Întârziere în minute"
        field = c.visible_control(nodes, duration, editor=True)
        require(field is not None and field.get("text") == "15", "Decalaj implicit greșit.")
        if index == 2:
            c.inspect_controls(("Doar acest moment mai poate fi decalat.",), nodes)
            require(not any(n.get("text") == REST for n in nodes), "Selecție colectivă fără alte momente.")
        else:
            require(c.controls(REST).get("checked") == "false", "Selecție colectivă implicită.")
        if group:
            c.click(REST)
            require(c.controls(REST).get("checked") == "true", "Selecție colectivă ignorată.")
        if minutes != 15:
            before = read()
            for value in (0, 1441, minutes):
                c.rotation.tap(field)
                sleep(.25)
                c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(field.get("text"))))
                c.local.shell("input", "text", str(value))
                sleep(.25)
                if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
                    c.back()
                nodes = w.wait_page("Decalează programul", duration, "Verifică orele")
                field = c.visible_control(nodes, duration, editor=True)
                require(field is not None and field.get("text") == str(value), "Număr de minute greșit.")
                if value != minutes:
                    c.rotation.tap(c.inspect_controls(("Verifică orele",), nodes)["Verifică orele"])
                    nodes = w.wait_page("Decalează programul", duration, "Verifică orele")
                    field = c.visible_control(nodes, duration, editor=True)
                    require(field is not None and field.get("text") == str(value) and read() == before,
                            "Decalaj invalid acceptat sau date pierdute.")
                    c.note("shift-rejected", minutes=value)
        c.click("Verifică orele")
        nodes = w.wait_page("Ore propuse", "Momente decalate · 2" if group else "Doar acest moment", TITLES[index])
        if group:
            c.inspect_controls((TITLES[2], "Verifică eventualele suprapuneri. Nu se trimite un anunț."), nodes)
            require(not any(n.get("text") == TITLES[0] for n in nodes), "Primul moment a intrat în selecție.")
        elif index == 0:
            c.inspect_controls(("Posibilă suprapunere · " + TITLES[1],), nodes)
        elif index == 2:
            require(any("11:15" in n.get("text", "") and "→" in n.get("text", "")
                        and "11:40" in n.get("text", "") for n in nodes), "Orele propuse diferă.")
            c.capture("M223-custom", HEIGHT)

    def submit(confirm=True, minutes=15):
        c.click("Actualizează")
        nodes = c.screen("Decalezi programul?")
        require(any(f"Întârziere · {minutes} minute" in n.get("text", "") for n in nodes),
                "Întârzierea din confirmare diferă.")
        c.dialog_button("Confirmă" if confirm else "Anulează")

    def moved(before, index, minutes=15):
        schedule()
        after = read()
        require(after[:index] == before[:index], "S-a modificat și un moment anterior selecției.")
        for old, new in zip(before[index:], after[index:], strict=True):
            require(new["id"] == old["id"] and new["version"] == old["version"] + 1
                    and new["description"] == old["description"], "Versiune sau descriere pierdută.")
            for key in ("plannedStartAt", "plannedEndAt"):
                def instant(row):
                    return datetime.fromisoformat(row[key].replace("Z", "+00:00"))
                require(instant(new) - instant(old) == timedelta(minutes=minutes), "Interval modificat greșit.")
        c.note("shift", changed=len(after) - index, minutes=minutes)
        return after

    original = read()
    center()
    c.click("Program")
    schedule()
    preview(0)
    c.capture("M223-overlap", HEIGHT)
    submit(False)
    c.screen("Ore propuse")
    c.back()
    schedule()
    require(read() == original, "Actualizare fără confirmare.")
    c.step("M223 · conflict de versiune la ultimul moment selectat")
    preview(1, True)
    last = original[-1]
    write("/event-day/run-of-show/items/" + str(UUID(last["id"])), {"description": "ControlLocal"}, last["version"])
    edited = read()
    require(edited[:2] == original[:2] and edited[2]["version"] == last["version"] + 1
            and edited[2]["description"] == "ControlLocal", "Editarea concurentă nu a fost salvată.")
    submit()
    w.wait_page("Verifică programul", "Reîncarcă programul", prefix="Actualizări confirmate de serviciu · 0 din 2.")
    require(read() == edited, "Decalaj parțial cu versiuni neactualizate.")
    c.capture("M223-conflict", HEIGHT)
    c.click("Reîncarcă programul")
    schedule()
    c.step("M223 · decalaj colectiv apoi individual")
    preview(1, True)
    c.capture("M223", HEIGHT)
    submit()
    shifted = moved(edited, 1)
    c.step("M223 · limitele decalajului și modificarea manuală a ultimului interval")
    preview(2, minutes=25)
    submit(minutes=25)
    final = moved(shifted, 2, minutes=25)
    center()
    c.click("Program")
    schedule()
    c.click(TITLES[2])
    nodes = w.wait_page(TITLES[2], "Neînceput", "ControlLocal")
    require(any("11:40" in n.get("text", "") and "11:50" in n.get("text", "") for n in nodes)
            and read() == final, "Intervalul modificat nu persistă după repornire.")
    c.capture("M223-restored", HEIGHT)


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner, dated=True)
    grants = runner.test_plan(owner, base, "PRO")
    require({"wedding_day.read", "wedding_day.write", "wedding_day.transition", "team.read"} <= grants,
            "Drepturi insuficiente.")

    def get(path):
        return qa.api._request(owner, base + path)

    def write(path, data, version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if version is None:
            headers["Idempotency-Key"] = str(uuid4())
        else:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + base + path, method="POST" if version is None else "PATCH",
                      headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as res:
            require(res.status in (200, 201), "Pregătire API eșuată.")
            return json.load(res)["data"]

    info = get(day.CENTER)
    require(info["plan"] is None and not get(day.PLANS)["items"], "Program preexistent.")
    session, = [r for r in info["availableEvents"] if r["title"] == w.SESSION]
    workspace = get("/bootstrap")["workspace"]
    require(base == "/workspaces/" + workspace["id"], "Alt eveniment.")
    date = workspace["eventDate"][:10]
    zone = "Europe/Lisbon" if OTHER_ZONE else workspace["timezone"]
    if OTHER_ZONE:
        require(zone != workspace["timezone"], "Fusuri identice.")
        c.note("different-timezones", plan=zone, workspace=workspace["timezone"])
    plan = write(day.PLANS, dict(name=w.SESSION, weddingEventId=session["id"], timezone=zone,
                                operationalDate=date))
    route = day.PLANS + "/" + str(UUID(plan["id"]))
    require(plan["workspaceId"] == workspace["id"] and plan["weddingEventId"] == session["id"]
            and plan["status"] == "DRAFT" and not plan["checklists"] and not plan["runOfShow"], "Program incorect.")
    if SHIFT:
        shift(get, write, route, plan, datetime.fromisoformat(date + "T10:00:00").replace(tzinfo=ZoneInfo(zone)))
    else:
        checklist(get, route, plan)
    latest = get(route)
    require(latest["status"] == "DRAFT" and not latest["announcements"] and not latest["incidents"]
            and not latest["contacts"] and get(day.CENTER)["plan"]["id"] == plan["id"]
            and not latest["checklists" if SHIFT else "runOfShow"], "Program publicat sau date neprevăzute.")
    w.assert_empty(owner, base)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["shift"], ["zone"]):
        sys.exit("android-day-checks-flow.py DIR [shift|zone]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS", "decalaje, conflict și recitire" if SHIFT else "verificări, tranziții și recitire")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL coordonare", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
