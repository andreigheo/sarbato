#!/usr/bin/env python3
"""M175. android-campaign-schedule.py OUTPUT. Stop at confirmation, never schedule or send."""
from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
spec = spec_from_file_location("recipient_fixture", Path(__file__).with_name("android-recipient-links.py"))
links = module_from_spec(spec)
spec.loader.exec_module(links)
runner, c, w, qa, require = links.runner, links.c, links.w, links.qa, links.require
campaign = links.distribution
picker = links.helper("reschedule-flow")
campaign.c = picker.c = c
HEIGHT = 1057
ACTION = "Programează"
CHOOSE = "Alege data și ora"
PREVIEW = "Verifică destinatarii"
MONTHS = "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split()


def schedule_button():
    # The form, the preview and the final dialog share a label. Never tap a dialog action.
    button = c.controls(ACTION)
    require(button.get("class") == "android.widget.Button" and button.get("clickable") == "true"
            and not button.get("resource-id", "").startswith("android:id/"),
            "Buton de programare în afara formularului sau a previzualizării.")
    c.rotation.tap(button)


def form(zone, time_label=CHOOSE):
    nodes = w.wait_page("Programare", "Email", "Destinatari · 1")
    c.inspect_controls((campaign.AUDIENCE, "Subiect", campaign.SUBJECT, "Când trimiți?", time_label,
                        "Fusul orar al evenimentului · " + str(zone), ACTION), nodes)


def pick_future(zone):
    c.click(CHOOSE)
    c.screen("OK", "Button")
    today = datetime.now(zone).date()
    selected = today + timedelta(days=2)
    picker.choose_date(selected.day, advance=selected.month != today.month)
    # PlanSession.pickInstant opens the native clock at 10:00 in the event zone.
    at = datetime(selected.year, selected.month, selected.day, 10, tzinfo=zone)
    offset = at.strftime("%z")
    offset = "Z" if offset == "+0000" else offset[:3] + ":" + offset[3:]
    return f"{at.day} {MONTHS[at.month-1]} {at.year} · 10:00 {offset}"


def exercise(owner):
    c.sign_in()
    c.step("M175 · un singur grup sintetic cu email local")
    verify_empty = links.prepare(owner)
    initial = verify_empty()
    event, = qa.api._request(owner, "/workspaces")
    base = "/workspaces/" + event["id"]
    version = initial["invitationVersionId"]

    def read(path):
        return qa.api._request(owner, base + path)

    bootstrap = read("/bootstrap")
    zone = ZoneInfo(bootstrap["workspace"]["timezone"])
    require(event["title"] == c.TITLE and bootstrap["workspace"]["id"] == event["id"]
            and {"campaign.send", "campaign.write", "campaign.read", "campaign.view_delivery"}
            <= set(bootstrap["membership"]["capabilities"]), "Acces la campanii incomplet.")
    saved = links.write(owner, base, "/campaigns", dict(name=campaign.NAME, channel="EMAIL",
                        purpose="INVITATION", template=dict(subject=campaign.SUBJECT, body=campaign.BODY),
                        invitationVersionId=version, audienceFilter={}))
    require(campaign.draft(owner, base, version) == saved, "Schița de test nu corespunde.")
    route = "/campaigns/" + saved["id"]
    audience = read(route + "/audience-preview")
    require(audience["total"] == audience["valid"] == 1 and audience["invalid"] == 0
            and not audience["invalidRecipients"] and re.fullmatch("[a-f0-9]{64}", audience["audienceRevision"]),
            "Audiența nu are exact un singur destinatar eligibil.")

    def unscheduled():
        require(campaign.draft(owner, base, version) == saved
                and read(route + "/audience-preview") == audience
                and read("/invitation-recipients")["items"] == [initial]
                and not qa.inbox(campaign.ADDRESS), "Programare, livrare sau audiență diferită.")
        c.note("verified", scheduled=False, deliveries=0, version=1, eligible=1)

    links.restart()
    c.click(c.TITLE)
    c.controls("PLANUL TĂU")
    w.enter_more()
    c.click("Destinatari și răspunsuri")
    w.wait_page("Distribuire", "Invitație publicată · v1")
    c.click("Campanii prin email")
    w.wait_page("Campanii prin email", campaign.NAME)
    c.click(campaign.NAME)
    w.wait_page(campaign.NAME, "Schiță", campaign.SUBJECT)
    c.click(PREVIEW)
    w.wait_page(PREVIEW, campaign.NAME, "Adrese valide · 1 din 1")
    schedule_button()
    form(zone)
    c.step("M175 · dată lipsă și anularea selectorului nativ")
    schedule_button()
    c.screen("Alege o oră viitoare.")
    c.dialog_button("Am înțeles")
    c.click(CHOOSE)
    c.screen("OK", "Button")
    c.back()
    form(zone)
    unscheduled()

    c.step("M175 · oră viitoare în fusul evenimentului")
    label = pick_future(zone)
    form(zone, label)
    c.capture("M175", HEIGHT)
    schedule_button()
    c.screen("Anulează", "Button")
    c.capture("M175-confirm", HEIGHT)
    unscheduled()
    # The positive action enters the worker queue. Only the negative button is allowed.
    links.cancel(ACTION, ACTION, campaign.NAME, "Către · " + campaign.AUDIENCE,
                 "Subiect · " + campaign.SUBJECT, "Vei trimite un mesaj prin email · " + label + " · " + str(zone))
    form(zone, label)
    unscheduled()

    c.step("M175 · revenire fără programare și eliminarea schiței")
    c.back()
    w.wait_page(PREVIEW, campaign.NAME, "Adrese valide · 1 din 1")
    schedule_button()
    form(zone)
    c.back()
    w.wait_page(PREVIEW, campaign.NAME, "Adrese valide · 1 din 1")
    c.back()
    w.wait_page(campaign.NAME, "Schiță", campaign.SUBJECT)
    unscheduled()
    c.click("Șterge schița")
    c.screen("Ștergi campania?")
    c.dialog_button("Șterge")
    w.wait_page("Campanii prin email", "Nu există campanii.")
    links.restart()
    require(verify_empty() == initial, "Destinatar modificat după repornire.")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-campaign-schedule.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M175 · alegere, confirmare anulată, zero programări și livrări.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M175", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
