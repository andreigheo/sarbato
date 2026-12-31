#!/usr/bin/env python3
"""M055 → M053 · rename and complete one synthetic task, losing only the final detail read."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import select
import signal
import socket
import sys
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_search_relay import search_paths
from android_resume_inflight import _relay

spec = spec_from_file_location("multi", Path(__file__).with_name("android-search-multi.py"))
s = module_from_spec(spec)
spec.loader.exec_module(s)
c, w, qa, require = s.c, s.w, s.qa, s.require
RENAMED = s.TASK + "2"
FINISH, REOPEN = "Marchează ca finalizată", "Redeschide sarcina"
ERROR, RETRY = "Nu am putut reciti sarcina.", "Reîncarcă sarcina"


def forward_change(listener, route, previous, complete=False):
    """Validate the one UI write before forwarding it and the real service response."""
    qa.actions.exchange(listener, "GET", route[1:], 200)
    qa.actions.exchange(listener, "GET", "auth/csrf", 200)
    version = previous["version"]
    method = "POST" if complete else "PATCH"
    expected = {"transition": "COMPLETE", "version": version} if complete else {"title": RENAMED}
    path = route + ("/transitions" if complete else "")
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        header, payload = qa.actions.qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(header.startswith(f"{method} /api/v1{path} HTTP/".encode("ascii"))
                and re.findall(rb'(?im)^if-match:[ \t]*"(\d+)"\r?$', header) == [str(version).encode()]
                and b"\r\ncookie:" in header.lower() and b"\r\nx-csrf-token:" in header.lower()
                and payload == expected, "M053 — altă operație, versiune sau sarcină.")
        close = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
        with socket.create_connection(c.rotation.API, timeout=10) as api:
            api.sendall(close[:-2] + b"Connection: close\r\n\r\n" + raw[len(header):])
            response, result = qa.actions.qa.forward_json(api, client)
    status = int(response.split(b" ", 2)[1])
    require(status == 200 or (complete and status == 201), "M053 — modificarea nu a fost confirmată.")
    saved = result["data"]
    wanted = dict(previous, title=RENAMED, version=version + 1, updatedAt=saved["updatedAt"])
    if complete:
        require(saved["completedAt"], "M053 — lipsește ora finalizării.")
        wanted.update(status="completed", completedAt=saved["completedAt"])
    require(saved == wanted, "M053 — răspunsul serviciului conține modificări neașteptate.")
    c.note("task-update", method=method, status=status, version=saved["version"])
    return saved


def interrupt_detail(listener, route):
    # HttpURLConnection may retry a GET once on EOF. Drop only the exact authenticated
    # detail read after the successful POST response. No replacement status or body.
    dropped = 0
    while not dropped or select.select([listener], [], [], 1.5)[0]:
        require(dropped < 2, "M053 — prea multe reîncercări automate.")
        client, _ = listener.accept()
        with client:
            client.settimeout(4)
            with client.makefile("rb") as stream:
                require(stream.readline(512).startswith(f"GET /api/v1{route} HTTP/".encode("ascii")),
                        "M053 — altă cerere după finalizare.")
                header = bytearray()
                while True:
                    line = stream.readline(32769)
                    require(line.endswith(b"\r\n") and len(header) + len(line) <= 32768,
                            "M053 — antet de citire incomplet.")
                    if line == b"\r\n":
                        break
                    header.extend(line)
                require(re.search(rb"(?im)^cookie:[ \t]*[^\r\n]+", header)
                        and not re.search(rb"(?im)^(transfer-encoding:|content-length:\s*[1-9])", header),
                        "M053 — recitire neautentificată sau cu date suplimentare.")
        dropped += 1
    c.note("interrupted-detail", reads=dropped, writeResponseDelivered=True)


def edit_title():
    nodes = w.wait_page("Sarcină", s.TASK, s.NOTE)
    edit, = [n for n in nodes if n.get("content-desc") == "Editează"]
    c.rotation.tap(s.enabled(edit))
    w.wait_page("Editează sarcina", "Titlu")
    title = c.controls("Titlu", editor=True)
    require(title.get("text") == s.TASK, "M053 — editorul aparține altei sarcini.")
    c.rotation.tap(title)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_2")
    require(c.controls("Titlu", editor=True).get("text") == RENAMED, "M053 — titlul nou nu e în formular.")
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    c.click("Salvează modificările")
    c.screen("Salvezi fără memento?")


def returned(listener, paths, label):
    c.back()
    for path in paths:
        qa.actions.exchange(listener, "GET", path, 200)
    nodes = w.wait_page("Căutare", "SARCINI", RENAMED, s.GUEST, s.EVENT)
    field, = c.rotation.fields(nodes)
    texts = [n.get("text") for n in nodes]
    require(field.get("text") == s.TERM and s.TASK not in texts and texts.count(RENAMED) == 1
            and texts.index("SARCINI") < texts.index(RENAMED), "M055 — termen pierdut sau titlu vechi.")
    row, = [n for n in nodes if n.get("clickable") == "true"
            and any(child.get("text") == RENAMED for child in n.iter("node"))]
    require([n.get("text") for n in row.iter("node") if n.get("text")] == [RENAMED, label],
            "M055 — stare incorectă la revenire.")
    qa.actions.quiet(listener)
    return s.enabled(row)


def exercise(owner):
    c.step("M055 · conferință sintetică și sarcină de control")
    c.sign_in()
    base, expected, routes, _, grants = s.fixture_with_grants(owner)
    initial, *others = s.audit(owner, base, expected, routes)
    route = base + routes[0]
    paths = search_paths(base, s.TERM, grants)
    require(initial["id"] == expected["task"][0] and not initial["dependencies"] and not initial["subtasks"]
            and not initial["completedAt"], "M053 — sarcină inițială nepotrivită.")

    def audit(saved):
        require(qa.api._request(owner, route) == saved, "M053 — sarcina recitită diferă de răspuns.")
        matches = s.search(owner, base, s.TERM)
        wanted = dict(expected, task=(saved["id"], RENAMED, "/plan?task=" + saved["id"]))
        require(len(matches) == len(wanted)
                and {r["type"]: (r["id"], r["title"], r["href"]) for r in matches} == wanted
                and next(r["subtitle"] for r in matches if r["type"] == "task") == saved["status"],
                "M055 — identitate sau stare diferită în serviciul de căutare.")

    w.restore()
    w.enter_more()
    c.click(s.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(s.FIELD, s.TERM)
    c.click("Caută")
    _, rows = s.results()
    c.rotation.tap(rows[s.TASK])
    edit_title()
    with _relay(c, qa) as listener:
        c.step("M053 · redenumire confirmată și revenire la același termen")
        c.dialog_button("Salvează fără memento")
        renamed = forward_change(listener, route, initial)
        qa.actions.exchange(listener, "GET", route[1:], 200)
        w.wait_page("Sarcină", RENAMED, s.NOTE, prefix="De făcut · Prioritate ")
        audit(renamed)
        row = returned(listener, paths, "De făcut")
        c.capture("M055-renamed", s.HEIGHT)

        c.step("M053 · finalizare unică și recitire întreruptă după confirmare")
        c.rotation.tap(row)
        for path in (base + "/bootstrap", route):
            qa.actions.exchange(listener, "GET", path[1:], 200)
        w.wait_page("Sarcină", RENAMED, s.NOTE)
        c.click(FINISH)
        completed = forward_change(listener, route, renamed, complete=True)
        interrupt_detail(listener, route)
        nodes = w.wait_page("Sarcină", ERROR, RETRY)
        require(not c.rotation.fields(nodes) and all(n.get(k, "") in ("", "Sarcină", ERROR, RETRY, "Înapoi")
                for n in nodes for k in ("text", "content-desc", "hint")),
                "M053 — date sau comenzi vechi după eșecul recitirii.")
        retry = s.enabled(qa.actions.button(nodes, RETRY))
        audit(completed)
        c.capture("M053-read-failed", s.HEIGHT)
        qa.actions.quiet(listener)

        c.step("M053 · o singură recitire manuală și revenire la căutare")
        c.rotation.tap(retry)
        qa.actions.exchange(listener, "GET", route[1:], 200)
        nodes = w.wait_page("Sarcină", RENAMED, s.NOTE, prefix="Finalizată · Prioritate ")
        require(not any(n.get("text") in (FINISH, RETRY, ERROR) or n.get("content-desc") == "Editează"
                        for n in nodes), "M053 — stare veche după reîncărcare.")
        c.controls(REOPEN)
        qa.actions.quiet(listener)
        c.capture("M053-completed", s.HEIGHT)
        returned(listener, paths, "Finalizată")
        c.capture("M055", s.HEIGHT)
        qa.actions.quiet(listener)

    audit(completed)
    require(completed["version"] == initial["version"] + 2
            and [qa.api._request(owner, base + path) for path in routes[1:]] == others,
            "M055 — modificare repetată sau efect asupra altei resurse.")
    w.assert_empty(owner, base)
    c.back()
    w.more()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    s.runner.login.welcome()
    s.runner.login.qa.no_saved_session()
    c.note("verified", renamed=1, completed=1, manualRead=1, replay=False, versionDelta=2, signedOut=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-search-task-update.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        s.runner.run(exercise, s.HEIGHT)
        print("PASS M055 · redenumire, finalizare, recitire fără retrimitere și revenire")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL search-task-update", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
