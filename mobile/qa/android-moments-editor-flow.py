#!/usr/bin/env python3
"""Private M137/M139/M140. Run with a new output directory and optionally extended."""
from datetime import date, datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
from zoneinfo import ZoneInfo
import json
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("moments_model", Path(__file__).with_name("android-model-flow.py"))
model = module_from_spec(spec)
spec.loader.exec_module(model)
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
HEIGHT = 1056 if sys.argv[2:] == ["extended"] else 1055
TIMER, PROGRAM = "Deschidere", "AgendaForum"
FIRST = ("Receptie", "09:15", "Foaier")
LAST = ("Atelier", "10:45", "SalaVerde")


def capture(name):
    c.capture(name, HEIGHT)
    c.note("capture", name=name)


def editor(nodes, label):
    visible = c.visible_control(nodes, label, editor=True)
    return visible if visible is not None else c.controls(label, editor=True)


def calendar_input(label, value, previous="", nodes=()):
    # The login helper accepts only alphanumeric text. Restrict punctuation to the two calendar formats.
    require(re.fullmatch(r"[0-9]{2}:[0-9]{2}|[0-9]{4}-[0-9]{2}-[0-9]{2}", value), "Format de test invalid.")
    node = editor(nodes, label)
    require(node.get("text", "") == previous, "Valoare inițială diferită la " + label)
    c.rotation.tap(node)
    sleep(.25)
    if previous:
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(previous)))
    c.local.shell("input", "text", value)
    sleep(.3)
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    nodes = c.rotation.snapshot()
    require(editor(nodes, label).get("text") == value, "Dată sau oră introdusă incorect.")


def add_section(label):
    c.click("Adaugă o secțiune")
    nodes = c.screen("Adaugă o secțiune")
    c.rotation.tap(c.inspect_controls((label,), nodes)[label])
    nodes = c.screen(label)
    require(editor(nodes, "Numele secțiunii").get("text") == label, "Secțiune greșită.")
    if label == "Numărătoare" and c.visible_control(nodes, "Numele secțiunii", editor=True) is None:
        # The title and clock are above the section metadata. Return directly
        # instead of scanning to the footer and then reversing the scroll.
        c.local.shell("input", "swipe", "482", "160", "482", "910", "550")
        sleep(.45)


def add_moment(name, hour, place):
    c.click("Adaugă moment")
    c.fill("Titlu", name)
    calendar_input("Ora", hour)
    c.fill("Locație", place)
    c.click("Gata")
    nodes = c.screen("Program")
    c.inspect_controls((hour + " · " + place,), nodes)


def read_moment(expected):
    nodes = c.screen("Editează momentul")
    for label, value in zip(("Titlu", "Ora", "Locație"), expected, strict=True):
        field = c.visible_control(nodes, label, editor=True)
        if field is None:
            nodes = []
            field = c.controls(label, editor=True)
        require(field.get("text") == value, "Moment diferit în editor.")
    return nodes


def reorder():
    # Exercise both accessible actions and the real vertical grip. Resolve
    # both coordinates in the same viewport, never across scrolls.
    c.click("Mută mai sus · " + FIRST[0])
    c.controls("Mută mai jos · " + FIRST[0])
    nodes = c.rotation.snapshot()

    def handle(title):
        grip, = [node for node in nodes if node.get("content-desc") == "Reordonează · " + title]
        x, y, right, bottom = map(int, re.findall(r"-?\d+", grip.get("bounds")))
        require(grip.get("enabled") == grip.get("clickable") == "true" and min(right-x, bottom-y) >= 60
                and 0 <= x < right <= 500 and 36 <= y < bottom <= HEIGHT - 50, "Mâner inaccesibil.")
        return (x + right)//2, (y + bottom)//2

    capture("M139-before-drag")
    top, bottom = handle(FIRST[0]), handle(LAST[0])
    require(top[1] < bottom[1], "Prima mutare nu a schimbat ordinea.")
    c.local.shell("input", "swipe", *(str(n) for n in (*bottom, *top)), "750")
    nodes = c.screen("Program")
    down = "Mută mai jos · " + LAST[0]
    c.rotation.tap(c.inspect_controls(("Mută mai sus · " + FIRST[0], down), nodes)[down])
    nodes = c.screen("Program")
    detail = "10:30 · " + LAST[2]
    controls = c.inspect_controls(("Mută mai jos · " + FIRST[0], LAST[0], detail), nodes)
    capture("M139")
    c.rotation.tap(controls[detail])


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require({"invitation.read", "invitation.write", "invitation.manage_recipients", "rsvp.read"} <= grants,
            "Drepturi incomplete.")
    w.assert_empty(owner, base)

    def workspace():
        row = qa.api._request(owner, base + "/bootstrap")["workspace"]
        require(base == "/workspaces/" + row["id"], "Alt eveniment.")
        return row["eventDate"], row["timezone"]

    event_day, zone = workspace()
    day = (date.fromisoformat(event_day) + timedelta(days=3)).isoformat()
    target = datetime.fromisoformat(day + "T09:00").replace(tzinfo=ZoneInfo(zone))

    def verify():
        site = model.draft(owner, base, 1)
        draft = site["draft"]
        history, = qa.api._request(owner, base + model.SITE + "/versions")["items"]
        require(history["isCurrentDraft"] and not history["isPublished"] and history["publishedAt"] is None
                and all(history[k] == draft[k] for k in ("id", "document", "settings", "contentHash"))
                and site["publishedAt"] is None and draft["publishedAt"] is None
                and draft["settings"]["template"] == "nocturne", "Versiune sau model neașteptat.")
        rows = draft["document"]["sections"]
        require([v["type"] for v in rows] == ["hero", "countdown", "schedule"]
                and len({v["id"] for v in rows}) == 3 and all(v["visible"] is True for v in rows)
                and rows[0]["content"]["names"] == c.TITLE and rows[0]["content"]["date"] == event_day,
                "S-a modificat coperta sau ordinea secțiunilor.")
        timer, program = rows[1]["content"], rows[2]["content"]
        saved = datetime.fromisoformat(timer["date"].replace("Z", "+00:00"))
        require(timer["title"] == TIMER and timer["showHours"] is False and timer["timezone"] == zone
                and saved == target and saved.utcoffset() == target.utcoffset(),
                "Data, ora sau fusul numărătorii diferă.")
        require(program["title"] == PROGRAM and program["items"] == [
            dict(title=name, time=hour, detail=place, timezone=zone) for name, hour, place in (FIRST, LAST)
        ], "Ora, ordinea sau locația momentelor diferă.")
        require(workspace() == (event_day, zone) and not qa.api._request(owner, base + "/invitation-recipients")["items"]
                and not qa.api._request(owner, base + "/campaigns")["items"]
                and qa.api._request(owner, base + "/rsvp-form") is None, "Eveniment modificat sau distribuire neașteptată.")
        c.note("private-draft", moments=2, version=1, zone=zone)
        return site

    model.enter_studio()
    model.catalog("Nocturne", "nocturne")
    c.click("Folosește acest model")
    c.screen("Modificări nesalvate")
    c.step("M137 · dată distinctă de eveniment și ora locală")
    add_section("Numărătoare")
    c.fill("Titlu", TIMER)
    calendar_input("Data", day, event_day)
    calendar_input("Ora", "09:00")
    c.click("Arată orele")
    require(c.controls("Arată orele").get("checked") == "false", "Comutatorul nu s-a dezactivat.")
    capture("M137")
    c.click("Gata")
    c.screen("Modificări nesalvate")

    c.step("M139 · două momente în ordine explicită")
    add_section("Program")
    c.fill("Titlu", PROGRAM)
    add_moment(LAST[0], "10:30", LAST[2])
    add_moment(*FIRST)
    reorder()
    c.step("M140 · modificarea orei și anularea eliminării")
    nodes = read_moment((LAST[0], "10:30", LAST[2]))
    calendar_input("Ora", LAST[1], "10:30", nodes)
    capture("M140")
    c.click("Elimină momentul")
    c.screen("Elimini momentul?")
    c.dialog_button("Anulează")
    c.click("Gata")
    nodes = c.screen("Program")
    c.rotation.tap(c.inspect_controls((LAST[1] + " · " + LAST[2], "Gata"), nodes)["Gata"])
    c.screen("Modificări nesalvate")
    w.assert_empty(owner, base)
    c.step("salvare privată și verificarea versiunii la server")
    c.click("Salvează schița")
    c.screen("Schiță salvată")
    saved = verify()

    c.step("repornire și recitire în editor")
    model.enter_studio()
    c.screen("Schiță salvată")
    c.click("Numărătoare")
    nodes = c.screen("Numărătoare")
    require(editor(nodes, "Data").get("text") == day and editor(nodes, "Ora").get("text") == "09:00"
            and c.inspect_controls(("Arată orele",), nodes)["Arată orele"].get("checked") == "false",
            "Numărătoare diferită după repornire.")
    capture("M137-restored")
    c.back()
    c.screen("Schiță salvată")
    c.click("Program")
    nodes = c.screen("Program")
    detail = LAST[1] + " · " + LAST[2]
    c.rotation.tap(c.inspect_controls(("Mută mai jos · " + FIRST[0], LAST[0], detail), nodes)[detail])
    read_moment(LAST)
    capture("M140-restored")
    c.back()
    c.screen("Program")
    c.back()
    c.screen("Schiță salvată")
    c.click("Previzualizează")
    nodes = c.screen("Previzualizare")
    c.inspect_controls((TIMER, PROGRAM, FIRST[1], FIRST[0], FIRST[2], LAST[1], LAST[0], LAST[2]), nodes)
    capture("M139-preview")
    require(verify() == saved, "Repornirea sau previzualizarea a modificat schița.")
    c.back()
    c.screen("Schiță salvată")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["extended"]):
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS numărătoare, program, momente, anulare, repornire și recitire privată.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL momente", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
