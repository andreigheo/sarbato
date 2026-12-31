#!/usr/bin/env python3
"""M056 · revenire la o notificare necitită și abandonul confirmării de ștergere."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
from android_event_identity_profiles import BASE
from android_profiles import _layout as ui
from android_resume_inflight import _relay, _turn


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


flow = load("android-notifications-flow")
c, w, qa, require = flow.c, flow.w, flow.qa, flow.require
foreground = load("android-calendar-draft")
foreground.c, foreground.runner = c, flow.runner
REMOVE = "Șterge notificarea"
CONFIRM = "Ștergi notificarea?"
READ = "Marchează ca citită"


def fixture(owner):
    base, grants = w.prepare(owner)
    data = qa.api._request(owner, base + "/bootstrap")
    member = data["membership"]
    require(base == "/workspaces/" + data["workspace"]["id"] and member["roleTemplate"] == "couple_owner"
            and {"workspace.read", "task.read", "task.write"} <= grants.intersection(member["capabilities"]),
            "Eveniment sau acces incorect.")
    assignee = str(UUID(member["id"]))
    task = flow.create(owner, base + "/tasks", dict(title=flow.TASK, assigneeMembershipId=assignee))
    task_id = str(UUID(task["id"]))
    initial = flow.wait_projection(owner, base, {"workspace", "onboarding", "task_assigned"})
    notice, = [item for item in initial.values() if item["kind"] == "task_assigned"]
    count = flow.unread(owner, base, initial)
    require(notice["actionUrl"] == "/plan?task=" + task_id and notice["body"] == flow.TASK
            and notice["module"] == "planning" and notice["readAt"] is None and notice["version"] > 0
            and task["assigneeMembershipId"] == assignee and task["status"] == "not_started" and count >= 2,
            "Atribuirea nu a produs notificarea necitită așteptată.")

    def unchanged(stage):
        current = flow.inbox(owner, base)
        require(current == initial and flow.unread(owner, base, current) == count,
                "Notificare, versiune sau număr de necitite modificat.")
        saved = qa.api._request(owner, base + "/tasks/" + task_id)
        require(all(saved[key] == task[key] for key in ("id", "title", "version", "status", "assigneeMembershipId")),
                "Sarcina atribuită s-a modificat.")
        c.note("readback", checkpoint=stage, version=current[notice["id"]]["version"], unread=count, changed=False)

    return base, task_id, count, unchanged


def reads(listener, base, *, restore=False):
    # One page in this event. Do not forward a mutation, CSRF request or an unexpected route.
    routes = ["/workspaces", "/me", base + "/bootstrap"] if restore else []
    routes.extend((base + "/notifications/unread-count", base + "/notifications"))
    for path in routes:
        if restore and path.endswith("/notifications"):
            require(select.select([listener], [], [], 10)[0], "Notificările nu au fost recitite.")
            pending = c.rotation.snapshot()
            require(pending and not any(node.get(key) in (flow.ASSIGNED, flow.TASK, REMOVE, CONFIRM)
                                        for node in pending for key in ("text", "content-desc")),
                    "Detaliul sau confirmarea este vizibilă înaintea recitirii.")
        qa.actions.exchange(listener, "GET", path.lstrip("/"), 200)
    if not restore:
        qa.actions.quiet(listener)
    c.note("reads", restored=restore, gets=len(routes), writes=0)


def task_read(listener, base, task_id):
    require(select.select([listener], [], [], 10)[0], "Permisiunea asupra sarcinii nu a fost verificată.")
    pending = c.rotation.snapshot()
    require(pending and not any(marker in node.get(attr, "") for node in pending
            for attr in ("text", "content-desc", "hint") for marker in (flow.TASK, CONFIRM, REMOVE)),
            "Sarcina sau dialogul este vizibil înainte de confirmarea accesului.")
    qa.actions.exchange(listener, "GET", base.lstrip("/") + "/tasks/" + task_id, 200)
    qa.actions.quiet(listener)
    c.note("task-access", status=200, detailHidden=True)


def inbox(count, state):
    nodes = w.wait_page("Notificări", c.TITLE, "Toate", "Necitite", flow.ASSIGNED)
    tabs = {n.get("text"): n.get("selected") for n in nodes if n.get("text") in ("Toate", "Necitite")}
    require(tabs == {"Toate": "false", "Necitite": "true"}
            and sum(n.get("text", "").startswith("Necitită · ") for n in nodes) == count,
            "Filtrul sau numărul de rânduri necitite este incorect.")
    row, = [n for n in nodes if n.get("clickable") == "true"
            and any(child.get("text") == flow.ASSIGNED for child in n.iter("node"))]
    require(row.get("enabled") == "true" and any(n.get("text", "").startswith("Necitită · ")
            for n in row.iter("node")), "Atribuirea nu mai este necitită.")
    c.capture("M056-" + state)
    c.note("filter", checkpoint=state, selected="Necitite", unread=count)
    return row


def detail(state, activity, size=BASE[0]):
    nodes = w.wait_page(flow.ASSIGNED, flow.TASK, "Deschide", READ, REMOVE)
    require(c.rotation.activity() == activity and ui.display() == (size, *BASE[1:]),
            "Altă activitate sau alte dimensiuni.")
    require(not any(n.get("text") in (CONFIRM, "Marchează ca necitită", "Notificări")
                    or n.get("resource-id") in ("android:id/button1", "android:id/button2") for n in nodes),
            "Dialog relansat sau notificare marcată automat.")
    width, height = map(int, size.split("x"))
    previous = 0
    for label in ("Deschide", READ, REMOVE):
        button = qa.actions.button(nodes, label)
        x, y, right, bottom = ui.bounds(button.attrib)
        require(button.get("clickable") == button.get("enabled") == "true" and 0 <= x < right <= width
                and previous <= y < bottom <= height and min(right - x, bottom - y) >= 60,
                "Comandă din detaliu inaccesibilă, decupată sau suprapusă.")
        previous = bottom
    ui.capture(c.target / f"M056-detail-{state}.png", width, height)
    c.note("detail", checkpoint=state, size=size, unread=True, dialog=False)


def exercise(owner):
    require(ui.display() == BASE and ui.SERIAL == c.local.SERIAL and ui.PKG == c.local.PKG,
            "Este necesar profilul localQa 500 × 1055.")
    c.step("M056 · notificare reală de atribuire, acces din Mai mult")
    c.sign_in()
    base, task_id, count, unchanged = fixture(owner)
    w.restore()
    flow.open_inbox()
    require(qa.actions.button(c.screen(flow.ASSIGNED), "Toate").get("selected") == "true",
            "Filtrul inițial nu este Toate.")
    c.capture("M056")
    with _relay(c, qa) as listener:
        c.click("Necitite")
        reads(listener, base)
        c.rotation.tap(inbox(count, "unread"))
        task_read(listener, base, task_id)
        activity = c.rotation.activity()
        detail("before", activity)
        qa.actions.quiet(listener)
        c.step("M056 · detaliu păstrat la rotire și revenire în portret")
        try:
            for state, size in (("landscape", "1055x500"), ("portrait", BASE[0])):
                activity = _turn(c, activity, size)
                reads(listener, base, restore=True)
                task_read(listener, base, task_id)
                detail(state, activity, size)
                qa.actions.quiet(listener)
                unchanged(state)
        finally:
            if ui.display()[0] != BASE[0]:
                ui.shell("wm", "size", BASE[0])
                c.sleep(2)
            require(ui.display() == BASE, "Profilul inițial nu a revenit.")

        c.step("M056 · confirmare deschisă, apoi fundal fără acord de ștergere")
        c.click(REMOVE)
        dialog = c.screen(CONFIRM)
        require(any(node.get("text") == flow.ASSIGNED for node in dialog), "Altă notificare în confirmare.")
        for key, label in (("button1", "Șterge"), ("button2", "Anulează")):
            button, = [n for n in dialog if n.get("resource-id") == "android:id/" + key]
            require(button.get("text", "").casefold() == label.casefold()
                    and button.get("enabled") == button.get("clickable") == "true", "Altă acțiune în dialog.")
        c.capture("M056-confirm")
        require(foreground.background() == activity, "Altă activitate înainte de HOME.")
        qa.actions.quiet(listener)
        unchanged("background")
        foreground.resume(activity)
        reads(listener, base, restore=True)
        task_read(listener, base, task_id)
        detail("resumed", activity)
        qa.actions.quiet(listener)
        unchanged("resumed")

        c.step("M056 · Înapoi la Necitite și apoi la Mai mult")
        c.back()
        reads(listener, base)
        inbox(count, "unread-restored")
        qa.actions.quiet(listener)
    c.back()
    w.more()
    c.capture("M056-origin-more")
    unchanged("more")
    w.assert_empty(owner, base)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    flow.runner.login.welcome()
    flow.runner.login.qa.no_saved_session()
    c.note("verified", origin="Mai mult", rotations=2, deleteConfirmed=False, replayed=False, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-notifications-return.py DIRECTOR")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        flow.runner.run(exercise)
        print("PASS M056 · detaliu, rotire, confirmare abandonată și filtru păstrat.")
    except (Exception, KeyboardInterrupt, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M056", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
