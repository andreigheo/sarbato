#!/usr/bin/env python3
"""M055 → M053 · restore an unsaved title, then detect a concurrent owner edit on the second HOME."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import select
import signal
import sys
import traceback
from urllib.request import Request
from xml.etree import ElementTree

sys.dont_write_bytecode = True
from android_resume_inflight import _relay
from android_search_relay import search_paths

spec = spec_from_file_location("update", Path(__file__).with_name("android-search-task-update.py"))
update = module_from_spec(spec)
spec.loader.exec_module(update)
s, c, w, qa, require = update.s, update.c, update.w, update.qa, update.require
LOCAL = update.RENAMED
REMOTE = "Revizuiește bugetul " + s.TERM
EDITOR, CONFLICT, VERIFY = "Editează sarcina", "Sarcina s-a schimbat", "Verifică sarcina"
NOTICE = "Modificările tale nu au fost trimise. Poți copia textul înainte de a deschide versiunea actuală."


def owner_edit(owner, route, original):
    require(qa.api._request(owner, route) == original and route.endswith("/tasks/" + original["id"])
            and original["title"] == s.TASK and original["description"] == s.NOTE,
            "M053 — sarcina a fost deja modificată.")
    headers = {"Content-Type": "application/json", "If-Match": str(original["version"]),
               "X-CSRF-Token": qa.workspace.csrf(owner)}
    request = Request(qa.api._BASE + route, method="PATCH", headers=headers,
                      data=json.dumps({"title": REMOTE}).encode())
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "M053 — modificarea proprietarului nu a fost confirmată.")
        changed = json.load(response)["data"]
    require(changed == dict(original, title=REMOTE, version=original["version"] + 1,
                            updatedAt=changed["updatedAt"]) and qa.api._request(owner, route) == changed,
            "M053 — modificare concurentă diferită de cea așteptată.")
    c.note("owner-update", version=changed["version"], titleOnly=True)
    return changed


def read(listener, *paths):
    # Forward only these authenticated GETs. In particular there is no CSRF request or Android PATCH.
    for path in paths:
        qa.actions.exchange(listener, "GET", path, 200)


def resume(listener, identity, root, route, options):
    s.draft.resume(identity)
    # The account and then the plan independently check workspace membership.
    for path in ("workspaces", "me", root + "/bootstrap", root + "/bootstrap", route, *options):
        require(select.select([listener], [], [], 12)[0], "M053 — recitire lipsă la reluare.")
        nodes = c.rotation.snapshot()
        require(nodes and not c.rotation.fields(nodes)
                and not any(value in n.get(key, "") for n in nodes for key in ("text", "content-desc", "hint")
                            for value in (s.TASK, s.NOTE, REMOTE, "Salvează modificările")),
                "M053 — câmp sau conținut vizibil înainte de recitirea versiunii.")
        read(listener, path)
    require(c.rotation.activity() == identity, "M053 — altă instanță după reluare.")


def editor_title(title):
    nodes = w.wait_page(EDITOR, "Titlu")
    field = c.visible_control(nodes, "Titlu", editor=True)
    require(field is not None and field.get("text") == title and field.get("enabled") == "true",
            "M053 — titlu diferit în editor.")
    return field


def conflict():
    nodes = w.wait_page(CONFLICT, NOTICE, LOCAL, s.NOTE, VERIFY)
    require(not c.rotation.fields(nodes) and not any(n.get("text") in (s.TASK, REMOTE, "Salvează modificările")
            for n in nodes), "M053 — formular vechi sau versiuni amestecate.")
    # Verify an actual Android selection, without executing Copy or reading
    # the clipboard. Accessibility flags alone do not prove this interaction.
    for key, value in (("title", LOCAL), ("notes", s.NOTE)):
        text, = [n for n in nodes if n.get("text") == value]
        c.note("selection-flags", field=key, focusable=text.get("focusable"),
               longClickable=text.get("long-clickable"), enabled=text.get("enabled"), widget=text.get("class"))
        require(text.get("class") == "android.widget.TextView" and text.get("enabled") == "true",
                "M053 — textul nesalvat este indisponibil.")
        x, y, right, bottom = map(int, re.findall(r"-?\d+", text.get("bounds")))
        require(0 <= x < x+24 < right <= 500 and 0 <= y < bottom <= s.HEIGHT-30,
                "M053 — textul de recuperat este în afara ecranului.")
        point = (str(x + 24), str((y+bottom)//2))
        c.local.shell("input", "swipe", *point, *point, "900")
        for _ in range(3):
            raw = c.local.adb("exec-out", "uiautomator dump --windows /dev/stdout | cat")
            xml = re.search(rb"<displays\b.*?</displays>", raw, re.S)
            require(xml, "M053 — nu se poate inspecta selecția.")
            if any(row.get("package") in (c.local.PKG, "android") and row.get("enabled") == "true"
                   and any(row.get(k, "").casefold() in ("copiază", "copy") for k in ("text","content-desc"))
                   for row in ElementTree.fromstring(xml[0]).iter("node")):
                break
        else:
            raise c.rotation.Failure("M053 — meniul de copiere lipsește.")
        c.note("selection", field=key, copyAvailable=True, copyPressed=False)
        c.back()
        nodes = w.wait_page(CONFLICT, NOTICE, LOCAL, s.NOTE, VERIFY)
    button, = [n for n in nodes if n.get("class") == "android.widget.Button"]
    require(button.get("text") == VERIFY, "M053 — comandă neașteptată în conflict.")
    return s.enabled(button)


def exercise(owner):
    c.step("M055 · deschiderea sarcinii sintetice din căutare")
    c.sign_in()
    base, expected, routes, _, grants = s.fixture_with_grants(owner)
    original, *others = s.audit(owner, base, expected, routes)
    root = base[1:]
    route = root + routes[0]
    require(original["id"] == expected["task"][0] and original["title"] == s.TASK,
            "M055 — sarcină de control neconfirmată.")
    options = []
    if "timeline.read" in grants:
        options.append(root + "/timeline")
    if {"team.read", "task.assign"} <= grants:
        options.append(root + "/members")
    w.restore()
    w.enter_more()
    c.click(s.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(s.FIELD, s.TERM)
    with _relay(c, qa) as listener:
        c.click("Caută")
        read(listener, *search_paths(base, s.TERM, grants))
        _, rows = s.results()
        c.rotation.tap(rows[s.TASK])
        read(listener, root + "/bootstrap", route)
        nodes = w.wait_page("Sarcină", s.TASK, s.NOTE)
        edit, = [n for n in nodes if n.get("content-desc") == "Editează"]
        c.rotation.tap(s.enabled(edit))
        read(listener, route, *options)
        c.rotation.tap(editor_title(s.TASK))
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_2")
        if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
            c.back()
        editor_title(LOCAL)
        qa.actions.quiet(listener)

        c.step("M053 · prima revenire cu titlul nesalvat și versiunea neschimbată")
        identity = s.draft.background()
        require(qa.api._request(owner, "/" + route) == original, "M053 — salvare înainte de confirmare.")
        qa.actions.quiet(listener)
        resume(listener, identity, root, route, options)
        editor_title(LOCAL)
        c.capture("M053-editor-restored", s.HEIGHT)
        require(c.controls("Notițe", editor=True).get("text") == s.NOTE
                and qa.api._request(owner, "/" + route) == original, "M053 — notițe sau resursă modificate.")
        qa.actions.quiet(listener)
        c.note("draft-restored", sameActivity=True, titleRetained=True, unchanged=True, androidWrites=0)

        c.step("M053 · schimbarea versiunii prin serviciul local în a doua pauză")
        require(s.draft.background() == identity, "M053 — altă instanță la a doua pauză.")
        changed = owner_edit(owner, "/" + route, original)
        qa.actions.quiet(listener)
        resume(listener, identity, root, route, ())
        verify = conflict()
        qa.actions.quiet(listener)
        c.capture("M053-editor-conflict", s.HEIGHT)
        c.note("conflict", selectableTitle=True, selectableNotes=True, saveAvailable=False)

        c.step("M053 · verificarea versiunii salvate fără retrimiterea schiței")
        c.rotation.tap(verify)
        read(listener, route)
        nodes = w.wait_page("Sarcină", REMOTE, s.NOTE, prefix="De făcut · Prioritate ")
        require(not c.rotation.fields(nodes) and not any(n.get("text") in (LOCAL, s.TASK, NOTICE, VERIFY)
                for n in nodes), "M053 — text local rămas în locul valorii salvate.")
        c.capture("M053-owner-version", s.HEIGHT)
        qa.actions.quiet(listener)

    updated = dict(expected, task=(changed["id"], REMOTE, "/plan?task=" + changed["id"]))
    require(s.audit(owner, base, updated, routes) == [changed, *others],
            "M055 — rezultatul, versiunea sau o altă resursă s-a modificat.")
    c.back()
    w.home()
    w.enter_more()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    s.runner.login.welcome()
    s.runner.login.qa.no_saved_session()
    c.note("verified", pauses=2, androidWrites=0, ownerWrites=1, versionDelta=1, signedOut=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-search-task-editor.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        s.runner.run(exercise, s.HEIGHT)
        print("PASS M053 · titlu recuperat, conflict vizibil și versiune verificată fără salvare Android")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL search-task-editor", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
