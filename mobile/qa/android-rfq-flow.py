#!/usr/bin/env python3
"""M082 native RFQ creation and M083 empty comparison, with no vendor selection or delivery."""
from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo
import json
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_catalog", Path(__file__).with_name("android-vendors-flow.py"))
vendors = module_from_spec(spec)
spec.loader.exec_module(vendors)
runner, c, w, qa, require = vendors.runner, vendors.c, vendors.w, vendors.qa, vendors.require
HEIGHT = 1055
TITLE = "MuzicaForum"
DESCRIPTION = "SonorizareOptOre"
NEED = "Microfoane"
QUESTION = "LuminiIncluse"
MAXIMUM = "Buget maxim (RON)"
NO_SEND = "Alege cel puțin un furnizor cu profil public."


def requests_page():
    w.restore()
    vendors.icon(vendors.catalog(), "Acțiuni pentru furnizori")
    w.wait_page("Acțiuni", c.TITLE, "Cereri de ofertă")
    c.click("Cereri de ofertă")
    w.wait_page("Cereri de ofertă", c.TITLE, "Cerere nouă")


def replace(label, old, new):
    node = c.controls(label, editor=True)
    require(node.get("text") == old, "Valoare inițială diferită.")
    c.rotation.tap(node)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(old)))
    c.fill(label, new)


def choose_music():
    # The initial value is at the bottom of the service dropdown.
    c.click("Altele")
    for _ in range(5):
        rows = [n for n in c.rotation.snapshot() if n.get("class") == "android.widget.CheckedTextView"]
        require(len(rows) >= 2, "Lista de servicii nu s-a deschis.")
        for row in rows:
            if row.get("text") == "Muzică":
                c.rotation.tap(row)
                c.controls("Muzică")
                return
        left, top, right, _ = map(int, re.findall(r"\d+", rows[0].get("bounds")))
        bottom = int(re.findall(r"\d+", rows[-1].get("bounds"))[-1])
        x = str((left + right) // 2)
        c.local.shell("input", "swipe", x, str(top + 50), x, str(bottom - 50), "600")
    raise c.rotation.Failure("Opțiunea Muzică nu este disponibilă.")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    needed = {"marketplace.read", "rfq.read", "rfq.write", "rfq.send", "offer.read", "booking.read"}
    if not needed <= grants:
        grants = runner.test_plan(owner, base, "PLUS")
    require(needed <= grants, "Acces comercial incomplet.")
    vendors.audit(owner, base)

    def get(path):
        return qa.api._request(owner, base + path)

    event = get("/bootstrap")["workspace"]
    zone = ZoneInfo(event["timezone"])
    require(event["currency"] == "RON" and event["eventDate"], "Moneda sau data conferinței lipsesc.")
    c.step("M082 cerere de ofertă fără destinatari")
    requests_page()
    c.controls("Nu ai cereri de ofertă.")
    c.click("Cerere nouă")
    w.wait_page("Cerere de ofertă", "Schiță · " + c.TITLE, "Titlu", "Serviciu")
    c.fill("Titlu", TITLE)
    choose_music()
    c.fill("Ce ai nevoie", DESCRIPTION)
    c.fill("Număr de participanți, opțional", "80")
    location = c.controls("Loc", editor=True).get("text", "")
    if not location:
        location = "Brasov"
        c.fill("Loc", location)
    require("brasov" in location.casefold(), "Locația inițială nu este cea a conferinței.")
    c.capture("M082", HEIGHT)
    c.fill("Buget minim (RON)", "4000")
    c.fill(MAXIMUM, "3000")
    c.click("Salvează schița")
    require(c.controls(MAXIMUM, editor=True).get("focused") == "true" and not get("/rfqs")["items"],
            "Buget maxim mai mic decât minimul acceptat.")
    replace(MAXIMUM, "3000", "4500")
    c.fill("Cerințe noi, câte una pe rând", NEED)
    c.fill("Întrebări noi, câte una pe rând", QUESTION)
    c.click("Text")
    c.click("Da sau nu")
    c.controls("Da sau nu")
    c.capture("M082-questions", HEIGHT)
    c.click("Salvează schița")
    c.screen("Alege un termen de răspuns în viitor.")
    c.dialog_button("Am înțeles")
    require(not get("/rfqs")["items"], "Schiță salvată fără termen.")
    due_day = datetime.now(zone).date() + timedelta(days=7)
    c.click("Alege termenul de răspuns")
    c.dialog_button("OK")
    c.dialog_button("OK")
    c.controls("Fus orar · " + event["timezone"])
    c.click("Salvează schița")
    w.wait_page(TITLE, "Schiță", DESCRIPTION, "Participanți · 80")
    c.controls(NO_SEND)
    c.capture("M082-draft", HEIGHT)
    initial, = get("/rfqs")["items"]
    key = str(UUID(initial["id"]))
    route = "/rfqs/" + key

    def audit(edited=False):
        listed, = get("/rfqs")["items"]
        detail = get(route)
        preview = get(route + "/recipient-preview")
        comparison = get(route + "/offer-comparison")
        due = datetime.fromisoformat(detail["responseDeadline"].replace("Z", "+00:00")).astimezone(zone)
        require(detail == listed and detail["id"] == key and detail["workspaceId"] == event["id"]
                and detail["createdById"] == str(runner.current_fixture[0])
                and detail["version"] == initial["version"] + int(edited) and detail["status"] == "DRAFT"
                and detail["title"] == TITLE and detail["category"] == "MUSIC"
                and detail["description"] == DESCRIPTION and detail["locationSnapshot"]["name"] == location
                and detail["guestCount"] == (90 if edited else 80)
                and detail["eventDate"][:10] == event["eventDate"][:10]
                and due.date() == due_day and (due.hour, due.minute) == (10, 0)
                and detail["currency"] == "RON" and detail["budgetRangeMinMinor"] == 400000
                and detail["budgetRangeMaxMinor"] == 450000, "Schiță sau versiune incorectă.")
        ask, = detail["questions"]
        require(ask["responseType"] == "BOOLEAN" and ask["question"] == QUESTION
                and ask["required"] and ask["position"] == 0 and not ask["options"],
                "Întrebarea nu a fost păstrată.")
        if edited:
            require(not detail["requirements"], "Cerință eliminată încă prezentă.")
        else:
            need, = detail["requirements"]
            require(need["type"] == "CUSTOM" and need["label"] == NEED and need["required"]
                    and need["position"] == 0, "Cerință nesalvată.")
        require(detail["sentAt"] is None and not detail["recipients"] and not detail["offerCount"]
                and detail["progress"]["total"] == 0 and not preview["items"] and preview["canSend"] is False
                and preview["rfq"]["id"] == comparison["rfqId"] == key and not comparison["items"]
                and comparison["currency"] is None and not get("/offers")["items"]
                and not get("/bookings")["items"], "Destinatari, oferte sau rezervări neașteptate.")
        c.note("verified", version=detail["version"], offers=0, recipients=0, requirements=len(detail["requirements"]))
        return detail

    audit()
    c.step("M083 compararea fără oferte primite")
    c.click("Compară ofertele")
    w.wait_page("Compară ofertele", "Nu ai primit încă oferte.")
    c.capture("M083-empty", HEIGHT)
    c.back()
    w.wait_page(TITLE, "Schiță", DESCRIPTION)
    c.step("M082 actualizare, eliminarea unei cerințe și păstrarea întrebării")
    c.click("Editează cererea")
    w.wait_page("Cerere de ofertă", TITLE, "Muzică", DESCRIPTION)
    replace("Număr de participanți, opțional", "80", "90")
    keep = "Păstrează cerința · " + NEED
    require(c.controls(keep).get("checked") == "true", "Cerința lipsește la editare.")
    c.click(keep)
    require(c.controls(keep).get("checked") == "false"
            and c.controls("Păstrează întrebarea · " + QUESTION).get("checked") == "true",
            "Eliminarea cerinței a modificat întrebarea.")
    c.capture("M082-edit", HEIGHT)
    audit()
    c.click("Salvează schița")
    w.wait_page(TITLE, "Schiță", "Participanți · 90")
    saved = audit(True)
    c.step("M082 recitire la rece, ștergere anulată și confirmată")
    requests_page()
    c.controls("Schiță · Oferte 0")
    c.click(TITLE)
    w.wait_page(TITLE, "Schiță", "Participanți · 90", QUESTION)
    c.click("Șterge cererea")
    c.dialog_button("Anulează")
    require(audit(True) == saved, "Schiță modificată la repornire sau anulare.")
    c.click("Șterge cererea")
    c.dialog_button("Șterge")
    w.wait_page("Cereri de ofertă", c.TITLE)
    c.controls("Nu ai cereri de ofertă.")
    vendors.audit(owner, base)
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
        print("PASS schiță ofertă, validări, comparație goală, editare și ștergere fără trimitere.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL cerere", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
