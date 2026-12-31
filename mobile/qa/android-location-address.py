#!/usr/bin/env python3
"""M011 · păstrarea unei adrese fără venueSelected și eliminarea explicită a estimării."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request

sys.dont_write_bytecode = True
spec = spec_from_file_location("summary", Path(__file__).with_name("android-setup-summary.py"))
summary = module_from_spec(spec)
spec.loader.exec_module(summary)
runner, resume, c, qa, require = summary.runner, summary.resume, summary.c, summary.qa, summary.require
PAGE, SWITCH = summary.ROWS[1][0], "Avem deja locația"
ADDRESS, COUNT = "Aleea Florilor 12", "Număr estimat de persoane"


def verify_update(previous, current, place, guests):
    require(current["version"] == previous["version"] + 1 and current["location"] == place
            and current["guests"] == guests and all(current[k] == previous[k] for k in (
                "id", "workspaceId", "status", "currentStep", "completedAt", "couple", "dateEvents",
                "budget", "style", "existingProgress", "planningPreferences")),
            "Versiune incorectă sau modificări în afara datelor alese.")


def prepare(owner):
    base, original = summary.prepare(owner)
    place = dict(original["location"], venueAddress=ADDRESS, region="Brașov", locationFlex="fix")
    del place["venueSelected"]
    guests = dict(original["guests"], transport="21", accommodation="14")
    require("venue" not in place and guests["guestCount"] == "86", "Date inițiale diferite.")
    req = Request(qa.api._BASE + base + "/onboarding", method="PATCH",
                  headers={"Content-Type": "application/json", "If-Match": str(original["version"]),
                           "X-CSRF-Token": qa.workspace.csrf(owner)},
                  data=json.dumps(dict(location=place, guests=guests)).encode())
    with owner.open(req, timeout=12) as response:
        require(response.status == 200, "Pregătirea adresei fără indicator a eșuat.")
        initial = json.load(response)["data"]
    verify_update(original, initial, place, guests)
    return base, initial


def audit(owner, base, expected, estimate):
    draft = qa.api._request(owner, base + "/onboarding")
    require(draft == expected, "Schița a fost rescrisă fără confirmare.")
    if estimate is None:
        require("guestCount" not in draft["guests"], "Estimarea ștearsă a rămas în schiță.")
    else:
        require(draft["guests"]["guestCount"] == str(estimate), "Estimare diferită în schiță.")
    people = qa.api._request(owner, base + "/guests")
    require(not people["items"] and people["summary"]["totalGuests"] == people["summary"]["totalHouseholds"] == 0,
            "Estimarea a produs persoane sau grupuri.")
    dashboard = qa.api._request(owner, base + "/dashboard")
    crm, operations = dashboard["guestCrm"], dashboard["operations"]
    require(crm["estimatedGuests"] == estimate and crm["activeGuests"] == crm["invited"] == 0
            and crm["transportRequests"] == crm["accommodationRequests"] == 0
            and all(operations[key]["requests"] == operations[key]["assignedGuests"] == 0
                    for key in ("transport", "accommodation")), "Estimare sau cereri logistice incorecte.")
    c.note("readback", version=draft["version"], estimate=estimate, address="venueAddress" in draft["location"],
           guests=0, households=0, transportRequests=0, accommodationRequests=0)


def check_summary(estimate):
    nodes = c.screen(summary.prefs.SUMMARY)
    row, = [node for node in nodes if node.get("clickable") == node.get("enabled") == "true"
            and any(child.get("text") == PAGE for child in node.iter("node"))]
    detail, = [child.get("text") for child in row.iter("node") if child.get("text") not in (None, "", PAGE)]
    expected = "Brașov" if estimate is None else f"Brașov · {estimate} de persoane"
    require(detail == expected, "Rezumatul nu corespunde estimării.")
    return row


def counter(value):
    nodes = c.rotation.snapshot()
    if c.visible_control(nodes, "+") is None:
        c.controls("+")
        nodes = c.rotation.snapshot()
    field, = [n for n in nodes if n.get("content-desc") == COUNT]
    require(field.get("class") == "android.widget.EditText" and field.get("enabled") == "true"
            and field.get("text", "") == value, "Estimare afișată incorect.")
    return field


def reopen(estimate, capture):
    resume.restore_setup(summary.prefs.VERIFY)
    button, _ = c.intents.wait_for(c.local, "Button", summary.prefs.VERIFY, timeout=15)
    c.rotation.tap(button)
    c.rotation.tap(check_summary(estimate))
    nodes = c.screen("Pasul 2 din 4")
    labels = {n.get("text") for n in nodes}
    switch, = [n for n in nodes if n.get("text") == SWITCH]
    active = estimate is not None
    require({PAGE, "România", "Brașov"} <= labels and switch.get("checked") == str(active).lower(),
            "Localitate sau stare a locației incorectă.")
    if active:
        require(c.controls("Adresa locației", editor=True).get("text") == ADDRESS
                and not c.controls("Locație", editor=True).get("text"), "Adresă pierdută sau nume inventat.")
    else:
        require(not labels.intersection({"Locație", "Adresa locației", ADDRESS}),
                "Adresa eliminată apare la redeschidere.")
    counter(str(estimate) if active else "")
    c.capture(capture)


def exercise(owner):
    c.step("M011 · adresă fără nume și fără indicator de locație")
    c.sign_in()
    base, initial = prepare(owner)
    audit(owner, base, initial, 86)
    reopen(86, "M011-address-only")

    c.step("M011 · o singură persoană în plus în estimare")
    increase = c.controls("+")
    require(increase.get("content-desc") == "Crește numărul", "Buton de creștere neidentificat.")
    c.rotation.tap(increase)
    counter("87")
    require(qa.api._request(owner, base + "/onboarding") == initial, "Estimarea s-a salvat prematur.")
    c.click("Continuă")
    check_summary(87)
    updated = qa.api._request(owner, base + "/onboarding")
    place = dict(initial["location"], venueSelected=True)
    verify_update(initial, updated, place, dict(initial["guests"], guestCount="87"))
    audit(owner, base, updated, 87)
    reopen(87, "M011-address-retained")

    c.step("M011 · renunțare la locație și ștergerea estimării")
    c.click(SWITCH)
    require(c.controls(SWITCH).get("checked") == "false", "Locația a rămas activă.")
    c.rotation.tap(counter("87"))
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL", "KEYCODE_DEL")
    counter("")
    c.capture("M011-address-cleared")
    require(qa.api._request(owner, base + "/onboarding") == updated, "Ștergere înainte de salvare.")
    c.click("Continuă")
    check_summary(None)
    cleared = qa.api._request(owner, base + "/onboarding")
    place = dict(updated["location"], venueSelected=False)
    del place["venueAddress"]
    guests = dict(updated["guests"])
    del guests["guestCount"]
    verify_update(updated, cleared, place, guests)
    audit(owner, base, cleared, None)

    c.step("M011 · recitire după repornire fără estimare sau adresă")
    reopen(None, "M011-address-restarted")
    audit(owner, base, cleared, None)
    summary.audit(owner, base, cleared)
    c.failure_logout()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M011 · adresă păstrată, 86 → 87 → estimare absentă, zero persoane și grupuri.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M011", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
