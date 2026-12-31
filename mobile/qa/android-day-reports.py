#!/usr/bin/env python3
"""M108. android-day-reports.py OUTPUT [program|attendance|contacts|incidents|manifest]."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO, StringIO
from pathlib import Path
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID, uuid4
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import csv
import json
import re
import shlex
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("report_docs", Path(__file__).with_name("android-documents-flow.py"))
docs = module_from_spec(spec)
spec.loader.exec_module(docs)
runner, qa, w, c, require = docs.runner, docs.qa, docs.w, docs.c, docs.require
HEIGHT = 1055
PLAN, SESSION = "Program de test", "Intrare Forum"
TYPES = {"program": ("Program", "csv"), "attendance": ("Prezență", "xlsx"),
         "contacts": ("Contacte", "csv"), "incidents": ("Incidente", "csv"),
         "manifest": ("Listă de acces", "xlsx")}
NOTICE = {"program": "Orele planificate și efective sunt în UTC.", "attendance": "orele de intrare și ieșire în UTC",
          "contacts": "contactele interne", "incidents": "Descrierile private sunt excluse.",
          "manifest": "toți participanții activi ai evenimentului"}
MODES = sys.argv[2:] or ["program", "attendance"]
SECRET = "NotaInternaQA"
PLANS, SESSIONS = "/event-day/plans", "/check-in/sessions"


def seed(owner, base):
    def get(path):
        return qa.api._request(owner, base + path)

    def post(path, version=None, **data):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if version is None:
            headers["Idempotency-Key"] = str(uuid4())
        else:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + base + path, method="POST", headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as res:
            require(res.status in (200, 201), "Pregătire API eșuată.")
            return json.load(res)["data"]

    info = get("/event-day/command-center")
    event, = [e for e in info["availableEvents"] if e["title"] == w.SESSION]
    workspace = get("/bootstrap")["workspace"]
    require(base == "/workspaces/" + workspace["id"] and not get(PLANS)["items"] and not get(SESSIONS)["items"],
            "Date preexistente sau alt eveniment.")
    plan = post(PLANS, name=PLAN, weddingEventId=event["id"], timezone=workspace["timezone"],
                operationalDate=workspace["eventDate"][:10])
    path = PLANS + "/" + str(UUID(plan["id"]))
    expected = {}
    if "program" in MODES:
        for i, title in enumerate(('Recepție, sala "A"', "Atelier tehnic")):
            post(path + "/run-of-show/items", title=title, description=SECRET, position=i,
                 plannedStartAt=workspace["eventDate"][:10] + f"T{10+i}:00:00Z",
                 plannedEndAt=workspace["eventDate"][:10] + f"T{10+i}:30:00Z",
                 locationName="Scenă", isGuestVisible=False, isCritical=False)
        rows = get(path + "/run-of-show")["items"]
        require(len(rows) == 2 and all(r["planId"] == plan["id"] and r["description"] == SECRET for r in rows),
                "Program inițial diferit.")
        expected["program"] = [dict(title=r["title"], type=r["type"], status=r["status"], priority=r["priority"],
             planned_start_at=r["plannedStartAt"], planned_end_at=r["plannedEndAt"], actual_start_at="",
             actual_end_at="", location=r["locationName"], critical="false") for r in rows]
    if "contacts" in MODES:
        post(path + "/contacts", type="OTHER", name="Echipa Test", role="Coordonator", organizationName="Forum",
             notesPrivate=SECRET, guestVisible=False, priority="LOW")
        expected["contacts"] = [dict(name="Echipa Test", role="Coordonator", organization="Forum", phone="",
                                     email="", priority="LOW", guest_visible="false")]
    if "incidents" in MODES:
        row = post(path + "/incidents", type="TECHNICAL", title="Cablu audio", severity="LOW", descriptionPrivate=SECRET)
        expected["incidents"] = [dict(title=row["title"], type="TECHNICAL", severity="LOW", status="OPEN",
                                      started_at=row["startedAt"], acknowledged_at="", resolved_at="", assigned_membership_id="")]
    checks = [path]
    window = None
    if {"attendance", "manifest"}.intersection(MODES):
        household = post("/households", name="Grup Forum", side="COMMON", preferredLanguage="ro")
        guests = [post("/guests", householdId=household["id"], firstName=name, lastName="Test",
                       preferredLanguage="ro", side="COMMON", email=None, phone=None, isChild=False, isPlusOne=False,
                       plusOneAllowed=False, needsTransport=False, needsAccommodation=False) for name in ("Ana", "Dan")]
        now = datetime.now(timezone.utc)
        def stamp(minutes):
            return (now + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
        session = post(SESSIONS, weddingEventId=event["id"], planId=plan["id"], name=SESSION,
                       opensAt=stamp(-5), closesAt=stamp(30), allowManualLookup=True, allowOffline=False)
        source = SESSIONS + "/" + str(UUID(session["id"]))
        for transition in ("MARK_READY", "OPEN"):
            session = post(source + "/transitions", session["version"], transition=transition)
        arrival = post(source + "/check-ins", commandId=str(uuid4()), guestIds=[guests[0]["id"]],
                       override=True, overrideReason=SECRET)
        result, = arrival["results"]
        require(result["guestId"] == guests[0]["id"] and result["outcome"] == "ACCEPTED"
                and result["status"] == "CHECKED_IN" and arrival["attendance"]["checkedInGuests"] == 1,
                "Sosire manuală neconfirmată.")
        window = (now - timedelta(seconds=5), datetime.now(timezone.utc) + timedelta(seconds=5))
        closed = post(source + "/transitions", get(source)["version"], transition="CLOSE")
        require(closed["status"] == "CLOSED", "Sesiunea de test nu s-a închis.")
        checks += [source, source + "/attendance"]
        expected["attendance"] = [dict(guest="Ana Test", status="CHECKED_IN", source="MANUAL",
                                       checked_in_at=None, checked_out_at="", station_id="")]
        expected["manifest"] = [dict(guest=name + " Test", household="Grup Forum", rsvp="NO_RESPONSE",
                check_in_status=status, child="false") for name, status in (("Ana", "CHECKED_IN"), ("Dan", "NOT_CHECKED_IN"))]
    initial = {key: get(key) for key in checks}
    require(initial[path]["status"] == "DRAFT" and not initial[path]["announcements"], "Program activat.")
    return expected, window, initial


def uri_for(name):
    require(re.fullmatch(r"QA[0-9a-f]{16}\.(csv|xlsx)", name), "Nume de export nepermis.")
    query = ["content", "query", "--uri", docs.DOWNLOADS, "--projection", "_id",
             "--where", "_display_name='" + name + "'"]
    data = c.local.shell(shlex.join(query)).strip()
    if data == b"No result found.":
        return None
    row = re.fullmatch(rb"Row: 0 _id=(\d+)", data)
    require(row is not None, "Fișier neidentificat unic.")
    return docs.DOWNLOADS + "/" + row[1].decode("ascii")


def destination(label, ext, name):
    opened = selected = edited = False
    deadline = monotonic() + 35
    while monotonic() < deadline:
        nodes = docs.picker()
        if not opened:
            drawer = next((n for n in nodes if n.get("class") == "android.widget.ImageButton"
                           and n.get("bounds", "").startswith("[0,")), None)
            if drawer is not None:
                c.rotation.tap(drawer)
                opened = True
        elif not selected:
            folder = next((n for n in nodes if n.get("text") in {"Downloads", "Descărcări"}
                           and n.get("resource-id") == "android:id/title"), None)
            if folder is not None:
                c.rotation.tap(folder)
                selected = True
        else:
            fields = [n for n in nodes if n.get("class") == "android.widget.EditText"]
            original = "Sarbato - " + label
            if len(fields) == 1 and not edited and fields[0].get("text") in (original, original + "." + ext):
                c.rotation.tap(fields[0])
                c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(fields[0].get("text"))))
                c.local.shell("input", "text", name)
                if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
                    c.back()
                edited = True
            elif edited and len(fields) == 1 and fields[0].get("text") == name:
                buttons = [n for n in nodes if n.get("class") == "android.widget.Button"
                           and n.get("text", "").casefold() in {"save", "salvează"}]
                if len(buttons) == 1:
                    require(uri_for(name) is None, "Nume deja utilizat.")
                    return buttons[0]
        sleep(.4)
    raise c.rotation.Failure("Selectorul nu a confirmat un fișier nou în Descărcări.")


def download(label, ext):
    name = "QA" + uuid4().hex[:16] + "." + ext
    require(uri_for(name) is None, "Destinație existentă.")
    c.click("Descarcă " + ext.upper())
    uri = None
    try:
        # Never approve an overwrite prompt, never capture DocumentsUI.
        button = destination(label, ext, name)
        previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT})
        try:
            c.rotation.tap(button)
            deadline = monotonic() + 12
            while uri is None and monotonic() < deadline:
                sleep(.3)
                uri = uri_for(name)
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
        require(uri, "Fișierul nu apare în MediaStore.")
        w.wait_page("Descărcare", "Fișierul a fost salvat.")
        require(uri_for(name) == uri, "Destinația s-a schimbat.")
        return docs.read_uri(uri)
    except Exception:
        for _ in range(4):
            if not docs.picker():
                break
            c.back()
            sleep(.4)
        raise
    finally:
        if uri:
            require(uri_for(name) == uri, "Nu se poate confirma identitatea fișierului.")
            c.local.shell("content", "delete", "--uri", uri)
            require(uri_for(name) is None, "Fișier de test rămas pe dispozitiv.")
            c.note("removed", format=ext)


def xlsx(data):
    # The worker emits one ExcelJS worksheet with shared strings and plain scalar cells.
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with ZipFile(BytesIO(data)) as book:
        require(sum(entry.file_size for entry in book.infolist()) < 2_000_000 and book.testzip() is None,
                "Arhivă Office nevalidă.")
        def xml(path):
            return ET.fromstring(book.read("xl/" + path + ".xml"))
        sheet, = xml("workbook").find(ns + "sheets")
        require(sheet.get("name") == "Sarbato", "Foaie de calcul neașteptată.")
        strings = ["".join(node.itertext()) for node in xml("sharedStrings")]
        require(not any(SECRET in value for value in strings), "Notă privată în registru.")
        rows = []
        for row in xml("worksheets/sheet1").find(ns + "sheetData"):
            values = []
            for cell in row:
                require(cell.find(ns + "f") is None and cell.get("r") == chr(65 + len(values)) + row.get("r"),
                        "Formulă sau coloană neașteptată.")
                value = cell.findtext(ns + "v", "")
                if cell.get("t") == "s":
                    value = strings[int(value)]
                elif cell.get("t") == "b":
                    value = {"0": "false", "1": "true"}[value]
                values.append(value)
            rows.append(values)
        return rows


def inspect(data, kind, expected, window):
    ext = TYPES[kind][1]
    require(0 < len(data) < 200_000, "Dimensiune de raport neașteptată.")
    rows = xlsx(data) if ext == "xlsx" else list(csv.reader(StringIO(data.decode("utf-8-sig")), strict=True))
    require(rows[0] == list(expected[0]) and len(rows) == len(expected) + 1, "Antet sau număr de rânduri diferit.")
    for values, target in zip(rows[1:], expected, strict=True):
        row = dict(zip(rows[0], values, strict=True))
        if kind == "attendance":
            at = datetime.fromisoformat(row["checked_in_at"].replace("Z", "+00:00"))
            require(window[0] <= at <= window[1], "Ora sosirii nu corespunde.")
            row["checked_in_at"] = None
        require(row == target, "Rând diferit față de datele private din API.")
    c.note("report", kind=kind, format=ext, rows=len(expected), sha256=sha256(data).hexdigest())


def enter():
    w.restore()
    from android_conference_closing import open_row
    w.enter_more(c.TITLE, "După eveniment")
    c.click("După eveniment")
    open_row(c, w.wait_page("După eveniment", c.TITLE), "Arhivă")
    w.wait_page("Arhivă", c.TITLE)
    c.click("Exportă programul și rapoartele")
    return w.wait_page("Rapoarte", "Format · Excel", PLAN)


def ready(kind, count):
    label, ext = TYPES[kind]
    source = SESSION if kind in ("attendance", "manifest") else PLAN
    deadline = monotonic() + 95
    while monotonic() < deadline:
        nodes = c.rotation.snapshot()
        text = {n.get("text", "") for n in nodes}
        if "Descarcă " + ext.upper() in text:
            require({"Export", source, f"Rânduri · {count}"} <= text
                    and any(t.startswith(label + " · " + ext.upper() + " · ") for t in text)
                    and any(t.startswith("Disponibil până la ") for t in text), "Raport final diferit.")
            return
        require(not any(t.startswith(("Fișierul a expirat", "Generarea nu s-a încheiat", "Am înțeles",
                                     "Nu am putut verifica fișierul.", "Rânduri · 0", "Raportul nu mai este disponibil"))
                        for t in text), "Fișier indisponibil.")
        sleep(.7)
    raise c.rotation.Failure("Raportul nu s-a finalizat.")


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner, dated=True)
    grants = runner.test_plan(owner, base, "PRO")
    required = {"wedding_day.read", "wedding_day.write"}
    if "contacts" in MODES:
        required.add("wedding_day.manage_contacts")
    if "incidents" in MODES:
        required.update(("incident.read", "incident.write"))
    if {"attendance", "manifest"}.intersection(MODES):
        required.update(("check_in.read", "check_in.manage_sessions", "check_in.write", "guest.write"))
    require(required <= grants, "Drepturi insuficiente.")
    w.assert_empty(owner, base)
    expected, window, initial = seed(owner, base)
    for kind in MODES:
        label, ext = TYPES[kind]
        last = f"Ultimul raport · {label} · {ext.upper()}"
        source = SESSION if kind in ("attendance", "manifest") else PLAN
        c.step("M108 · " + label + " · anulare și generare " + ext.upper())
        nodes = enter()
        if ext == "csv":
            c.rotation.tap(c.inspect_controls(("Format · Excel",), nodes)["Format · Excel"])
            c.click("CSV")
            nodes = c.screen("Format · CSV", "Button")
        c.rotation.tap(c.inspect_controls((source, label), nodes)[label])
        nodes = c.screen("Generezi raportul?")
        prompt, = [n.get("text", "") for n in nodes if n.get("text", "").startswith(source)]
        require(f"{label} · {ext.upper()}" in prompt.splitlines() and NOTICE[kind] in prompt
                and "Salvează fișierul într-un loc sigur." in prompt, "Confirmare incompletă.")
        c.dialog_button("Anulează")
        nodes = c.rotation.snapshot()
        require(not any(n.get("text") == last for n in nodes), "Raport creat la anulare.")
        c.rotation.tap(c.inspect_controls((label,), nodes)[label])
        c.dialog_button("Generează")
        ready(kind, len(expected[kind]))
        c.capture("M108-" + kind, HEIGHT)
        c.step("M108 · ultimul raport după repornire și descărcare privată")
        nodes = enter()
        c.rotation.tap(c.inspect_controls((last,), nodes)[last])
        ready(kind, len(expected[kind]))
        inspect(download(label, ext), kind, expected[kind], window)
    require(all(qa.api._request(owner, base + path) == original for path, original in initial.items()),
            "Exportul a schimbat programul sau prezența.")
    w.assert_empty(owner, base)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] and (len(sys.argv) != 3 or sys.argv[2] not in TYPES):
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M108 · rapoarte private, redeschidere, conținut și curățare", MODES)
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL rapoarte", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
