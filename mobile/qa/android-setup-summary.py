#!/usr/bin/env python3
"""M014 · inspect all four editors of a private draft. Do not generate or complete."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("preferences", Path(__file__).with_name("android-setup-preferences.py"))
prefs = module_from_spec(spec)
spec.loader.exec_module(prefs)
runner, resume, c, w, qa, require = prefs.runner, prefs.resume, prefs.c, prefs.w, prefs.qa, prefs.require
HEIGHT = 1055
TITLE, DATE = "Ana & Mihai", "2027-09-12"
WHEN = "12 septembrie 2027"
ROWS = (("Numele și data", WHEN),
        ("Locul și invitații", "Brașov · 86 de persoane"),
        ("Bugetul și stilul", "50.000 lei · Grădină"),
        ("Progres și preferințe", "Rezumat săptămânal"))
GENERATE = "Generează planul"


def prepare(owner, *, draft_author=None, steps=4):
    require(steps in (1, 2, 4), "Număr incorect de pași.")
    require(qa.api._request(owner, "/workspaces") == [], "Cont inițial diferit.")

    def write(path, data, version=None, *, author=owner):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(author)}
        if version is None:
            headers["Idempotency-Key"] = str(uuid4())
        else:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + path, method="POST" if version is None else "PATCH",
                      headers=headers, data=json.dumps(data).encode())
        with author.open(req, timeout=16) as response:
            require(response.status in (200, 201), "Pregătire API eșuată.")
            return json.load(response)["data"]

    # Keep the random title on the workspace for recovery, use the reference title only in its draft.
    event = write("/workspaces", dict(title=c.TITLE, eventType="wedding", partnerOneName="Ana",
                                     partnerTwoName="Mihai", eventDate=DATE, timezone="Europe/Bucharest"))
    base = "/workspaces/" + str(UUID(event["id"]))
    require(event["title"] == c.TITLE and event["eventType"] == "wedding" and event["role"] == "couple_owner",
            "Eveniment neașteptat.")
    if re.fullmatch(r"/tmp/sarbato-registration-[A-Za-z0-9]{6}/[a-z0-9-]+", str(c.target)):
        with c.target.with_suffix(".event").open("x", encoding="utf-8") as marker:
            marker.write(c.TITLE + "\n")
    route = base + "/onboarding"
    author = draft_author(base) if draft_author else owner
    draft = qa.api._request(author, route)
    data = {key: {"confirmed": True} for key in (*prefs.FIRST, "existingProgress", "planningPreferences")}
    data["couple"].update(title=TITLE, eventType="wedding", partnerOne="Ana", partnerTwo="Mihai")
    data["dateEvents"].update(civil=False, religious=False, reception=True, flexibleDate=False,
                              date=DATE, extraEvents=[])
    data["location"].update(country="România", city="Brașov", venueSelected=False)
    data["guests"].update(guestCount="86")
    data["budget"].update(currency="RON", budget="50000")
    data["style"].update(styles=["garden"])
    data["existingProgress"].update(guestlist=True, guestList=True)
    data["planningPreferences"].update(notifFreq="saptamanal", aiLevel="minimal", concern="buget")
    if steps < 4:
        data = {key: data[key] for key in prefs.FIRST[:steps * 2]}
        data["couple"]["title"] = c.TITLE
    data["currentStep"] = min(8, steps * 2 + 1)
    saved = write(route, data, draft["version"], author=author)
    require(saved["workspaceId"] == event["id"] and saved["status"] == "draft" and not saved["completedAt"]
            and all(saved[k] == v for k, v in data.items()), "Pregătire incompletă a schiței.")
    return base, saved


def audit(owner, base, saved):
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + event["id"] and event["title"] == c.TITLE and event["eventDate"] == DATE,
            "Spațiu diferit după consultare.")
    require(qa.api._request(owner, base + "/onboarding") == saved, "Schița s-a modificat la consultare.")
    for path in ("/guests", "/tasks", "/expenses", "/plan-proposals"):
        require(qa.api._request(owner, base + path)["items"] == [], "Date operaționale neașteptate.")
    require(qa.api._request(owner, base + "/budget")["plan"] is None, "A fost creat un buget real.")
    w.assert_empty(owner, base)
    c.note("verified", version=saved["version"], confirmed=sum(saved[k].get("confirmed") is True for k in (*prefs.FIRST, "existingProgress", "planningPreferences")), proposals=0, guests=0)


def summary():
    nodes = c.screen(prefs.SUMMARY)
    require(TITLE in {n.get("text") for n in nodes} and not any(
        n.get("checked") == "true" and n.get("class") == "android.widget.CheckBox" for n in nodes),
        "Titlu diferit sau consimțământ preselectat.")
    rows = []
    previous_bottom = 0
    for name, description in ROWS:
        # Match the containing card and both its text children before any tap.
        matches = []
        for n in nodes:
            if n.get("clickable") != "true" or n.get("enabled") != "true":
                continue
            texts = [child.get("text") for child in n.iter("node") if child.get("text")]
            if texts == [name, description]:
                matches.append(n)
        require(len(matches) == 1, "Rândul nu conține perechea așteptată · " + name)
        row = matches[0]
        x, y, right, bottom = map(int, re.findall(r"-?\d+", row.get("bounds", "")))
        require(0 <= x < right <= 500 and previous_bottom <= y < bottom <= HEIGHT
                and min(right - x, bottom - y) >= 60 and row.get("focusable") == "true",
                "Rând decupat, suprapus sau inaccesibil.")
        previous_bottom = bottom
        rows.append(row)
    return rows


def reopen():
    resume.restore_setup(prefs.VERIFY)
    # The home title can also read "Verifică detaliile". Only use the actual resume button.
    button, _ = c.intents.wait_for(c.local, "Button", prefs.VERIFY, timeout=15)
    require(button.get("clickable") == "true", "Reluare indisponibilă.")
    c.rotation.tap(button)
    return summary()


def inspect_editor(index):
    heading = prefs.PAGE if index == 4 else ROWS[index - 1][0]
    nodes = c.screen(heading)
    labels = {n.get("text") for n in nodes}
    require({"Nuntă", f"Pasul {index} din 4"} <= labels, "Pas greșit în editor.")
    values = [n.get("text", "") for n in c.rotation.fields(nodes)]
    if index == 1:
        require(values[:3] == ["Ana", "Mihai", TITLE] and WHEN in labels, "Parteneri, dată sau titlu diferite.")
    elif index == 2:
        require(values == ["România", "Brașov", "86"] and "Avem deja locația" in labels,
                "Locație sau estimare diferită.")
    elif index == 3:
        checks = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
        require(values == ["50.000"] and "RON" in labels and len(checks) == 4
                and [n.get("text") for n in checks if n.get("checked") == "true"] == ["Grădină"],
                "Buget sau stil diferit.")
    else:
        prefs.page(True)
    c.capture(f"M014-edit-{index}", HEIGHT)
    if index % 2:
        back, = [n for n in nodes if n.get("class") == "android.widget.ImageButton"
                 and n.get("content-desc") == "Înapoi" and n.get("clickable") == "true"]
        c.rotation.tap(back)
    else:
        c.back()


def exercise(owner):
    c.step("M014 · schiță privată cu opt secțiuni confirmate")
    c.sign_in()
    base, saved = prepare(owner)
    audit(owner, base, saved)
    rows = reopen()
    c.capture("M014", HEIGHT)
    for index, (name, _) in enumerate(ROWS, start=1):
        c.step("M014 · editare fără modificări · " + name)
        c.rotation.tap(rows[index - 1])
        inspect_editor(index)
        rows = summary()
        require(qa.api._request(owner, base + "/onboarding") == saved, "Editarea a salvat fără confirmare.")
        c.note("unchanged", step=index)
    c.step("M014 · repornire și recitire fără generare")
    reopen()
    c.capture("M014-resumed", HEIGHT)
    generate = c.controls(GENERATE)
    require(generate.get("class") == "android.widget.Button" and generate.get("clickable") == "true",
            "Acțiunea de generare nu este disponibilă.")
    audit(owner, base, saved)
    resume.restore_setup(prefs.VERIFY)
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
        print("PASS M014 · opt secțiuni, patru editări, repornire și schiță nemodificată, fără generare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M014", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        with (c.target / "audit.json").open("x", encoding="utf-8") as file:
            json.dump(c.diagnostics, file, ensure_ascii=False, indent=2)
