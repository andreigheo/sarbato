#!/usr/bin/env python3
"""M204 · lose team access between a successful bootstrap and restoring the transfer panel."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from android_resume_inflight import _relay, _turn

spec = spec_from_file_location("panel", Path(__file__).with_name("android-team-panel-rotate.py"))
panel = module_from_spec(spec)
spec.loader.exec_module(panel)
fixture, ui, m, c, qa, rotation, require = (panel.fixture, panel.ui, panel.m, panel.c, panel.qa,
                                           panel.rotation, panel.require)


def hidden(nodes):
    fixture.hidden(nodes)
    markers = (m.TASK, "Test Mobil", "Alege alt responsabil", "Reatribuie selecția",
               "Reatribui sarcinile?", "Preiau sarcinile bifate", "Verifică accesul")
    require(nodes and not any(marker in n.get(key, "") for marker in markers for n in nodes
                              for key in ("text", "content-desc", "hint"))
            and not any(n.get("class") in ("android.widget.CheckBox", "android.widget.Spinner",
                                            "android.widget.EditText") for n in nodes),
            "Au reapărut datele editorului sau ale sarcinii.")


def prepare_panel():
    c.sign_in(expected="Evenimentele mele")
    m.open_team()
    m.open_member()
    m.press("Revocă accesul")
    spinner, current = panel.portrait()
    choice = panel.OWNER if current == panel.MEMBER else panel.MEMBER
    rotation.tap(spinner)
    option, _ = c.intents.wait_for(m.local, "CheckedTextView", choice)
    rotation.tap(option)
    rotation.tap(m.checked(m.TASK, False))
    panel.portrait(choice, "rotate-loss-before")


def interrupted_restore(listener, base, revoke):
    original = rotation.activity()
    try:
        rotated = _turn(c, original, "1057x500")
        for route, label in (("workspaces", "events"), ("me", "account"), (base[1:] + "/bootstrap", "access")):
            qa.actions.exchange(listener, "GET", route, 200)
            c.note("android-read", resource=label, status=200)

        # TeamDraft has started its own read. Delay forwarding the request, never
        # the service's response, so this GET must fail despite the fresh bootstrap.
        require(select.select([listener], [], [], 8)[0] and rotation.activity() == rotated,
                "Restaurarea nu a cerut echipa după verificarea evenimentului.")
        revoke()
        waiting = rotation.snapshot()
        hidden(waiting)
        require(any(n.get("text") in ("Se verifică…", "Verificăm accesul") for n in waiting)
                and not any("@" in n.get(k, "") for n in waiting for k in ("text", "content-desc", "hint")),
                "Nu se confirmă starea neutră la recitirea echipei.")
        panel.capture("rotate-loss-waiting", waiting, landscape=True)
        qa.actions.exchange(listener, "GET", base[1:] + "/members", 403)
        c.note("android-read", resource="members", status=403, editorHiddenWhileWaiting=True)
        hidden(c.screen("Acces restricționat"))
        require(rotation.activity() == rotated, "Activitatea s-a schimbat înaintea refuzului.")
        qa.actions.quiet(listener)

        # The denial clears both the selected workspace and the editor checkpoint.
        # A second rotation must keep the warning without replaying the old reads.
        portrait = _turn(c, rotated, panel.BASE[0])
        nodes = c.screen("Acces restricționat")
        hidden(nodes)
        require(rotation.activity() == portrait and {m.local.EMAIL, "Acest cont nu are acces la eveniment.",
                "Înapoi la evenimente", "Schimbă contul"} <= {n.get("text") for n in nodes},
                "Avertizarea sau contul s-a schimbat în portret.")
        qa.actions.quiet(listener)
        c.note("denied", landscape=True, portrait=True, editorHidden=True, furtherRequests=0)
    finally:
        if ui.display()[0] != panel.BASE[0]:
            ui.shell("wm", "size", panel.BASE[0])
            c.sleep(2)
        require(ui.display() == panel.BASE, "Profilul inițial nu a revenit.")


def exercise(owner, owner_id, base, actor, viewer, port):
    require(ui.display() == panel.BASE and ui.SERIAL == m.local.SERIAL and ui.PKG == m.local.PKG,
            "Profil de rotire incorect.")
    partner, actor_id, _ = actor
    colleague, viewer_id, _ = viewer
    delegated, _ = fixture.invite(owner, base, actor, m.local.EMAIL, fixture.PARTNER)
    limited, _ = fixture.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require({"task.read", "task.write", "task.assign", "team.read", "team.remove"} <= set(delegated["capabilities"])
            and "task.read" in limited["capabilities"], "Drepturi inițiale insuficiente.")
    path, task = panel.create_task(owner, base, limited["id"])
    data = fixture.directory(owner, base, owner_id)
    version = fixture.check_member(data, viewer_id, m.COLLEAGUE, "viewer", limited)
    require(qa.api._request(partner, path)["assigneeMembershipId"] == limited["id"],
            "Coorganizatorul nu poate citi sarcina înainte de revocare.")

    def revoke():
        current = fixture.directory(owner, base, owner_id)
        require(len(current["members"]) == 3 and not current["invitations"]
                and fixture.check_member(current, viewer_id, m.COLLEAGUE, "viewer", limited) == version,
                "Echipa nu mai corespunde probei.")
        fixture.check_member(current, actor_id, m.local.EMAIL, fixture.PARTNER, delegated)
        qa.api._request(owner, base + "/members/" + delegated["id"], method="DELETE",
                        expected=204, csrf=qa.workspace.csrf(owner))
        c.note("owner-revocation", afterBootstrap=True, beforeTeamRead=True)

    def readback():
        remaining = fixture.directory(owner, base, owner_id)
        require(len(remaining["members"]) == 2 and not remaining["invitations"]
                and fixture.check_member(remaining, viewer_id, m.COLLEAGUE, "viewer", limited) == version
                and qa.api._request(owner, path) == task and not qa.api._request(partner, "/workspaces"),
                "Accesul colegului, sarcina sau lista coorganizatorului s-a schimbat incorect.")
        listed, = qa.api._request(colleague, base + "/tasks")["items"]
        detail = qa.api._request(colleague, path)
        require(all(row[key] == task[key] for row in (listed, detail)
                    for key in ("id", "title", "assigneeMembershipId", "version", "status")),
                "Sarcina colegului nu a fost păstrată.")

    with rotation.reverse(port):
        c.step("M204 · pregătirea reatribuirii fără confirmare")
        prepare_panel()
        c.step("M204 · retragerea accesului coorganizatorului în timpul rotirii")
        with _relay(c, qa) as listener:
            interrupted_restore(listener, base, revoke)
        for route in (base + "/bootstrap", base + "/members", base + "/tasks", path):
            m.forbidden(partner, route)
        readback()
        c.note("actor-denied", bootstrap=403, members=403, taskList=403, taskDetail=403)
        c.step("M204 · revenire, repornire și deconectare")
        c.click("Înapoi la evenimente")
        hidden(c.screen(m.login.EMPTY))
        m.login.stop_localqa()
        c.launch()
        rotation.tap(m.login.welcome())
        hidden(c.screen(m.login.EMPTY))
        c.click("Deconectare")
        m.login.welcome()
        m.login.qa.no_saved_session()
        readback()
        c.note("verified-before-cleanup", taskUnchanged=True, viewerUnchanged=True, restart=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-rotate-loss.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    fixture.exercise = exercise
    try:
        fixture.run()
        print("PASS M204 · acces retras în timpul rotirii, panou ascuns și sarcină păstrată.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
