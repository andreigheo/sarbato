#!/usr/bin/env python3
"""Android G08 group creation, in-memory recovery and independent NestJS readback."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
EXTENDED = sys.argv[2:] == ["extended"]
RACE = sys.argv[2:] == ["race"]
HEIGHT = 1056 if EXTENDED or RACE else 1055
CHILD = "Matei Stan"
CATEGORY = "Junior"
REVISED = "JuniorRevizuit"
DESTINATION = "EchipaJuniorilor"
INVALID = "ioana"
EMAIL = "ioana@qa.test"
FIELDS = {
    "Nume grup": c.GROUP,
    "Prenume · 1": "Ioana", "Nume · 1": "Pop",
    "Prenume · 2": "Matei", "Nume · 2": "Stan",
    "Email de contact": INVALID,
}


def capture(label):
    c.capture(label, HEIGHT)


def unsaved(owner, base):
    guests = qa.api._request(owner, base + "/guests")
    require(not guests["items"] and guests["summary"]["totalGuests"] == 0
            and guests["summary"]["totalHouseholds"] == 0
            and not qa.api._request(owner, base + "/households")["items"],
            "Au apărut date înainte de confirmarea formularului.")


def readback(owner, base, *, edited=False, moved=False, empty_target=False, category=CATEGORY):
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + event["id"] and event["eventType"] == "conference"
            and event["title"] == c.TITLE, "Alt eveniment la recitire.")
    guests = qa.api._request(owner, base + "/guests")
    summary = guests["summary"]
    groups = qa.api._request(owner, base + "/households")["items"]
    expected = {c.GROUP, DESTINATION} if moved or empty_target else {c.GROUP}
    require(summary["totalGuests"] == len(guests["items"]) == 2
            and summary["totalHouseholds"] == len(groups) == len(expected)
            and {row["name"] for row in groups} == expected
            and summary["people"] == {"adults": 1, "children": 1, "plusOnes": 0},
            "Numărul sau tipul persoanelor și grupurilor diferă.")
    members = {}
    for row in guests["items"]:
        key = str(UUID(row["id"]))
        person = qa.api._request(owner, base + "/guests/" + key)
        name = person["firstName"] + " " + person["lastName"]
        require(person["id"] == key and person["workspaceId"] == event["id"]
                and person["householdId"] == row["householdId"] and person["status"] == "active"
                and person["communication"] == [], "Identitate, stare sau istoric de comunicare neașteptat.")
        members[name] = person
    require(set(members) == {c.PERSON, CHILD}, "Membri lipsă sau duplicați.")
    adult, child = members[c.PERSON], members[CHILD]
    require(not adult["isChild"] and adult["email"] == EMAIL and not adult["category"]
            and child["isChild"] and not child["email"] and child["category"] == (category if edited else None),
            "Tip, categorie sau email greșit la recitire.")
    versions = {}
    for group in groups:
        group_id = str(UUID(group["id"]))
        detail = qa.api._request(owner, base + "/households/" + group_id)
        name = group["name"]
        selected = ([adult] if moved else [adult, child]) if name == c.GROUP else ([child] if moved else [])
        require(detail["id"] == group_id and detail["workspaceId"] == event["id"] and detail["name"] == name
                and detail["guestsCount"] == group["guestsCount"] == len(detail["guests"]) == len(selected)
                and {p["id"] for p in detail["guests"]} == {p["id"] for p in selected}
                and all(p["householdId"] == group_id and p["householdName"] == name for p in selected),
                "Asociere incorectă între grup și membri.")
        versions[name] = (group_id, detail["version"])
    w.assert_empty(owner, base)
    return versions, adult, child


def move_conflict(owner, base, edited):
    source, adult, child = edited
    c.step("M191 · destinație existentă și confirmarea mutării copilului")
    request = Request(qa.api._BASE + base + "/households", method="POST",
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)},
                      data=json.dumps(dict(name=DESTINATION, preferredLanguage="ro", side="COMMON")).encode())
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "Crearea destinației nu a fost confirmată.")
        target = json.load(response)["data"]
    groups = {**source, DESTINATION: (str(UUID(target["id"])), target["version"])}
    require(readback(owner, base, edited=True, empty_target=True) == (groups, adult, child),
            "Crearea destinației a schimbat o persoană sau grupul inițial.")
    c.click("Mută în grup")
    nodes = w.wait_page("Mută în grup", "Persoane selectate · 1", DESTINATION, "Mută")
    current, = [n for n in nodes if n.get("text") == c.GROUP + " · Grup actual"]
    require(current.get("enabled") == "false" and current.get("checked") == "false",
            "Grupul actual este selectabil.")
    c.click(DESTINATION)
    selected = c.controls(DESTINATION)
    require(selected.get("class") == "android.widget.RadioButton" and selected.get("checked") == "true",
            "Destinația nu este selectată.")
    capture("M191")
    c.click("Mută")
    nodes = c.screen("Anulează", "Button")
    require(any("Persoane selectate · 1" in n.get("text", "") and "Destinație · " + DESTINATION in n.get("text", "")
                for n in nodes), "Destinația sau numărul de persoane diferă la confirmare.")
    capture("M191-confirm")
    c.step("M191 · schimbare concurentă de categorie în timpul dialogului")
    path = base + "/guests/" + str(UUID(child["id"]))
    require(qa.api._request(owner, path) == child, "Persoana selectată a fost modificată prematur.")
    request = Request(qa.api._BASE + path, method="PATCH", data=json.dumps({"category": REVISED}).encode(),
                      headers={"Content-Type": "application/json", "If-Match": str(child["version"]),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "Modificarea concurentă nu a fost confirmată.")
        result = json.load(response)["data"]
    expected = dict(child, category=REVISED, version=child["version"] + 1, updatedAt=result["updatedAt"])
    require(result["id"] == child["id"] and qa.api._request(owner, path) == expected,
            "Modificarea nu s-a limitat la categoria copilului.")

    def unchanged():
        require(readback(owner, base, edited=True, empty_target=True, category=REVISED) == (groups, adult, expected),
                "Mutare neautorizată, modificare pierdută sau alt membru afectat.")

    c.dialog_button("Mută")
    c.screen("Selecția s-a schimbat")
    capture("M191-conflict")
    unchanged()
    c.dialog_button("Revino la listă")
    c.screen("Persoane", "Button")
    c.inspect_controls(("2 persoane", c.PERSON, CHILD))
    c.click(CHILD)
    w.wait_page(CHILD, c.GROUP, "Copil", REVISED)
    capture("M190-reloaded")
    c.back()
    w.wait_page(c.GROUP, c.PERSON, CHILD)
    unchanged()
    c.note("move-conflict", changedGuests=1, unchangedAdults=1, movedGuests=0, destinationSize=0)


def edit_and_move(owner, base, saved):
    initial_groups, adult, child = saved
    c.step("M190 · schimbare categorie doar pentru copil")
    c.fill("Categorie", CATEGORY)
    capture("M190-category")
    c.click("Salvează")
    w.wait_page(CHILD, c.GROUP, "Copil", CATEGORY)
    edited = readback(owner, base, edited=True)
    require(edited[0] == initial_groups and edited[1] == adult and edited[2]["id"] == child["id"]
            and edited[2]["version"] == child["version"] + 1,
            "Editarea categoriei a schimbat și altă persoană, grupul sau mai multe versiuni.")
    if RACE:
        return move_conflict(owner, base, edited)
    c.step("M191 · destinația curentă dezactivată și selecție individuală")
    c.click("Mută în grup")
    nodes = w.wait_page("Mută în grup", "Persoane selectate · 1", "Grup nou")
    current, = [node for node in nodes if node.get("text") == c.GROUP + " · Grup actual"]
    require(current.get("class") == "android.widget.RadioButton" and current.get("enabled") == "false"
            and current.get("checked") == "false", "Grupul curent poate fi selectat.")
    capture("M191")
    c.click("Grup nou")
    w.wait_page("Grup nou", "Nume grup", "Creează grupul")
    c.fill("Nume grup", DESTINATION)

    def confirm():
        c.click("Creează grupul")
        nodes = c.screen("Creezi grupul și muți persoanele?")
        require(any(node.get("text", "").startswith(DESTINATION + " · Persoane selectate · 1")
                    and "grupul poate rămâne gol" in node.get("text", "") for node in nodes),
                "Confirmarea nu identifică destinația, selecția și riscul creării unui grup gol.")

    confirm()
    capture("M191-confirm")
    require(readback(owner, base, edited=True) == edited, "A apărut o scriere înainte de acord.")
    c.dialog_button("Anulează")
    w.wait_page("Grup nou", "Nume grup", "Creează grupul")
    require(c.controls("Nume grup", editor=True).get("text") == DESTINATION
            and readback(owner, base, edited=True) == edited, "Anularea a creat un grup sau a schimbat datele.")
    c.note("move-cancelled", newGroups=0, movedGuests=0)
    confirm()
    c.dialog_button("Creează și mută")
    nodes = w.wait_page(DESTINATION, CHILD)
    require(not any(n.get("text") == c.PERSON for n in nodes), "Adult afișat în grupul nou.")
    capture("M191-moved")
    moved = readback(owner, base, edited=True, moved=True)
    groups, unchanged, transferred = moved
    expected_child = dict(edited[2], householdId=groups[DESTINATION][0], householdName=DESTINATION,
                          version=edited[2]["version"] + 1, updatedAt=transferred["updatedAt"])
    require(groups[c.GROUP][0] == initial_groups[c.GROUP][0] != groups[DESTINATION][0]
            and unchanged == adult and transferred == expected_child,
            "Mutarea nu s-a limitat la copilul selectat.")
    c.step("M190–191 · recitire în ambele grupuri după repornire")
    w.restore()
    c.click("Participanți")
    c.screen("Persoane", "Button")
    c.click(CHILD)
    w.wait_page(CHILD, DESTINATION, "Copil", CATEGORY)
    capture("M191-restored")
    c.controls("Nu există comunicări.")
    c.back()
    w.wait_page(DESTINATION, CHILD)
    c.back()
    c.screen("Persoane", "Button")
    c.click(c.PERSON)
    w.wait_page(c.PERSON, c.GROUP, "Adult")
    require(readback(owner, base, edited=True, moved=True) == moved, "Mutarea nu a persistat la repornire.")
    c.note("move-verified", households=2, changedGuests=1, unchangedAdults=1)
    c.back()
    w.wait_page(c.GROUP, c.PERSON)


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"guest.read", "guest.write", "guest.read_pii"} <= grants, "Rol greșit.")
    unsaved(owner, base)
    w.restore()
    c.step("M112 · listă goală la conferință")
    c.click("Participanți")
    c.screen("Cine participă?")
    capture("M112")
    c.click("Adaugă primul participant")
    c.screen("Adaugă participanți")
    c.step("M059 · grup cu adult, copil și email invalid")
    c.click("Grup")
    for label, value in FIELDS.items():
        if label != "Nume · 2":
            c.fill(label, value)
    c.click("Copil · 2")
    # Leave focus away from the contact field to observe editError's requestFocus.
    c.fill("Nume · 2", FIELDS["Nume · 2"])
    c.click("Adaugă în listă")
    nodes = c.local.snapshot()
    require(any(n.get("package") == c.local.PKG and
                (n.get("text") == "Introdu o adresă de email validă." or
                 (n.get("class") == "android.widget.EditText" and n.get("focused") == "true"
                  and n.get("text") == INVALID)) for n in nodes), "Lipsește validarea emailului.")
    capture("invalid-email")
    unsaved(owner, base)
    c.step("revenire din fundal fără trimitere")
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    sleep(2)
    unsaved(owner, base)
    c.local.shell("am", "start", "-W", "-a", "android.intent.action.MAIN",
                  "-c", "android.intent.category.LAUNCHER", "-f", "0x10200000",
                  "-n", c.local.PKG + "/ro.sarbato.mobile.LaunchActivity")
    c.screen("Adaugă participanți")
    require(c.controls("Grup").get("selected") == "true", "Formularul nu mai este în modul grup.")
    capture("M059")
    for label, value in FIELDS.items():
        require(c.controls(label, editor=True).get("text") == value, "Câmp nerecuperat · " + label)
        if label in ("Nume · 1", "Nume · 2"):
            require(c.controls("Copil · " + label[-1]).get("checked") == ("true" if label.endswith("2") else "false"),
                    "Tipul unui membru nu a fost recuperat.")
    capture("restored-form")
    unsaved(owner, base)
    c.step("M060 · corectare și salvare o singură dată")
    c.rotation.tap(c.controls("Email de contact", editor=True))
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(INVALID)))
    c.fill("Email de contact", EMAIL)
    c.click("Adaugă în listă")
    w.wait_page(c.GROUP, c.PERSON, CHILD)
    capture("M060")
    saved = readback(owner, base)
    c.step("M058 · listă persistentă după repornire")
    w.restore()
    c.click("Participanți")
    nodes = c.screen("Persoane", "Button")
    require(any(n.get("class") == "android.widget.Button" and n.get("clickable") == "true" and
                n.get("enabled") == "true" and n.get("content-desc") == "Adaugă persoană sau grup"
                for n in nodes), "Lipsește butonul accesibil pentru adăugare.")
    c.controls("2 persoane")
    c.controls(c.PERSON)
    c.controls(CHILD)
    capture("M058")
    c.step("M190 · tipul și numele copilului în editor")
    c.click(CHILD)
    w.wait_page(CHILD, c.GROUP, "Copil", "Editează persoana")
    c.click("Editează persoana")
    w.wait_page("Editează persoana", "Prenume", "Nume")
    capture("M190")
    require(c.controls("Prenume", editor=True).get("text") == "Matei"
            and c.controls("Nume", editor=True).get("text") == "Stan"
            and c.controls("Copil").get("selected") == "true"
            and not c.controls("Email", editor=True).get("text"), "Date greșite în editorul copilului.")
    if EXTENDED or RACE:
        edit_and_move(owner, base, saved)
    else:
        c.back()
        w.wait_page(CHILD, c.GROUP, "Copil")
        c.back()
        w.wait_page(c.GROUP, c.PERSON, CHILD)
        c.step("recitire independentă după repornire și închiderea editorului fără salvare")
        require(readback(owner, base) == saved, "Grupul sau membrii au fost rescriși.")
    c.back()
    c.screen("Persoane", "Button")
    c.back()
    w.home()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["extended"], ["race"]):
        sys.exit("android-people-flow.py DIRECTOR [extended|race]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        if EXTENDED:
            print("PASS M190–191 · categorie, anulare, mutarea copilului, adult neschimbat și repornire.")
        if RACE:
            print("PASS M190–191 · mutare refuzată, schimbare păstrată și adult nemodificat.")
        print("PASS grup, validare email, recuperare, adult și copil după repornire, zero invitații.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL grup", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
