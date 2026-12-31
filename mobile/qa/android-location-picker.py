#!/usr/bin/env python3
"""M011 · native location lists and persisted estimate, private localQa wedding."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("resume", Path(__file__).with_name("android-resume-flow.py"))
resume = module_from_spec(spec)
spec.loader.exec_module(resume)
runner, c, w, qa, require = resume.runner, resume.c, resume.w, resume.qa, resume.require
HEIGHT = 1055
COUNTRY, CITY = "România", "Brașov"
PAGE, RESUME = "Locul și invitații", "Reia de la buget"
COUNT = "Număr estimat de persoane"


def control(nodes, label, role):
    match, = [n for n in nodes if n.get("content-desc") == label]
    left, top, right, bottom = map(int, re.findall(r"-?\d+", match.get("bounds", "")))
    require(match.get("class") == "android.widget." + role and match.get("enabled") == "true"
            and match.get("clickable") == match.get("focusable") == "true"
            and 0 <= left < right <= 500 and 0 <= top < bottom <= HEIGHT
            and min(right - left, bottom - top) >= 60, "Control inaccesibil sau sub 48 dp.")
    return match


def location(expected=None):
    nodes = c.screen(PAGE)
    labels = {n.get("text") for n in nodes}
    require({"Nuntă", "Pasul 2 din 4", "Țară", "Oraș", "Câți invitați estimați?"} <= labels,
            "Pas sau tip greșit.")
    venue, = [n for n in nodes if n.get("text") == "Avem deja locația"]
    require(venue.get("checked") == "false" and not {"Locație", "Adresa locației"}.intersection(labels),
            "Locație selectată implicit.")
    country, city, count = c.rotation.fields(nodes)
    require(country.get("enabled") == city.get("enabled") == "true"
            and country.get("focusable") == city.get("focusable") == "true"
            and count == control(nodes, COUNT, "EditText"), "Câmpuri manuale indisponibile.")
    values = tuple(n.get("text", "") for n in (country, city, count))
    require(expected is None or expected == values, "Date de localizare sau estimare diferite.")
    return nodes, values


def picker(nodes, country, cancel=None, capture=None):
    label, value = ("Alege țara", COUNTRY) if country else ("Alege orașul", CITY)
    c.rotation.tap(control(nodes, label, "ImageButton"))
    dialog = c.screen(label)
    if capture == "M011-city":
        c.local.shell("input", "keyevent", "KEYCODE_HOME")
        c.sleep(2)
        require(b"Status: ok" in c.local.shell("am", "start", "-W", *runner.login.roles.LAUNCH),
                "Reluare eșuată.")
        c.sleep(2)
        dialog = c.screen(label)
    options, = [n for n in dialog if n.get("class") == "android.widget.ListView"]
    rows = [n for n in options.iter("node") if n.get("text", "").strip()]
    row, = [n for n in rows if n.get("text") == value]
    require(rows.index(row) < (1 if country else 4) and row.get("enabled") == "true",
            "Opțiunea nu este disponibilă în lista nativă.")
    if capture:
        c.capture(capture, HEIGHT)
    if cancel == "manual":
        manual, = [n for n in dialog if n.get("resource-id") == "android:id/button3"]
        require(manual.get("text", "").casefold() == "scrie manual" and manual.get("clickable") == "true",
                "Opțiunea de completare manuală lipsește.")
        c.rotation.tap(manual)
    elif cancel == "back":
        c.back()
    elif cancel == "button":
        c.dialog_button("Anulează")
    else:
        c.rotation.tap(row)


def audit(owner, base, original):
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + event["id"] and event["title"] == c.TITLE
            and event["eventType"] == "wedding", "Spațiu diferit după salvare.")
    draft = qa.api._request(owner, base + "/onboarding")
    place, guests = draft["location"], draft["guests"]
    require(draft["workspaceId"] == event["id"] and draft["status"] == "draft"
            and draft["currentStep"] == 5 and draft["version"] > original["version"]
            and all(draft[key] == original[key] for key in ("couple", "dateEvents"))
            and place["confirmed"] is True and guests["confirmed"] is True
            and place["country"] == COUNTRY and place["city"] == CITY
            and place["venueSelected"] is False and not place.get("venue") and not place.get("venueAddress")
            and guests["guestCount"] == "86", "Configurare salvată incorect.")
    people = qa.api._request(owner, base + "/guests")
    require(people["items"] == [] and people["summary"]["totalGuests"] == 0
            and people["summary"]["totalHouseholds"] == 0, "Estimarea a produs persoane reale.")
    w.assert_empty(owner, base)
    c.note("readback", step=5, estimate=86, guests=0, households=0)
    return draft


def exercise(owner):
    c.step("M011 · cont nou și nuntă cu dată flexibilă")
    require(qa.api._request(owner, "/workspaces") == [], "Contul inițial nu este gol.")
    c.sign_in()
    c.click("Creează un eveniment")
    nodes = c.screen("Ce organizezi?")
    require([n.get("text") for n in nodes if n.get("checked") == "true"] == ["Nuntă"], "Tip inițial greșit.")
    c.click("Continuă")
    c.screen("Numele și data")
    c.fill("Primul partener", "AnaTest")
    c.fill("Al doilea partener", "IonTest")
    c.fill("Titlul nunții", c.TITLE)
    unknown = c.controls("Încă nu știm data")
    if unknown.get("checked") != "true":
        c.rotation.tap(unknown)
    c.click("Continuă")
    nodes, initial = location()
    event, = qa.api._request(owner, "/workspaces")
    require(event["title"] == c.TITLE and event["eventType"] == "wedding", "Identitate incorectă.")
    base = "/workspaces/" + str(UUID(event["id"]))
    if re.fullmatch(r"/tmp/sarbato-registration-[A-Za-z0-9]{6}/location-picker", str(c.target)):
        c.target.with_suffix(".event").write_text(c.TITLE + "\n")
    original = qa.api._request(owner, base + "/onboarding")
    c.step("M011 · anulare țară și alegere România")
    picker(nodes, True, cancel="button", capture="M011-country")
    nodes, _ = location(initial)
    picker(nodes, True)
    nodes, chosen = location()
    require(chosen[0] == COUNTRY and chosen[2] == initial[2], "Țara nu a fost preluată.")
    c.step("M011 · anulare prin Înapoi și alegere Brașov")
    picker(nodes, False, cancel="back", capture="M011-city")
    nodes, _ = location(chosen)
    picker(nodes, False, cancel="manual")
    nodes, _ = location(chosen)
    city = c.rotation.fields(nodes)[1]
    require(city.get("focused") == "true" and not chosen[1], "Orașul nu a primit focus pentru scriere manuală.")
    c.local.type_at(*c.intents.center(city), "OrasTest")
    nodes, _ = location((COUNTRY, "OrasTest", initial[2]))
    picker(nodes, False)
    nodes, _ = location((COUNTRY, CITY, initial[2]))
    field = control(nodes, COUNT, "EditText")
    if initial[2]:
        require(initial[2].isdigit() and len(initial[2]) <= 7, "Estimare neașteptată.")
        c.rotation.tap(field)
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(initial[2])))
    c.local.type_at(*c.intents.center(field), "86")
    selected = (COUNTRY, CITY, "86")
    nodes, _ = location(selected)
    c.rotation.tap(control(nodes, "Scade numărul", "Button"))
    nodes, _ = location((COUNTRY, CITY, "85"))
    c.rotation.tap(control(nodes, "Crește numărul", "Button"))
    nodes, _ = location(selected)
    picker(nodes, True, cancel="back")
    nodes, _ = location(selected)
    picker(nodes, False, cancel="button")
    location(selected)
    c.capture("M011", HEIGHT)
    require(qa.api._request(owner, base + "/onboarding") == original, "Salvare prematură.")
    c.step("M011 · salvare și verificarea estimării prin API")
    resume.save_exit()
    c.controls(RESUME)
    saved = audit(owner, base, original)
    c.step("M011 · repornire, reluare de la buget și Înapoi la locație")
    resume.restore_setup(RESUME)
    c.click(RESUME)
    c.screen("Bugetul și stilul")
    c.back()
    location(selected)
    c.capture("M011-resumed", HEIGHT)
    require(audit(owner, base, original) == saved, "Reluarea a rescris configurarea.")
    resume.restore_setup(RESUME)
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
        print("PASS M011 · România, Brașov, anulare, 86 estimați, zero persoane și reluare după repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M011", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        with (c.target / "audit.json").open("x", encoding="utf-8") as file:
            json.dump(c.diagnostics, file, ensure_ascii=False, indent=2)
