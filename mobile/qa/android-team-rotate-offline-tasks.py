#!/usr/bin/env python3
"""M204 · lose only the restored task read, then revalidate and recover the checked assignment."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import select
import signal
import sys
from time import monotonic
import traceback

sys.dont_write_bytecode = True
from android_resume_inflight import _relay, _turn

spec = spec_from_file_location("offline", Path(__file__).with_name("android-team-rotate-offline.py"))
offline = module_from_spec(spec)
spec.loader.exec_module(offline)
panel, fixture, ui, c, qa, rotation, require = (offline.panel, offline.fixture, offline.ui, offline.c,
                                              offline.qa, offline.rotation, offline.require)
HEADING = "Verificăm accesul"
WARNING = "Nu am putut verifica sarcinile. Încearcă din nou."


def read_access(listener, base, *, cookie=None):
    root = base.lstrip("/")
    # The editor and the panel each re-read the membership before using the draft.
    for label, route in (("events", "workspaces"), ("account", "me"), ("access", root + "/bootstrap"),
                         ("editor", root + "/members"), ("recipient", root + "/members")):
        require(select.select([listener], [], [], 10)[0], "Reverificarea accesului s-a oprit.")
        if label == "editor":
            waiting = rotation.snapshot()
            offline.loss.hidden(waiting)
            require(any(n.get("text") in (HEADING, offline.BUSY) for n in waiting),
                    "Editor afișat înainte de confirmarea echipei.")
        qa.actions.exchange(listener, "GET", route, 200, cookie=cookie)
        c.note("android-read", resource=label, status=200, afterRetry=cookie is not None)


def drop_tasks(listener, base):
    # EOF on the exact authenticated GET. No synthetic HTTP response, no onward
    # request. Compare the session in RAM only; never record headers or identifiers.
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        with client.makefile("rb") as stream:
            require(stream.readline(512).startswith(f"GET /api/v1{base}/tasks HTTP/".encode()),
                    "Cererea întreruptă nu este lista sarcinilor conferinței.")
            cookie = None
            remaining = 32768
            while True:
                line = stream.readline(remaining + 1)
                remaining -= len(line)
                require(remaining >= 0 and line.endswith(b"\r\n"), "Cerere incompletă.")
                if line == b"\r\n":
                    break
                if line[:7].lower() == b"cookie:":
                    require(cookie is None, "Sesiune duplicată.")
                    cookie = line[7:].strip()
            require(cookie and b"=" in cookie, "Citire fără sesiune.")
            return cookie


def interruption(listener, base, activity):
    cookie = drop_tasks(listener, base)
    dropped = 1
    deadline = monotonic() + 18
    while monotonic() < deadline:
        if select.select([listener], [], [], .25)[0]:
            # HttpURLConnection may retry a GET once after an unexpected EOF.
            require(dropped == 1 and secrets.compare_digest(drop_tasks(listener, base), cookie),
                    "Altă sesiune sau cerere automată suplimentară.")
            dropped += 1
        # c.screen rejects all errors beginning with "Nu am putut". Validate
        # this specific expected failure against the Android dialog instead.
        nodes = rotation.snapshot()
        if any(n.get("text") == WARNING for n in nodes):
            break
    else:
        raise rotation.Failure("Lipsește avertizarea pentru citirea întreruptă a sarcinilor.")
    offline.loss.hidden(nodes)
    button = qa.actions.button(nodes, "Am înțeles")
    require(rotation.activity() == activity and button.get("resource-id") == "android:id/button1"
            and button.get("enabled") == button.get("clickable") == "true", "Dialog de eroare incorect.")
    qa.actions.quiet(listener)
    panel.capture("tasks-offline", nodes)
    c.dialog_button("Am înțeles")
    nodes = c.screen(HEADING)
    offline.loss.hidden(nodes)
    require(not any("@" in n.get(key, "") for n in nodes for key in ("text", "content-desc", "hint"))
            and rotation.activity() == activity, "Date de cont sau schimbare de ecran înainte de reîncercare.")
    retry = qa.actions.button(nodes, offline.RETRY)
    panel.m.target(retry, offline.RETRY)
    panel.capture("tasks-retry", nodes)
    qa.actions.quiet(listener)
    c.note("task-list-disconnected", droppedTaskReads=dropped, editorHidden=True, automaticWrites=0)
    return cookie


def rotate_tasks(choice, base):
    original = rotation.activity()
    try:
        with _relay(c, qa) as listener:
            landscape = _turn(c, original, "1057x500")
            offline.restore(listener, base)
            panel.landscape(choice)
            require(rotation.activity() == landscape, "Altă activitate în peisaj.")
            qa.actions.quiet(listener)
            c.step("M204 · acces confirmat în portret, citirea sarcinilor întreruptă")
            portrait = _turn(c, landscape, panel.BASE[0])
            read_access(listener, base)
            cookie = interruption(listener, base, portrait)
            c.step("M204 · reverificarea accesului și a sarcinii după o singură reîncercare")
            panel.m.press(offline.RETRY)
            read_access(listener, base, cookie=cookie)
            qa.actions.exchange(listener, "GET", base[1:] + "/tasks", 200, cookie=cookie)
            c.note("android-read", resource="tasks", status=200, afterRetry=True)
            qa.actions.quiet(listener)
            panel.portrait(choice, "tasks-restored")
            require(rotation.activity() == portrait, "Reîncercarea a schimbat activitatea.")
            qa.actions.quiet(listener)
            c.note("task-list-recovered", retries=1, sameSession=True, selectionPreserved=True,
                   nonDefaultAssignee=True, transfers=0, revocations=0)
    finally:
        if ui.display()[0] != panel.BASE[0]:
            ui.shell("wm", "size", panel.BASE[0])
            c.sleep(2)
        require(ui.display() == panel.BASE, "Profilul inițial nu a revenit.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-rotate-offline-tasks.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    # Only replace the rotation in this private import. The common exercise
    # cancels, rechecks both memberships and the task, then signs out. Its
    # fixture removes only the generated team members, including on failure.
    offline.rotate_offline = rotate_tasks
    fixture.exercise = offline.exercise
    try:
        fixture.run()
        print("PASS M204 · citire întreruptă, selecție recuperată, acces și sarcină neschimbate.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
