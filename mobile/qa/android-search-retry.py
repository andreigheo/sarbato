#!/usr/bin/env python3
"""M055 → M041 → M055 · recuperează termenul editat, fără a lansa o căutare."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import select
import signal
import socket
import sys
import traceback

sys.dont_write_bytecode = True
from android_search_relay import search_paths
from android_access_retry import drop_workspace_read
from android_resume_inflight import _relay

spec = spec_from_file_location("multi", Path(__file__).with_name("android-search-multi.py"))
multi = module_from_spec(spec)
spec.loader.exec_module(multi)
c, w, qa, require = multi.c, multi.w, multi.qa, multi.require
rotation = c.rotation
OFFLINE = "Nu ai conexiune"
GUIDANCE = "Verifică internetul și încearcă din nou."
RETRY = "Încearcă din nou"
BUSY = "Se verifică…"


def protected(nodes, activity, *labels):
    texts = [" ".join(n.get("text").split()) for n in nodes if n.get("text")]
    require(rotation.activity() == activity and sorted(texts) == sorted(labels)
            and not rotation.fields(nodes) and all(n.get("content-desc", "") in ("", "Sarbato")
            and not n.get("hint") and not n.get("state-description") for n in nodes),
            "M055 — termen sau rezultate vizibile înainte de confirmarea accesului.")


def offline(nodes, activity, busy=False):
    action = BUSY if busy else RETRY
    protected(nodes, activity, OFFLINE, GUIDANCE, action)
    button = qa.actions.button(nodes, action)
    require(button.get("enabled") == str(not busy).lower()
            and not any(n is not button and n.get("clickable") == "true" for n in nodes),
            "M041 — reîncercare blocată sau comandă suplimentară.")
    if not busy:
        require(button.get("focusable") == "true", "M041 — reîncercarea nu poate fi focalizată.")
        return multi.enabled(button)


def no_automatic_read(listener, root):
    # Distinguish a discarded draft from an automatic resubmission. Never
    # forward unexpected requests or retain paths, headers or query strings.
    if select.select([listener], [], [], 1)[0]:
        client, _ = listener.accept()
        with client:
            client.settimeout(4)
            prefix = client.recv(128, socket.MSG_PEEK)
            home = prefix.startswith(f"GET /api/v1/{root}/dashboard ".encode())
            search = prefix.startswith(f"GET /api/v1/{root}/search?".encode())
            c.note("unexpected-read", home=home, automaticSearch=search)
            raise rotation.Failure("M055 — cerere automată după reverificare.")


def recover(listener, base, grants):
    c.step("M055 · întreruperea citirii evenimentelor la revenirea din fundal")
    activity = multi.draft.background()
    multi.draft.resume(activity)
    require(select.select([listener], [], [], 10)[0], "M055 — reverificare absentă.")
    protected(rotation.snapshot(), activity, "Se încarcă evenimentele…")
    cookie = drop_workspace_read(listener)
    dropped = 1
    # HttpURLConnection may retry a GET once on an unexpected EOF.
    if select.select([listener], [], [], 1.5)[0]:
        require(secrets.compare_digest(drop_workspace_read(listener), cookie), "M055 — sesiune schimbată.")
        dropped += 1
    retry = offline(c.screen(OFFLINE), activity)
    c.capture("M041-search-offline", multi.HEIGHT)
    qa.actions.quiet(listener)
    c.note("search-offline", droppedWorkspaceReads=dropped, draftHidden=True)

    c.step("M041 · o reîncercare, fără trimiterea termenului editat")
    rotation.tap(retry)
    root = base[1:]
    for label, route in (("events", "workspaces"), ("account", "me"), ("access", root + "/bootstrap")):
        require(select.select([listener], [], [], 10)[0], "M055 — recitirea accesului s-a oprit.")
        offline(rotation.snapshot(), activity, busy=True)
        if label == "access":
            c.capture("M041-search-waiting", multi.HEIGHT)
        qa.actions.exchange(listener, "GET", route, 200, cookie=cookie)
        c.note("search-access", resource=label, status=200, draftHidden=True)
    no_automatic_read(listener, root)
    submit = multi.unsubmitted(multi.ABSENT)
    require(rotation.activity() == activity, "M055 — altă instanță după reîncercare.")
    c.capture("M055-retry-restored", multi.HEIGHT)
    no_automatic_read(listener, root)
    c.note("search-restored", sameSession=True, retries=1, edited=True, searches=0, results=0)

    c.step("M055 · o singură căutare explicită după reconectare")
    rotation.tap(submit)
    paths = search_paths(base, multi.ABSENT, grants)
    for path in paths:
        qa.actions.exchange(listener, "GET", path, 200, cookie=cookie)
    nodes = w.wait_page("Căutare", multi.EMPTY)
    field, = rotation.fields(nodes)
    allowed = {"", "Înapoi", "Căutare", multi.FIELD, multi.CLEAR, "×", multi.ABSENT, multi.EMPTY}
    require(field.get("text") == multi.ABSENT and all(n.get(k, "").strip() in allowed
            for n in nodes for k in ("text", "content-desc", "hint")), "M055 — rezultate vechi după căutare.")
    c.capture("M055-retry-submitted", multi.HEIGHT)
    multi.clear(nodes)
    qa.actions.quiet(listener)
    c.note("search-submitted", searches=1, requests=len(paths), results=0, cleared=True)


def exercise(owner):
    c.step("M055 · rezultate de control și modificare fără trimitere")
    c.sign_in()
    base, expected, routes, _, grants = multi.fixture_with_grants(owner)
    initial = multi.audit(owner, base, expected, routes)
    w.restore()
    w.enter_more()
    c.click(multi.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(multi.FIELD, multi.TERM)
    c.click("Caută")
    nodes, _ = multi.results()
    field, = rotation.fields(nodes)
    with _relay(c, qa) as listener:
        # Edit the active query in place. The fixture verifies that the new
        # term cannot match any existing records before it is typed on Android.
        require(multi.ABSENT == "Lipsa" + multi.TERM, "M055 — termen de control diferit.")
        rotation.tap(field)
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_HOME")
        c.local.shell("input", "text", "Lipsa")
        multi.unsubmitted(multi.ABSENT)
        c.capture("M055-retry-edited", multi.HEIGHT)
        qa.actions.quiet(listener)
        recover(listener, base, grants)
    c.back()
    w.more()
    require(multi.audit(owner, base, expected, routes) == initial, "M055 — date modificate.")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    multi.runner.login.welcome()
    multi.runner.login.qa.no_saved_session()
    c.note("verified", unchanged=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-search-retry.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        multi.runner.run(exercise, multi.HEIGHT)
        print("PASS M055 · termen recuperat fără trimitere automată, căutare explicită și deconectare.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
