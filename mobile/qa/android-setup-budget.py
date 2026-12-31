#!/usr/bin/env python3
"""M012 · preserve the wedding estimate and styles on a new private localQa account."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("location", Path(__file__).with_name("android-location-picker.py"))
loc = module_from_spec(spec)
spec.loader.exec_module(loc)
runner, resume, c, w, qa, require = loc.runner, loc.resume, loc.c, loc.w, loc.qa, loc.require
HEIGHT = 1055
PAGE, RESUME = "Bugetul și stilul", "Reia de la preferințe"
STYLES = ("Grădină", "Modern", "Tradițional", "Minimalist")
CHOSEN = (STYLES[0], STYLES[2])
RAW, FORMATTED = "50000", "50.000"


def prepare(owner):
    c.step("M012 · nuntă nouă până la pasul 3")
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
    flexible = c.controls("Încă nu știm data")
    if flexible.get("checked") != "true":
        c.rotation.tap(flexible)
    c.click("Continuă")
    nodes, _ = loc.location()
    loc.picker(nodes, True)
    nodes, _ = loc.location()
    loc.picker(nodes, False)
    nodes, _ = loc.location((loc.COUNTRY, loc.CITY, ""))
    count = loc.control(nodes, loc.COUNT, "EditText")
    c.local.type_at(*c.intents.center(count), "86")
    loc.location((loc.COUNTRY, loc.CITY, "86"))
    c.click("Continuă")
    c.screen(PAGE)
    event, = qa.api._request(owner, "/workspaces")
    require(event["title"] == c.TITLE and event["eventType"] == "wedding", "Alt eveniment.")
    base = "/workspaces/" + str(UUID(event["id"]))
    if event["title"] == c.TITLE and c.target.parent.name.startswith("sarbato-registration-"):
        with c.target.with_suffix(".event").open("x", encoding="utf-8") as marker:
            marker.write(c.TITLE + "\n")
    draft = qa.api._request(owner, base + "/onboarding")
    require(draft["workspaceId"] == event["id"] and draft["status"] == "draft" and draft["currentStep"] == 5
            and draft["location"]["country"] == loc.COUNTRY and draft["location"]["city"] == loc.CITY
            and draft["guests"]["guestCount"] == "86"
            and not draft["budget"].get("confirmed") and not draft["style"].get("confirmed"),
            "Configurarea nu pornește din M011.")
    return base, draft


def screen(value, currency, selected):
    nodes = c.screen(PAGE)
    labels = {n.get("text") for n in nodes}
    require({"Nuntă", "Pasul 3 din 4", "Buget estimat", "Ce stil vă place?",
             "Alegeți unul sau mai multe."} <= labels, "Titluri sau pas greșit.")
    field, = c.rotation.fields(nodes)
    require(field.get("text", "") == value and field.get("enabled") == field.get("focusable") == "true",
            "Suma sau formatul afișat este incorect.")
    button = loc.control(nodes, "Monedă · " + currency, "Button")
    require(button.get("text") == currency, "Moneda diferă de eticheta accesibilă.")
    cards = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    require(tuple(n.get("text") for n in cards) == STYLES, "Stiluri absente sau duplicate.")
    for card in cards:
        x, y, right, bottom = map(int, re.findall(r"-?\d+", card.get("bounds", "")))
        require(card.get("enabled") == card.get("focusable") == card.get("clickable") ==
                card.get("checkable") == "true" and min(right - x, bottom - y) >= 60
                and card.get("checked") == ("true" if card.get("text") in selected else "false"),
                "Stil inaccesibil sau selecție multiplă incorectă.")
    return field, button, dict(zip(STYLES, cards))


def currency_dialog(button, choice=None):
    c.rotation.tap(button)
    nodes = c.screen("Monedă")
    require(any(n.get("text") == "Suma rămâne aceeași. Nu se face conversie valutară." for n in nodes),
            "Lipsește explicația monedei.")
    options = [n for n in nodes if n.get("class") == "android.widget.CheckedTextView"]
    require([n.get("text") for n in options] == ["RON", "EUR"]
            and [n.get("text") for n in options if n.get("checked") == "true"] == [button.get("text")],
            "Opțiuni de monedă incorecte.")
    if choice is None:
        c.back()
    else:
        row, = [n for n in options if n.get("text") == choice]
        c.rotation.tap(row)


def check_budget_label(flow, label):
    # Expansion scrolls "Alte stiluri" to y=18. Static labels have no tap target.
    nodes = flow.screen(label)
    flow.require(not any(n.get("text") == "Am înțeles" for n in nodes), "Aplicația a afișat o eroare.")
    heading, = [n for n in nodes if n.get("text") == label]
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    viewport = list(map(int, re.findall(r"-?\d+", scroll.get("bounds", ""))))
    bounds = list(map(int, re.findall(r"-?\d+", heading.get("bounds", ""))))
    flow.note("budget-label", label=label, bounds=bounds, viewport=viewport)
    flow.require(heading.get("class") == "android.widget.TextView" and heading.get("enabled") == "true"
                 and heading.get("clickable") == "false" and viewport[0] <= bounds[0] < bounds[2] <= viewport[2]
                 and viewport[1] < bounds[1] < bounds[3] < viewport[3], "Etichetă statică tăiată sau incorectă.")


def advanced(edit):
    c.click("Mai multe opțiuni")
    check_budget_label(c, "Alte stiluri")
    classic = c.controls("Clasic")
    require(classic.get("class") == "android.widget.CheckBox" and classic.get("checkable") == "true"
            and classic.get("checked") == ("false" if edit else "true"), "Selecția Clasic e incorectă.")
    if edit:
        c.rotation.tap(classic)
        require(c.controls("Clasic").get("checked") == "true", "Stilul Clasic nu s-a bifat.")
        c.fill("Culori preferate", "Verde")
    require(c.controls("Culori preferate", editor=True).get("text") == "Verde", "Culoare diferită.")
    c.capture("M012-advanced" if edit else "M012-advanced-resumed", HEIGHT)
    # Do not let the generic down-first search scroll through all the priorities.
    for _ in range(6):
        nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
        toggle = c.visible_control(nodes, "Mai puține opțiuni")
        if toggle is not None:
            c.rotation.tap(toggle)
            break
        c.local.shell("input", "swipe", "482", "260", "482", "860", "600")
    else:
        raise AssertionError("Controlul de restrângere lipsește.")
    c.local.shell("input", "swipe", "482", "260", "482", "860", "600")
    screen(FORMATTED, "EUR", CHOSEN)


def no_expenses(owner, base):
    budget = qa.api._request(owner, base + "/budget")
    require(budget["plan"] is None and budget["summary"] is None
            and budget["items"] == budget["categories"] == [], "Estimarea a produs un buget operațional.")
    for path in ("/expenses", "/payments", "/payment-schedules", "/guests"):
        require(qa.api._request(owner, base + path)["items"] == [], "Înregistrare neașteptată.")
    c.note("empty-ledger", expenses=0, payments=0, schedules=0, guests=0)


def audit(owner, base, original):
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + event["id"] and event["title"] == c.TITLE, "Alt spațiu.")
    saved = qa.api._request(owner, base + "/onboarding")
    require(saved["workspaceId"] == event["id"] and saved["status"] == "draft"
            and saved["currentStep"] == 7 and saved["version"] == original["version"] + 1
            and saved["budget"]["confirmed"] is True and saved["budget"]["budget"] == RAW
            and saved["budget"]["currency"] == "EUR" and saved["style"]["confirmed"] is True
            and saved["style"]["styles"] == ["garden", "traditional", "classic"]
            and saved["style"]["colors"] == "Verde"
            and all(saved[k] == original[k] for k in ("couple", "dateEvents", "location", "guests",
                                                       "existingProgress", "planningPreferences")),
            "Suma, moneda, stilurile sau alte secțiuni nu corespund.")
    no_expenses(owner, base)
    c.note("readback", step=7, amount=RAW, currency="EUR", styles=saved["style"]["styles"])
    return saved


def exercise(owner):
    base, original = prepare(owner)
    no_expenses(owner, base)
    c.step("M012 · sumă exactă, formatare și anularea schimbării monedei")
    field, _, _ = screen("", "RON", ())
    c.local.type_at(*c.intents.center(field), RAW)
    field, button, _ = screen(RAW, "RON", ())
    require(field.get("focused") == "true", "Editorul sumei nu are focus.")
    currency_dialog(button)
    field, _, _ = screen(FORMATTED, "RON", ())
    c.rotation.tap(field)
    _, _, cards = screen(RAW, "RON", ())
    c.step("M012 · selectare multiplă și debifare independentă")
    for label, expected in ((STYLES[0], CHOSEN[:1]), (STYLES[1], STYLES[:2]),
                            (STYLES[1], CHOSEN[:1]), (STYLES[2], CHOSEN)):
        c.rotation.tap(cards[label])
        field, button, cards = screen(FORMATTED, "RON", expected)
    c.capture("M012", HEIGHT)
    c.step("M012 · reeditare 50000, EUR și salvare")
    c.rotation.tap(field)
    field, button, _ = screen(RAW, "RON", CHOSEN)
    require(field.get("focused") == "true", "Editarea nu a reluat suma brută.")
    currency_dialog(button, "EUR")
    screen(FORMATTED, "EUR", CHOSEN)
    c.capture("M012-eur", HEIGHT)
    c.step("M012 · stil suplimentar și culori preferate")
    advanced(True)
    require(qa.api._request(owner, base + "/onboarding") == original, "Salvare înainte de confirmare.")
    resume.save_exit()
    c.controls(RESUME)
    saved = audit(owner, base, original)
    c.step("M012 · repornire, reluare din preferințe și revenire la buget")
    resume.restore_setup(RESUME)
    c.click(RESUME)
    c.screen("Ce ați rezolvat?")
    c.back()
    _, button, _ = screen(FORMATTED, "EUR", CHOSEN)
    c.capture("M012-resumed", HEIGHT)
    currency_dialog(button)
    screen(FORMATTED, "EUR", CHOSEN)
    advanced(False)
    require(audit(owner, base, original) == saved, "Reluarea a rescris configurarea.")
    w.assert_empty(owner, base)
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
        print("PASS M012 · 50.000 RON, salvare EUR, două stiluri principale, Clasic, Verde și zero cheltuieli.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M012", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        with (c.target / "audit.json").open("x", encoding="utf-8") as file:
            json.dump(c.diagnostics, file, ensure_ascii=False, indent=2)
