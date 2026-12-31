#!/usr/bin/env python3
"""M227. Private rehearsal of single-household thank-you drafts, with no publication."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_closing", Path(__file__).with_name("android-closing-flow.py"))
closing = module_from_spec(spec)
spec.loader.exec_module(closing)
runner, c, w, qa, require = closing.runner, closing.c, closing.w, closing.qa, closing.require
HEIGHT = 1056
PAGE, PICK = "Mulțumiri", "Alege grupul"
GROUP, OTHER, EMPTY = "Familia Pop", "Familia Stan", "Grup gol"
ALBUM = "Fotografii private"
DRAFT = "Mesajul este salvat în ciornă. Nu a fost publicat."
ELIGIBILITY = "Publicul este limitat la grupul ales, cu participare confirmată și acces valabil în aplicația participanților."
MESSAGE, EDIT = "Multumim", "MultumimTuturor"
PLANS, CENTER = "/event-day/plans", "/event-day/command-center"
PREPARE = "Pregătește mulțumirile"
FIELD = "Mesajul tău"


def overview(on_return=None):
    def open_preparation():
        button = c.controls(PREPARE)
        x, y, right, bottom = map(int, re.findall(r"-?\d+", button.get("bounds")))
        if bottom - y < 60 or bottom > HEIGHT - 30:
            c.local.shell("input", "swipe", "482", "830", "482", "525", "600")
            button = c.controls(PREPARE)
            x, y, right, bottom = map(int, re.findall(r"-?\d+", button.get("bounds")))
        require(button.get("class") == "android.widget.Button" and
                button.get("focusable") == button.get("clickable") == button.get("enabled") == "true"
                and 0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT - 30
                and min(right - x, bottom - y) >= 60, "Acțiune incompletă la finalul evenimentului.")
        c.note("prepare-target", bounds=[x, y, right, bottom])
        c.rotation.tap(button)
        w.wait_page(PAGE, "Alege programul", w.SESSION, "Prin email")

    closing.enter()
    open_preparation()
    if on_return is not None:
        c.back()
        w.wait_page("După eveniment", c.TITLE, "Lista finală")
        on_return()
        c.back()
        w.more(c.TITLE, "După eveniment")
        c.note("thanks-return", closing=True, more=True)
        c.click("După eveniment")
        w.wait_page("După eveniment", c.TITLE, "Lista finală")
        open_preparation()


def choose():
    nodes = w.wait_page(PICK, "Caută grup", "Caută")
    c.inspect_controls((GROUP, OTHER, EMPTY), nodes)


def compose_target(nodes):
    button, = [n for n in nodes if n.get("text") == "Vezi mesajul"
               and n.get("class") == "android.widget.Button"]
    x, y, right, bottom = map(int, re.findall(r"-?\d+", button.get("bounds")))
    require(button.get("clickable") == button.get("focusable") == button.get("enabled") == "true"
            and 0 <= x < right <= 500 and HEIGHT * .80 <= y < bottom <= HEIGHT - 30
            and min(right - x, bottom - y) >= 60, "Acțiunea de previzualizare nu încape la baza ecranului.")
    c.note("preview-target", bounds=[x, y, right, bottom])
    return x, y, right, bottom


def preview(message):
    c.click("Vezi mesajul")
    nodes = w.wait_page("Previzualizare", GROUP, PAGE, message)
    c.inspect_controls(("Mesajul este destinat grupului ales, dacă are acces valabil și participare confirmată. "
                        "Salvarea ciornei nu publică mesajul.", "Salvează ciorna", "Modifică mesajul"), nodes)


def save(confirm):
    c.click("Salvează ciorna")
    c.screen("Ciornă pentru " + GROUP)
    c.dialog_button("Salvează" if confirm else "Anulează")


def detail(message):
    nodes = w.wait_page(PAGE, GROUP, "Ciornă", message)
    # The explanatory labels are static copy, so check the visible text independently
    # of the minimum tap area used for buttons and links.
    for label in (ELIGIBILITY, DRAFT):
        notice, = [n for n in nodes if n.get("class") == "android.widget.TextView"
                   and n.get("text", "").strip() == label]
        x, y, right, bottom = map(int, re.findall(r"-?\d+", notice.get("bounds")))
        require(0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT - 30,
                "Textul despre ciornă ori audiență depășește ecranul.")
        c.note("notice", draft=label == DRAFT, bounds=[x, y, right, bottom])
    c.inspect_controls(("Modifică mesajul",), nodes)


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner, dated=True)
    grants = runner.test_plan(owner, base, "PRO")
    require({"guest.read", "guest.write", "announcement.read", "announcement.write", "announcement.publish",
             "gallery.read", "gallery.write", "wedding_day.read", "wedding_day.write", "campaign.write",
             "invitation.read", "campaign.read"} <= grants, "Drepturi incomplete pentru evenimentul de test.")

    def get(path):
        return qa.api._request(owner, base + path)

    def post(path, **data):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                   "Idempotency-Key": str(uuid4())}
        req = Request(qa.api._BASE + base + path, method="POST", headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as res:
            require(res.status in (200, 201), "Pregătire API eșuată.")
            return json.load(res)["data"]

    c.step("M227 · conferință privată, fără invitație și fără contacte")
    w.assert_empty(owner, base)
    workspace = get("/bootstrap")["workspace"]
    require(base == "/workspaces/" + workspace["id"] and not get(PLANS)["items"]
            and not get("/households")["items"] and not get("/galleries")["items"], "Date preexistente.")
    event, = [e for e in get(CENTER)["availableEvents"] if e["title"] == w.SESSION]
    plan = post(PLANS, name=w.SESSION, weddingEventId=event["id"], timezone=workspace["timezone"],
                operationalDate=workspace["eventDate"][:10])
    route = PLANS + "/" + str(UUID(plan["id"]))
    endpoint = route + "/announcements"
    require(plan["status"] == "DRAFT" and not plan["announcements"], "Program neizolat.")
    ids = {}
    for name in (GROUP, OTHER, EMPTY):
        household = post("/households", name=name, side="COMMON", preferredLanguage="ro")
        ids[name] = str(UUID(household["id"]))
        if name != EMPTY:
            post("/guests", householdId=ids[name], firstName="Ana", lastName=name.split()[-1],
                 preferredLanguage="ro", side="COMMON", email=None, phone=None, isChild=False, isPlusOne=False,
                 plusOneAllowed=False, needsTransport=False, needsAccommodation=False)
    groups = get("/households")["items"]
    require({g["id"]: g["guestsCount"] for g in groups} == {ids[GROUP]: 1, ids[OTHER]: 1, ids[EMPTY]: 0},
            "Grupuri de test neconfirmate.")
    post("/galleries", weddingEventId=event["id"], name=ALBUM, visibility="HOUSEHOLDS", householdIds=[ids[GROUP]])
    album, = get("/galleries")["items"]
    require(album["workspaceId"] == workspace["id"] and album["weddingEventId"] == event["id"]
            and album["status"] == "DRAFT" and album["householdIds"] == [ids[GROUP]]
            and not album["items"], "Albumul nu este o ciornă privată.")
    # The title alone must never expose an announcement for multiple households in this editor.
    control = post(endpoint, title=PAGE, body="ControlGrupuri", channels=["GUEST_COMPANION"],
                   audiences=[dict(type="HOUSEHOLDS", selector=dict(householdIds=[ids[GROUP], ids[OTHER]]))])

    def audit(message=None):
        rows = get(endpoint)["items"]
        require(control in rows and len(rows) == (2 if message else 1), "Alt mesaj modificat sau duplicat.")
        for row in rows:
            require(row["workspaceId"] == workspace["id"] and row["planId"] == plan["id"]
                    and row["weddingEventId"] == event["id"] and row["createdById"] == runner.current_fixture[0]
                    and row["title"] == PAGE and row["status"] == "DRAFT" and row["delivery"] == {"total": 0}
                    and row["channels"] == ["GUEST_COMPANION"] and not row["publishAt"]
                    and not row["publishedAt"] and not row["cancelledAt"], "Mesaj în afara ciornelor private.")
        require(get("/galleries")["items"] == [album] and get("/households")["items"] == groups,
                "Au fost schimbate accesul la album sau lista de participanți.")
        c.note("thanks", drafts=len(rows), published=False, deliveries=0)
        if message:
            target, = [r for r in rows if r["id"] != control["id"]]
            audience, = target["audiences"]
            require(target["body"] == message and audience["type"] == "HOUSEHOLDS"
                    and audience["selector"] == {"householdIds": [ids[GROUP]]}, "Audiență sau text incorect.")
            return target

    def check_return():
        # Check M106 before reopening the preparation screen or selecting a recipient.
        audit()
        w.assert_empty(owner, base)
        stats = get(CENTER)["announcements"]
        require(not any(stats[key] for key in ("active", "scheduled", "failedDeliveries")),
                "La revenire există o publicare, o programare sau o livrare eșuată.")
        c.note("thanks-return-audit", page="M106", campaigns=0, scheduled=0, deliveries=0)

    audit()
    c.step("M106 · revenire din pregătire fără publicare sau livrare")
    overview(on_return=check_return)
    c.step("M227 · email indisponibil fără publicarea invitației")
    c.click("Pregătește un email")
    choose()
    c.click(GROUP)
    c.screen("Pentru email ai nevoie de o invitație publicată și de un destinatar înregistrat.")
    c.dialog_button("Am înțeles")
    choose()
    c.back()
    w.wait_page(PAGE, "Alege programul", w.SESSION)
    w.assert_empty(owner, base)
    c.click(w.SESSION)
    w.wait_page(PAGE, PREPARE, "Nu ai mesaje de mulțumire pentru acest program.")
    c.click(PREPARE)
    choose()
    c.click(EMPTY)
    nodes = w.wait_page(PAGE, EMPTY, "Grupul nu mai are persoane active. Verifică lista participanților.")
    require(not c.rotation.fields(nodes) and not any(n.get("text") == "Vezi mesajul" for n in nodes),
            "Grupul gol poate primi un mesaj.")
    c.capture("M227-empty", HEIGHT)
    c.back()
    choose()
    c.fill("Caută grup", "Pop")
    c.click("Caută")
    nodes = w.wait_page(PICK, "Pop", GROUP, "Persoane · 1")
    require(not any(n.get("text") in (EMPTY, OTHER) for n in nodes), "Căutarea nu a filtrat grupurile.")
    c.step("M227 · acces la album, păstrarea textului și anularea salvării")
    c.click(GROUP)
    original_target = compose_target(w.wait_page(PAGE, GROUP, FIELD, "Vezi mesajul"))
    field = c.controls(FIELD, editor=True)
    require(field.get("text", "") in ("", "Ne-am bucurat să vă avem alături."), "Mesaj preexistent.")
    c.capture("M227-initial", HEIGHT)
    c.local.type_at(*c.intents.center(field), MESSAGE)
    c.click("Verifică accesul la albume")
    nodes = w.wait_page("Acces la albume", GROUP, "Nu există albume publicate pentru acest grup.")
    require(not any(n.get("text") == ALBUM for n in nodes), "Un album nepublicat a fost prezentat ca accesibil.")
    c.capture("M227-albums", HEIGHT)
    c.click("Înapoi la mesaj")
    require(compose_target(w.wait_page(PAGE, GROUP, FIELD, MESSAGE, "Vezi mesajul")) == original_target,
            "Poziția previzualizării diferă la revenirea din album.")
    c.capture("M227", HEIGHT)
    preview(MESSAGE)
    c.capture("M227-preview", HEIGHT)
    save(False)
    w.wait_page("Previzualizare", GROUP, MESSAGE)
    audit()
    c.click("Modifică mesajul")
    w.wait_page(PAGE, GROUP, FIELD, MESSAGE)
    preview(MESSAGE)
    save(True)
    detail(MESSAGE)
    original = audit(MESSAGE)
    c.step("M227 · modificare în același grup, fără livrare sau programare")
    c.click("Modifică mesajul")
    w.wait_page("Editează ciorna", GROUP, "Mesaj", MESSAGE)
    field = c.controls("Mesaj", editor=True)
    c.rotation.tap(field)
    c.sleep(.3)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END")
    c.local.shell("input", "text", "Tuturor")
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    require(c.controls("Mesaj", editor=True).get("text") == EDIT, "Modificare incorectă.")
    preview(EDIT)
    require(audit(MESSAGE) == original, "Previzualizarea a salvat modificarea.")
    save(True)
    detail(EDIT)
    saved = audit(EDIT)
    require(saved["version"] == original["version"] + 1 and saved["id"] == original["id"]
            and saved["audiences"] == original["audiences"], "Versiune sau audiență diferită.")
    c.click("Anulează mesajul")
    c.screen("Anulezi mesajul?")
    c.dialog_button("Anulează")
    require(audit(EDIT) == saved, "Abandonarea anulării a modificat ciorna.")

    c.step("M227 · istoric după repornire și zero livrări")
    overview()
    c.click(w.SESSION)
    nodes = w.wait_page(PAGE, PREPARE, "Ciornă", "Reîncarcă")
    require(sum(n.get("text") == "Ciornă" for n in nodes) == 1
            and any(n.get("text", "").endswith(EDIT) for n in nodes)
            and not any(control["body"] in n.get("text", "") for n in nodes), "Istoric sau filtrare incorectă.")
    c.click("Ciornă")
    detail(EDIT)
    c.capture("M227-restored", HEIGHT)
    stats = get(CENTER)["announcements"]
    require(audit(EDIT) == saved and get(route)["status"] == "DRAFT"
            and not any(stats[k] for k in ("active", "scheduled", "failedDeliveries")), "Stare finală diferită.")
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
        print("PASS M227 · eligibilitate locală, album în ciornă, salvare și recitire fără publicare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M227", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
