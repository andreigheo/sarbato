#!/usr/bin/env python3
"""M055 · redenumire, grup completat în timpul confirmării și arhivarea altui grup gol."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_search_relay import search_paths

spec = spec_from_file_location("search_household", Path(__file__).with_name("android-search-household.py"))
group = module_from_spec(spec)
spec.loader.exec_module(group)
multi, c, w, qa, require = group.multi, group.c, group.w, group.qa, group.require
TERM = "Verde"
ORIGINAL, EMPTY = TERM + "Nord", TERM + "Sud"
RENAMED = ORIGINAL + "2"
PERSON = "Mara Proba"
ARCHIVE = "Arhivează grupul"
CHANGED = "Grupul s-a schimbat"


def create(owner, base, route, payload):
    # This opener owns the runner's API session, separate from the Android sign-in.
    req = Request(qa.api._BASE + base + route, method="POST", data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                           "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(req, timeout=16) as response:
        row = json.load(response)["data"]
        require(response.status == 201 and row["workspaceId"] == base.split("/")[-1],
                "M055 — creare neconfirmată în conferința de probă.")
        return str(UUID(row["id"]))


def results(names):
    nodes = w.wait_page("Căutare", "PARTICIPANȚI", *names)
    field, = c.rotation.fields(nodes)
    texts = [n.get("text") for n in nodes]
    require(field.get("text") == TERM and sum(n.get("content-desc") == multi.CLEAR for n in nodes) == 1
            and all(texts.count(name) == int(name in names) for name in (ORIGINAL, RENAMED, EMPTY))
            and texts.count("Grup") == len(names), "M055 — termen pierdut sau grupuri diferite.")
    return nodes


def empty_group(name):
    nodes = w.wait_page(name, "Grupul nu are încă membri.", ARCHIVE)
    require(not c.rotation.fields(nodes) and not any(n.get("text") == PERSON for n in nodes),
            "M060 — alt ecran sau grup deja populat.")
    return nodes


def rename():
    nodes = empty_group(ORIGINAL)
    edit, = [n for n in nodes if n.get("content-desc") == "Editează"]
    c.rotation.tap(multi.enabled(edit))
    w.wait_page("Editează grupul", "Nume grup")
    field = c.controls("Nume grup", editor=True)
    require(field.get("text") == ORIGINAL, "M060 — alt grup în editor.")
    c.rotation.tap(field)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_2")
    require(c.controls("Nume grup", editor=True).get("text") == RENAMED, "M060 — nume nou incorect.")
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    c.click("Salvează")
    empty_group(RENAMED)
    c.back()
    return results((RENAMED, EMPTY))


def dialog(title, message, action):
    nodes = c.screen(title)
    button, = [n for n in nodes if n.get("resource-id") == "android:id/button1"]
    require(any(n.get("resource-id") == "android:id/message" and n.get("text") == message for n in nodes)
            and button.get("text", "").casefold() == action.casefold()
            and button.get("enabled") == button.get("clickable") == "true",
            "M060 — confirmare sau acțiune diferită.")
    return button


def confirmation(name):
    return dialog(ARCHIVE, name + "\nGrupul trebuie să fie în continuare gol.", "Arhivează")


def exercise(owner):
    c.step("M055 · două grupuri sintetice goale în aceeași conferință")
    require(multi.ui.display() == ("500x1055", "200", "1.0", "no", False)
            and not qa.api._request(owner, "/workspaces"), "M055 — alt profil sau cont existent.")
    c.sign_in()
    base, _ = w.prepare(owner)
    root = base[1:]
    boot = qa.api._request(owner, base + "/bootstrap")
    grants = set(boot["membership"]["capabilities"])
    require(boot["membership"]["roleTemplate"] == "couple_owner"
            and {"planning.read", "guest.read", "guest.write", "guest.archive", "rsvp.read"} <= grants
            and not multi.search(owner, base, TERM), "M055 — acces sau căutare inițială necorespunzătoare.")
    paths = search_paths(base, TERM, grants)
    target, empty = [create(owner, base, "/households", dict(name=name, side="COMMON", preferredLanguage="ro"))
                     for name in (ORIGINAL, EMPTY)]
    require(target != empty, "M055 — grupuri neizolate.")

    def read_group(key):
        data = qa.api._request(owner, base + "/households/" + key)
        require(data["id"] == key and data["workspaceId"] == boot["workspace"]["id"]
                and all(data[k] is None for k in ("city", "country", "address")), "M060 — alt grup sau adresă neașteptată.")
        return data

    def matches(expected):
        items = multi.search(owner, base, TERM)
        require(len(items) == len(expected) and all(i["type"] == "household" for i in items)
                and {i["id"]: i["title"] for i in items} == expected, "M055 — rezultate diferite în serviciu.")

    original, control = read_group(target), read_group(empty)
    require(all(g["deletedAt"] is None and not g["guests"] and g["guestsCount"] == 0 for g in (original, control)),
            "M060 — grupurile nu sunt ambele goale.")
    matches({target: ORIGINAL, empty: EMPTY})
    w.restore()
    w.enter_more()
    c.click(multi.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(multi.FIELD, TERM)
    c.click("Caută")
    c.step("M055 · redenumire și revenire la termenul inițial")
    c.rotation.tap(group.row(results((ORIGINAL, EMPTY)), ORIGINAL))
    nodes = rename()
    renamed = read_group(target)
    require(renamed == dict(original, name=RENAMED, version=original["version"] + 1, updatedAt=renamed["updatedAt"])
            and read_group(empty) == control, "M060 — alte date modificate la redenumire.")
    matches({target: RENAMED, empty: EMPTY})
    group.capture(nodes, "M055-renamed")
    c.note("renamed", idPreserved=True, termRetained=True, onlyNameChanged=True)
    c.rotation.tap(group.row(nodes, RENAMED))
    empty_group(RENAMED)
    c.click(ARCHIVE)
    confirmation(RENAMED)

    with multi._relay(c, qa) as listener:
        def read(path):
            qa.actions.exchange(listener, "GET", root + path, 200)

        def returned(names):
            for path in paths:
                qa.actions.exchange(listener, "GET", path, 200)
            nodes = results(names)
            qa.actions.quiet(listener)
            return nodes

        def open_group(nodes, name, key):
            c.rotation.tap(group.row(nodes, name))
            read("/bootstrap")
            read("/households?search=" + name)
            read("/guests?household=" + key + "&limit=100")

        c.step("M060 · adăugare din a doua sesiune cât timp confirmarea este deschisă")
        confirmation(RENAMED)
        guest = create(owner, base, "/guests", dict(firstName="Mara", lastName="Proba", householdId=target,
                                                    email=None, phone=None, preferredLanguage="ro", side="COMMON"))
        populated = read_group(target)
        person = qa.api._request(owner, base + "/guests/" + guest)
        require(populated["version"] == renamed["version"] and populated["guestsCount"] == 1
                and [g["id"] for g in populated["guests"]] == [guest] and person["id"] == guest
                and person["householdId"] == target and person["status"] == "active"
                and person["email"] is None and person["phone"] is None and not person["communication"],
                "M060 — adăugare sau versiune inițială diferită.")
        qa.actions.quiet(listener)
        c.rotation.tap(confirmation(RENAMED))
        # A non-zero guestsCount stops the archive before CSRF or DELETE.
        read("/bootstrap")
        read("/households?search=" + RENAMED)
        qa.actions.quiet(listener)
        review = dialog(CHANGED, "Nu am arhivat grupul. Verifică lista actualizată.", "Verifică")
        qa.actions.quiet(listener)
        require(read_group(target) == populated and read_group(empty) == control, "M060 — grup schimbat după refuz.")
        c.note("archive-refused", sameVersion=True, activeMembers=1, deletes=0)
        c.rotation.tap(review)
        open_group(returned((RENAMED, EMPTY)), RENAMED, target)
        nodes = w.wait_page(RENAMED, PERSON, "Confirmări · 0 din 1")
        require(not any(n.get("text") == ARCHIVE for n in nodes), "M060 — arhivare oferită pentru un grup populat.")
        group.capture(nodes, "M060-active")
        c.back()

        c.step("M060 · arhivarea celuilalt grup, rămas gol")
        open_group(returned((RENAMED, EMPTY)), EMPTY, empty)
        empty_group(EMPTY)
        require(read_group(empty) == control, "M060 — grupul de control s-a schimbat.")
        c.click(ARCHIVE)
        c.rotation.tap(confirmation(EMPTY))
        read("/bootstrap")
        read("/households?search=" + EMPTY)
        read("/guests?household=" + empty + "&limit=100")
        qa.actions.exchange(listener, "GET", "auth/csrf", 200)
        qa.actions.exchange(listener, "DELETE", root + "/households/" + empty, 200)
        group.capture(returned((RENAMED,)), "M055-after-archive")

    archived = read_group(empty)
    require(archived["deletedAt"] and archived["version"] == control["version"] + 1
            and not archived["guests"] and archived["guestsCount"] == 0
            and read_group(target) == populated and qa.api._request(owner, base + "/guests/" + guest) == person,
            "M060 — arhivare, grup păstrat sau participant diferit.")
    matches({target: RENAMED})
    w.assert_empty(owner, base)
    c.back()
    w.more()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    multi.runner.login.welcome()
    multi.runner.login.qa.no_saved_session()
    c.note("verified", activeMemberUnchanged=True, emptyGroupArchived=True, deletes=1, termRetained=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-search-group-change.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        multi.runner.run(exercise, multi.HEIGHT)
        print("PASS M055 · redenumire, participant păstrat și arhivare doar pentru grupul gol.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
