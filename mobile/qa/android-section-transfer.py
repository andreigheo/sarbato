#!/usr/bin/env python3
"""M144–145. android-section-transfer.py OUTPUT [transport|accommodation]. Only private drafts."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
spec = spec_from_file_location("transfer_model", Path(__file__).with_name("android-model-flow.py"))
model = module_from_spec(spec)
spec.loader.exec_module(model)
runner, qa, w, c, require = model.runner, model.qa, model.w, model.c, model.require
SAVED, DIRTY = "Schiță salvată", "Modificări nesalvate"
ROUTE, STAY = "transport", "accommodation"
PLAN, TRIP = "Naveta Test", "Gara Test → Sala Test"
HOUSE, RENAMED, CITY = "Casa Test", "Casa Nouă", "Brașov, România"
OLD_URL = "https://vechi.example.test"
PRIVATE = ("StradaPrivata", "CodPrivat", "ContactPrivat", "SoferPrivat", "NotaPrivata", "VehiculPrivat", "NumeIntern")
CONFIRMED = "Verifică textul și apasă „Aplică modificările” pentru a-l păstra în schiță."
STALE = "Planul sau formularul s-a schimbat. Alege din nou datele de preluat."


def write(owner, base, path, values, version=None):
    headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
    if version is not None:
        headers["If-Match"] = str(version)
    else:
        headers["Idempotency-Key"] = str(uuid4())
    request = Request(qa.api._BASE + base + path, method="PATCH" if version is not None else "POST",
                      headers=headers, data=json.dumps(values).encode())
    with owner.open(request, timeout=16) as response:
        require(response.status in (200, 201), "Scrierea în plan a eșuat.")
        row = json.load(response)["data"]
        require(row["workspaceId"] == base.split("/")[-1] and str(UUID(row["id"])) == row["id"],
                "Resursă din alt eveniment.")
        return row


def seed(owner, base):
    w.assert_empty(owner, base)
    rows = [
        dict(id="hero", type="hero", visible=True, title="Copertă", content=dict(names=c.TITLE)),
        dict(id="trip", type=ROUTE, visible=True, title="Transport",
             content=dict(body="Autocar", details="Orar inițial")),
        dict(id="stay", type=STAY, visible=True, title="Cazare",
             content=dict(items=[dict(name="Loc inițial", detail="Detaliu inițial", url=OLD_URL)])),
    ]
    payload = dict(slug="qa-transfer-" + uuid4().hex, accessPolicy="TOKEN_ONLY", defaultLanguage="ro",
                   availableLanguages=["ro"], settings=dict(template="bujor"), document=dict(sections=rows))
    qa.api._request(owner, base + model.SITE + "/draft", method="PUT", body=payload, csrf=qa.workspace.csrf(owner))
    initial = model.draft(owner, base, 1)
    require(initial["draft"]["document"] == payload["document"], "Schița de pornire diferă.")
    return initial


def prepare_route(owner, base):
    event, = qa.api._request(owner, base + "/rsvp-dashboard")["events"]
    workspace = qa.api._request(owner, base + "/bootstrap")["workspace"]
    zone = ZoneInfo(workspace["timezone"])
    at = datetime.fromisoformat(workspace["eventDate"]).replace(hour=18, minute=15, tzinfo=zone)
    plan = write(owner, base, "/transport-plans", dict(name=PLAN, weddingEventId=event["id"]))
    path = "/transport-plans/" + plan["id"]
    vehicle = write(owner, base, path + "/vehicles", dict(name="VehiculPrivat", vehicleType="bus", capacity=4,
                    driverName="SoferPrivat", notesPrivate="NotaPrivata"))
    utc = at.astimezone(timezone.utc)
    route = write(owner, base, path + "/routes", dict(name="NumeIntern", vehicleId=vehicle["id"], direction="to_event",
                  originName="Gara Test", destinationName="Sala Test", departureAt=utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                  arrivalAt=(utc + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")))
    detail = qa.api._request(owner, base + path)
    require(detail["status"] == route["status"] == "draft" and detail["publishedAt"] is None
            and detail["vehicles"] == [vehicle] and vehicle["driverName"] == "SoferPrivat"
            and detail["routes"][0]["id"] == route["id"], "Planul de transport nu corespunde.")
    return path, detail, at


def prepare_place(owner, base):
    place = write(owner, base, "/accommodation-properties",
                  dict(name=HOUSE, type="house", city="Brașov", country="România", address="StradaPrivata",
                       contactName="ContactPrivat", instructions="CodPrivat"))
    require(place["status"] == "draft" and place["address"] == "StradaPrivata"
            and place["contactName"] == "ContactPrivat", "Proprietatea nu corespunde.")
    return "/accommodation-properties/" + place["id"], place


def safe(nodes):
    text = "\n".join(n.get(k, "") for n in nodes for k in ("text", "content-desc"))
    require(not any(key in text for key in PRIVATE), "Date interne în interfața invitației.")
    return text


def choose(title, first):
    nodes = c.screen(title)
    safe(nodes)
    option, = [n for n in nodes if n.get("text", "").splitlines()[:1] == [first]]
    c.rotation.tap(option)


def confirm(title, values, frame=None):
    nodes = c.screen(title)
    text = safe(nodes)
    require(all(line in text for line in (*values, "Datele din plan sunt în ciornă.",
                "Textul se copiază o singură dată.")), "Rezumat incomplet înainte de preluare.")
    if frame:
        model.capture(frame)
    return text


def fields(pairs):
    nodes = c.rotation.snapshot()
    safe(nodes)
    for label, expected in pairs:
        field = c.visible_control(nodes, label, editor=True)
        if field is None:
            field = c.controls(label, editor=True)
            nodes = []
        require(field.get("text", "") == expected, "Valoare neașteptată pentru " + label)


def accept(message=CONFIRMED):
    c.dialog_button("Preia")
    c.screen(message)
    c.dialog_button("Am înțeles")


def transfer_route(at):
    def select(frame=None):
        c.click("Preia un traseu din plan")
        choose("Alege planul de transport", PLAN)
        choose("Alege traseul", TRIP)
        text = confirm("Preiei traseul?", (TRIP, "Text și Detalii", at.tzinfo.key), frame)
        # Match the local calendar day, Romanian month, times and UTC offset independently of CLDR punctuation.
        month = ("ian", "feb", "mar", "apr", "mai", "iun", "iul", "aug", "sep", "oct", "nov", "dec")[at.month-1]
        offset = at.strftime("%z")
        day = rf"{at.day} {month}\w*\.? {at.year}"
        suffix = re.escape("UTC" + offset[:3] + ":" + offset[3:])
        match = re.search(rf"Plecare · {day} · 18:15 {suffix}\nSosire · {day} · 18:45 {suffix}\n"
                          + re.escape(at.tzinfo.key), text, re.IGNORECASE)
        require(match, "Data, orele sau fusul orar diferă de plan.")
        return match.group()

    first = select("M144-confirm")
    c.dialog_button("Anulează")
    fields((("Text", "Autocar"), ("Detalii", "Orar inițial")))
    details = select()
    require(details == first, "Traseu schimbat după anulare.")
    accept()
    fields((("Text", TRIP), ("Detalii", details)))
    return dict(body=TRIP, details=details)


def transfer_place(owner, base, path, source):
    def select(name, frame=None):
        c.click("Preia o cazare din plan")
        choose("Alege o cazare", name)
        confirm("Preiei cazarea?", (name, CITY, "elementul 1", "Linkul anterior va fi eliminat."), frame)

    old = (("Nume", "Loc inițial"), ("Detaliu", "Detaliu inițial"), ("Adresă HTTPS", OLD_URL))
    select(HOUSE)
    c.dialog_button("Anulează")
    fields(old)
    select(HOUSE)
    changed = write(owner, base, path, dict(name=RENAMED), source["version"])
    require(changed["id"] == source["id"] and changed["version"] == source["version"] + 1,
            "Schimbarea concurentă nu a fost confirmată.")
    accept(STALE)
    fields(old)
    select(RENAMED, "M145-confirm")
    accept()
    fields((("Nume", RENAMED), ("Detaliu", CITY), ("Adresă HTTPS", "")))
    return dict(items=[dict(name=RENAMED, detail=CITY, url="")]), changed


def verify(owner, base, initial, expected):
    saved = model.draft(owner, base, 2)
    draft = saved["draft"]
    require(saved["id"] == initial["id"] and saved["version"] == initial["version"] + 1
            and saved["publishedAt"] is draft["publishedAt"] is None and draft["settings"] == initial["draft"]["settings"]
            and draft["document"] == expected, "Au fost transferate alte date sau a fost alterată o altă secțiune.")
    current, previous = qa.api._request(owner, base + model.SITE + "/versions")["items"]
    for entry, version in ((current, draft), (previous, initial["draft"])):
        require(not entry["isPublished"] and not entry["publishedAt"] and entry["isCurrentDraft"] == (entry is current)
                and all(entry[k] == version[k] for k in ("id", "document", "settings", "contentHash")),
                "Istoricul invitației diferă.")
    require(not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"]
            and qa.api._request(owner, base + "/rsvp-form") is None, "Distribuire sau formular neașteptat.")
    c.note("verified", version=2, published=False, recipients=0, campaigns=0)
    return saved


def exercise(owner):
    modes = sys.argv[2:] or [ROUTE, STAY]
    c.sign_in()
    base, _ = w.prepare(owner, dated=True)
    grants = runner.test_plan(owner, base, "PRO")
    require({"workspace.read", "invitation.write", "invitation.read", "rsvp.read", "invitation.manage_recipients",
             "campaign.read", *(f"{m}.{p}" for m in modes for p in ("write", "read"))} <= grants, "Acces incomplet.")
    initial = seed(owner, base)
    expected = deepcopy(initial["draft"]["document"])
    if ROUTE in modes:
        route_path, route_source, at = prepare_route(owner, base)
    if STAY in modes:
        place_path, place_source = prepare_place(owner, base)

    model.enter_studio()
    c.screen(SAVED)
    for row in expected["sections"][1:]:
        kind = row["type"]
        if kind not in modes:
            continue
        c.step(row["title"] + " · anulare, preluare confirmată și izolarea datelor interne")
        c.click(row["title"])
        w.wait_page(row["title"], "Numele secțiunii")
        if kind == ROUTE:
            content = transfer_route(at)
        else:
            content, place_source = transfer_place(owner, base, place_path, place_source)
        row["content"] = dict(content, sectionStyle=dict(align="center", padding=48))
        c.click("Aplică modificările")
        c.screen(DIRTY)
        require(model.draft(owner, base, 1) == initial, "Scriere în invitație înainte de salvare.")
    c.click("Salvează schița")
    c.screen(SAVED)
    saved = verify(owner, base, initial, expected)

    c.step("Recitire în editor după repornire, fără publicare")
    model.enter_studio()
    c.screen(SAVED)
    for kind, title, frame, text in ((ROUTE, "Transport", "M144", TRIP), (STAY, "Cazare", "M145", RENAMED)):
        if kind not in modes:
            continue
        c.click(title)
        nodes = w.wait_page(title, "Numele secțiunii")
        require(text in safe(nodes), "Lipsește textul preluat după repornire.")
        model.capture(frame)
        c.back()
        c.screen(SAVED)
    require(verify(owner, base, initial, expected) == saved, "Readucerea în editor a schimbat schița.")
    if ROUTE in modes:
        live = qa.api._request(owner, base + route_path)
        require(all(live[key] == route_source[key] for key in ("id", "version", "status", "publishedAt", "routes", "vehicles")),
                "Planul de transport a fost modificat.")
    if STAY in modes:
        place, = qa.api._request(owner, base + "/accommodation-properties")["items"]
        require(place == place_source, "Proprietatea a fost modificată de editor.")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if sys.argv[2:] not in ([], [ROUTE], [STAY]) or len(sys.argv) < 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, model.HEIGHT)
        print("PASS preluare privată din plan", sys.argv[2:] or [ROUTE, STAY])
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL preluare", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
