#!/usr/bin/env python3
"""M203 · a newer guest.read denial must survive a stale replacement of viewer exceptions."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
from android_event_team import _cleanup as remove_test_viewer
from android_resume_inflight import _relay

spec = spec_from_file_location("team_fixture", Path(__file__).with_name("android-team-loss.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
m, c, qa, rotation, require = fixture.m, fixture.c, fixture.qa, fixture.rotation, fixture.require
SAVE = "Salvează drepturile"
READ = "guest.read"
WRITE = "task.write"
cleanup_audit = dict(attempted=False, verified=False)


def rights():
    m.open_member()
    m.selected_role()
    m.press("Verifică accesul")
    nodes = c.screen("Permisiuni")
    require({m.COLLEAGUE, m.ROLE + " · " + c.TITLE} <= {n.get("text") for n in nodes},
            "M203 — alt destinatar, rol sau eveniment.")
    return m.checked(m.KEEP, True)


def confirmation():
    nodes = c.screen("Anulează", "Button")
    expected = [m.COLLEAGUE, m.ROLE + " · " + c.TITLE,
                "Toate excepțiile anterioare vor fi eliminate. Se vor aplica rolul standard și modificările selectate.",
                "Permite · " + m.ALLOW]
    require(any(n.get("resource-id") == "android:id/message" and n.get("text", "").splitlines() == expected
                for n in nodes) and any(n.get("resource-id") == "android:id/button1"
                and n.get("text", "").casefold() == SAVE.casefold() and n.get("enabled") == "true" for n in nodes),
            "M203 — confirmarea nu înlocuiește excepțiile exclusiv cu editarea sarcinilor.")


def denied_in_editor(frame):
    rights()
    # rsvp.read remains granted even when the guest list is denied.
    for group, label in (("Plan", m.ALLOW), ("Participanți", m.READ)):
        m.group(group, "Doar citire")
        option, = [n for n in rotation.snapshot() if n.get("text") == label]
        require(option.get("checkable") == "true" and option.get("enabled") == option.get("checked") == "false",
                "M203 — un drept refuzat apare acordat sau editabil după recitire.")
        if label == m.READ:
            m.capture(frame)
        m.group(group, "Doar citire", False)


def scenario(owner, viewer, user, initial, base, check_owner):
    c.step("M203 · vizualizator cu acces la participanți, fără editarea sarcinilor")
    member, messages = fixture.invite(owner, base, (viewer, user, initial), m.COLLEAGUE, "viewer")
    membership = str(UUID(member["id"]))
    standard = set(member["capabilities"])
    require({READ, "workspace.read", "task.read", "rsvp.read"} <= standard
            and not standard.intersection({WRITE, "guest.write", "guest.read_pii", "team.read", "team.update_role"}),
            "M203 — drepturile inițiale nu corespund unui vizualizator.")
    version = fixture.check_member(qa.api._request(owner, base + "/members"), user, m.COLLEAGUE, "viewer", member)

    def effective(phase, *, denied=True):
        data = qa.api._request(owner, base + "/members")
        check_owner(data)
        scope = qa.api._request(viewer, base + "/bootstrap")
        current = scope["membership"]
        revision = fixture.check_member(data, user, m.COLLEAGUE, "viewer", current)
        expected = standard - {READ} if denied else standard
        require(len(data["members"]) == 2 and not data["invitations"]
                and scope["workspace"]["id"] == base.split("/")[-1] and current["id"] == membership
                and revision == version + int(denied) and set(current["capabilities"]) == expected
                and qa.inbox(m.COLLEAGUE) == messages and not qa.api._request(viewer, base + "/tasks")["items"],
                "M203 — versiune, drepturi, membri sau mesaje neașteptate.")
        if denied:
            m.forbidden(viewer, base + "/guests")
        else:
            require(not qa.api._request(viewer, base + "/guests")["items"], "M203 — lista inițială nu este goală.")
        c.note("effective", phase=phase, version=revision, guestList=403 if denied else 200,
               taskRead=True, taskWrite=False, role="viewer", ownerUnchanged=True, newMail=0)

    effective("initial", denied=False)
    c.sign_in(c.TITLE)
    m.open_team()
    rotation.tap(rights())
    m.checked(m.KEEP, False)
    m.group("Plan", "Doar citire")
    rotation.tap(m.checked(m.ALLOW, False))
    m.checked(m.ALLOW, True)
    m.group("Plan", "Editare", False)
    m.press(SAVE)
    confirmation()
    identity = rotation.activity()
    m.capture("M203-conflict-confirm")
    effective("dialog", denied=False)

    c.step("M203 · a doua sesiune retrage accesul la participanți în timpul confirmării")
    changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                              csrf=qa.workspace.csrf(owner), body={"version": version,
                              "capabilityOverrides": [{"capability": READ, "effect": "deny"}]})
    require(changed["id"] == membership and changed["version"] == version + 1
            and set(changed["capabilities"]) == standard - {READ},
            "M203 — modificarea concurentă nu a retras exclusiv accesul la participanți.")
    effective("concurrent")

    c.step("M203 · refuzul confirmării vechi și recitirea echipei")
    # Forward only the real member reads. A stale PATCH, a CSRF request or a retry fails the probe.
    with _relay(c, qa) as listener:
        require(rotation.activity() == identity, "M203 — formular recreat înainte de confirmare.")
        confirmation()
        qa.actions.quiet(listener)
        c.dialog_button(SAVE)
        route = (base + "/members").lstrip("/")
        qa.actions.exchange(listener, "GET", route, 200)
        nodes = c.screen("Echipa s-a schimbat")
        require(any(n.get("text") == "Recitește lista înainte de a continua." for n in nodes),
                "M203 — lipsește îndrumarea după conflict.")
        m.capture("M203-conflict")
        qa.actions.quiet(listener)
        effective("conflict")
        c.dialog_button("Verifică")
        qa.actions.exchange(listener, "GET", route, 200)
        nodes = c.screen("Membri")
        require({c.TITLE, m.ROLE, "Proprietar"} <= {n.get("text") for n in nodes},
                "M203 — lipsesc membrii echipei după recitire.")
        denied_in_editor("M203-conflict-reloaded")
        qa.actions.quiet(listener)
        c.note("android-conflict", memberReads=2, writes=0, automaticRetries=0)
    effective("reloaded")

    c.step("M203 · drepturi recitite după repornire, înainte de curățare")
    m.open_team(restart=True)
    denied_in_editor("M203-conflict-restored")
    effective("restarted")
    for title in ("Drepturi în echipă", "Echipă", "Mai mult"):
        c.back()
        c.screen(title)
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    m.login.welcome()
    m.login.qa.no_saved_session()
    effective("logout")
    c.note("verified-before-cleanup", versions=[version, version + 1], bothActive=True, logout=True)


def exercise(owner, viewer, user, initial, *, race=False):
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    scope = qa.api._request(owner, base + "/bootstrap")
    actor = scope["membership"]
    before = qa.api._request(owner, base + "/members")
    root, = before["members"]
    require(not before["invitations"] and root["userId"] != user and scope["subscription"]["plan"] == "FREE"
            and {"team.read", "team.invite", "team.update_role", "team.remove", READ, WRITE}
            <= set(actor["capabilities"]), "M203 — echipă inițială, plan sau permisiuni incompatibile.")

    def check_owner(data):
        require(fixture.check_member(data, root["userId"], m.local.EMAIL, "couple_owner", actor) == root["version"],
                "M203 — apartenența proprietarului s-a schimbat.")

    check_owner(before)
    try:
        scenario(owner, viewer, user, initial, base, check_owner)
    finally:
        # Also covers a pending invitation or acceptance interrupted before obtaining the membership ID.
        original = sys.exc_info()[1]
        cleanup_audit.update(attempted=True, scenarioPassed=original is None)
        try:
            remove_test_viewer(qa, owner, base, m.COLLEAGUE, user)
            final = qa.api._request(owner, base + "/members")
            check_owner(final)
            require(len(final["members"]) == 1 and not final["invitations"]
                    and not qa.api._request(viewer, "/workspaces"), "M203 — acces rămas după curățare.")
            m.forbidden(viewer, base + "/bootstrap")
            m.forbidden(viewer, base + "/guests")
            cleanup_audit.update(verified=True, ownerOnly=True, pendingInvitations=0, bootstrap=403, guestList=403)
        except (Exception, SystemExit, KeyboardInterrupt) as exc:
            cleanup_audit.update(error=type(exc).__name__, frames=frames(exc))
            if original is None:
                raise


def frames(exc):
    return [(Path(frame.filename).name, frame.lineno) for frame in traceback.extract_tb(exc.__traceback__)]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-rights-conflict.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    m.exercise = exercise
    try:
        require(not qa.private_env(), "M203 — sunt necesare două conturi sintetice cu Mailpit local.")
        m.run()
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        c.note("failure", error=type(exc).__name__, frames=frames(exc))
        print("FAIL M203", c.stage, type(exc).__name__, frames(exc), flush=True)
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
    print("PASS M203 · confirmare veche blocată, lista refuzată după repornire, acces retras la curățare.")
