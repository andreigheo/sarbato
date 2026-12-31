#!/usr/bin/env python3
"""M204. Drop the first transfer response only after a real, independently verified commit."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import sys
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_event_team import _cleanup as remove_test_viewer
from android_resume_inflight import _relay

spec = spec_from_file_location("partial", Path(__file__).with_name("android-team-partial.py"))
p = module_from_spec(spec)
spec.loader.exec_module(p)
m, c, qa, rotation, require = p.m, p.c, p.qa, p.rotation, p.require
cleanup_audit = dict(attempted=False, verified=False)


def read(listener, route, label):
    qa.actions.exchange(listener, "GET", route.lstrip("/"), 200)
    c.note("android-read", resource=label, status=200)


def lose_response(listener, owner, base, first, second, recipient):
    route = p.path(base, first)
    p.confirm_visible()
    qa.actions.quiet(listener)
    c.dialog_button("Reatribuie")
    read(listener, route, "first-before")
    read(listener, base + "/members", "team-before")
    read(listener, "/auth/csrf", "csrf")

    client, peer = listener.accept()
    with client:
        # The existing relay validates the original Android PATCH, version, recipient and
        # the complete Nest response. Consume the reply without passing any bytes to Android.
        class NoReply:
            def __init__(self):
                self.makefile = client.makefile
                self.settimeout = client.settimeout
                self.discarded = 0

            def sendall(self, data):
                self.discarded += len(data)

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

        sink = NoReply()
        saved = p.forward_assignment(SimpleNamespace(accept=lambda: (sink, peer)), route, first, recipient)
        require(sink.discarded > 0 and saved["version"] == first["version"] + 1
                and saved["assigneeMembershipId"] == recipient and qa.api._request(owner, route) == saved
                and qa.api._request(owner, p.path(base, second)) == second,
                "Transferul unic nu a putut fi confirmat înainte de întrerupere.")
        require(not select.select([client, listener], [], [], 0)[0], "Conexiune închisă prematur sau cerere în plus.")
        c.note("committed-before-disconnect", status=200, deliveredBytes=0, ownerReadback=True,
               firstVersions=[first["version"], saved["version"]], secondUnchanged=True)

    # No status, headers or body reached the app. A retry or the next PATCH fails this check.
    qa.actions.quiet(listener)
    nodes = c.screen("Reatribuire incompletă")
    require(any("Modificări confirmate · 0 din 2" in n.get("text", "") for n in nodes)
            and any(n.get("resource-id") == "android:id/button1" and n.get("text", "").casefold() == "verifică"
                    and n.get("enabled") == "true" for n in nodes),
            "Lipsește avertizarea pentru rezultatul neconfirmat.")
    m.capture("M204-response-loss")
    qa.actions.quiet(listener)
    c.note("lost-response", androidConfirmed=0, serverSaved=1, selected=2, automaticRetry=False)
    return saved


def check_panel(listener, base, first, second, label):
    # Keep the allow-list active until the user has left the reloaded panel.
    read(listener, base + "/members", "team-" + label)
    read(listener, base + "/tasks", "tasks-" + label)
    nodes = c.screen("Sarcini active vizibile · 1")
    texts = {n.get("text") for n in nodes}
    require({c.TITLE, m.COLLEAGUE, "Retragi accesul?", "Renunță", "Retrage accesul"} <= texts
            and first["title"] not in texts
            and [n.get("text") for n in nodes if n.get("class") == "android.widget.CheckBox"] == [second["title"]],
            "Lista recitită conține sarcina transferată sau a pierdut sarcina rămasă.")
    m.checked(second["title"], False)
    m.self_transfer()
    m.capture("M204-response-" + label)
    qa.actions.quiet(listener)
    m.press("Renunță")
    c.screen("Drepturi în echipă")
    qa.actions.quiet(listener)
    c.note("panel-readback", state=label, firstAbsent=True, secondUnchecked=True)


def exercise(owner, owner_id, viewer, port):
    colleague, viewer_id, _ = viewer
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    root = qa.api._request(owner, base + "/bootstrap")["membership"]
    require({"team.invite", "team.remove", "task.read", "task.write", "task.assign"} <= set(root["capabilities"])
            and owner_id != viewer_id and not qa.api._request(owner, base + "/tasks")["items"],
            "Eveniment sau acces inițial diferit.")
    before = qa.api._request(owner, base + "/members")
    require(len(before["members"]) == 1 and not before["invitations"], "Echipa inițială nu este goală.")
    owner_version = p.t.check_member(before, owner_id, p.local.EMAIL, "couple_owner", root)
    try:
        scenario(owner, owner_id, viewer, port, base, root)
        c.note("verified-before-cleanup", bothActive=True, revocations=0, logout=True)
    finally:
        # Cover interruption after the invitation POST or acceptance, even before either ID returns.
        original = sys.exc_info()[1]
        if original is not None:
            c.note("scenario-failure", error=type(original).__name__,
                   frames=[(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(original.__traceback__)])
        cleanup_audit.update(attempted=True, scenarioPassed=original is None)
        try:
            remove_test_viewer(qa, owner, base, m.COLLEAGUE, viewer_id)
            final = qa.api._request(owner, base + "/members")
            require(len(final["members"]) == 1 and not final["invitations"]
                    and p.t.check_member(final, owner_id, p.local.EMAIL, "couple_owner", root) == owner_version
                    and not qa.api._request(colleague, "/workspaces"), "Curățarea accesului nu a fost confirmată.")
            m.forbidden(colleague, base + "/bootstrap")
            m.forbidden(colleague, base + "/tasks")
            cleanup_audit.update(verified=True, ownerOnly=True, pendingInvitations=0, viewerBootstrap=403,
                                 viewerTasks=403)
        except (Exception, SystemExit, KeyboardInterrupt) as error:
            cleanup_audit.update(error=type(error).__name__,
                                 frames=[(Path(f.filename).name, f.lineno)
                                         for f in traceback.extract_tb(error.__traceback__)])
            if original is None:
                raise


def scenario(owner, owner_id, viewer, port, base, root):
    colleague, viewer_id, _ = viewer
    member, _ = p.t.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require("task.read" in member["capabilities"] and not {"task.write", "team.remove"}.intersection(
        member["capabilities"]), "Colegul nu este vizualizator.")
    tasks = {title: p.write_fixture(owner, base, dict(title=title, assigneeMembershipId=member["id"]))
             for title in p.TITLES}
    require(len({task["id"] for task in tasks.values()}) == 2, "Sarcini duplicate.")

    def verify(expected, stage):
        data = qa.api._request(owner, base + "/members")
        require(len(data["members"]) == 2 and not data["invitations"], "Echipa s-a schimbat.")
        versions = []
        for client, user, email, role, original in (
                (owner, owner_id, p.local.EMAIL, "couple_owner", root),
                (colleague, viewer_id, m.COLLEAGUE, "viewer", member)):
            active = qa.api._request(client, base + "/bootstrap")["membership"]
            require(active["id"] == original["id"] and set(active["capabilities"]) == set(original["capabilities"]),
                    "Drepturile efective s-au schimbat.")
            versions.append(p.t.check_member(data, user, email, role, active))
            page = qa.api._request(client, base + "/tasks")
            require(len(page["items"]) == 2 and not page.get("nextCursor"), "Lista sarcinilor diferă.")
            for task in expected:
                listed, = [item for item in page["items"] if item["id"] == task["id"]]
                detail = qa.api._request(client, p.path(base, task))
                require(all(listed[key] == detail[key] == task[key] for key in
                            ("id", "title", "assigneeMembershipId", "version", "status", "isPrivate"))
                        and (client is not owner or detail == task), "Sarcină modificată sau transfer repetat.")
        c.note("readback", phase=stage, membershipVersions=versions, bothActive=True, bothReadTasks=True,
               taskVersions=[task["version"] for task in expected],
               assignedToOwner=sum(task["assigneeMembershipId"] == root["id"] for task in expected))
        return versions

    with rotation.reverse(port):
        c.sign_in("Evenimentele mele")
        m.open_team()
        m.open_member()
        m.press("Revocă accesul")
        first, second = p.select_in_display_order(tasks)
        initial = verify((first, second), "before")
        c.step("M204 · răspuns pierdut după salvarea primei sarcini")
        with _relay(c, qa) as listener:
            saved = lose_response(listener, owner, base, first, second, root["id"])
            require(verify((saved, second), "lost") == initial, "Acces modificat la pierderea răspunsului.")
            qa.actions.quiet(listener)
            c.step("M204 · verificarea listei și redeschidere fără reluarea transferului")
            c.dialog_button("Verifică")
            check_panel(listener, base, first, second, "reloaded")
            m.press("Revocă accesul")
            check_panel(listener, base, first, second, "reopened")
            c.back()
            read(listener, base + "/members", "team-return")
            nodes = c.screen("Membri")
            require({c.TITLE, m.ROLE, "Proprietar"} <= {n.get("text") for n in nodes},
                    "Lipsește unul dintre cei doi membri la revenire.")
            require(verify((saved, second), "reopened") == initial, "Acces modificat la reverificare.")
            qa.actions.quiet(listener)
            c.note("android-transfer", patches=1, secondPatch=0, retries=0, revocations=0, listReads=2)
        c.back()
        c.screen("Mai mult")
        c.click("Schimbă evenimentul")
        c.screen("Evenimentele mele")
        c.click("Deconectare")
        p.login.welcome()
        p.login.qa.no_saved_session()
        require(verify((saved, second), "logout") == initial, "Acces modificat după deconectare.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-response-loss.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    # Only replace the scenario in this private import. Reuse all identity, local API and cleanup guards.
    p.exercise = exercise
    try:
        p.run()
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        if cleanup_audit.get("scenarioPassed") and not cleanup_audit["verified"]:
            print("FAIL M204 · curățare", type(exc).__name__, frames, flush=True)
        else:
            c.note("failure", error=type(exc).__name__, lines=frames)
            print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        failed = sys.exc_info()[0] is not None
        for name, result in (("audit.json", c.diagnostics), ("cleanup.json", cleanup_audit)):
            try:
                (c.target / name).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            except OSError:
                print("Nu am putut salva", name, flush=True)
                if not failed:
                    raise
    print("PASS M204 · un transfer salvat, acces păstrat în probă și retras la curățare.")
