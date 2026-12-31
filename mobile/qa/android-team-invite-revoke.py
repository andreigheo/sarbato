#!/usr/bin/env python3
"""M202–M203 · android-team-invite-revoke.py OUTPUT · localQa 500×1057, Mailpit local."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import select
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
from android_access_retry import drop_workspace_read
from android_resume_inflight import _relay

spec = spec_from_file_location("retry", Path(__file__).with_name("android-team-invite-retry.py"))
retry = module_from_spec(spec)
spec.loader.exec_module(retry)
m, c, qa, require = retry.m, retry.c, retry.qa, retry.require
invite, foreground, rotation = retry.invite, retry.foreground, retry.rotation
local, login = m.local, m.login
fixture = m.team.load("android-team-loss")
# The owner, delegate and uninvited recipient must use one instance of the
# runner, including its private service, addresses, session and audit.
fixture.m, fixture.c, fixture.qa = m, c, qa
fixture.local, fixture.login, fixture.rotation, fixture.require = local, login, rotation, require
GRANT = "team.invite"


def draft():
    m.press(invite.INVITE)
    c.screen(invite.INVITE)
    c.fill("Email", m.COLLEAGUE)
    m.selected_role()
    selector, = [n for n in rotation.snapshot() if n.get("class") == "android.widget.Spinner"]
    rotation.tap(selector)
    option, _ = c.intents.wait_for(local, "CheckedTextView", invite.ROLE)
    rotation.tap(option)
    invite.form()
    m.press("Verifică accesul")
    invite.rights()
    m.group("Plan", "Doar citire")
    rotation.tap(m.checked(m.ALLOW, False))
    m.checked(m.ALLOW, True)
    invite.expanded_plan(invite.rights())
    c.note("draft", familyRole=True, taskWrite=True, sendTapped=False)


def waiting(listener, identity, *markers):
    require(select.select([listener], [], [], 12)[0], "Lipsește reverificarea accesului.")
    nodes = rotation.snapshot()
    retry.hidden(nodes, identity)
    require(any(n.get("text") in markers for n in nodes)
            and not any(m.COLLEAGUE.split("@")[0] in n.get(key, "") for n in nodes
                        for key in ("text", "content-desc", "hint", "state-description")),
            "Lipsește protecția destinatarului în timpul verificării.")


def interrupted(listener, identity):
    # Close only the authenticated account GET, including Android's optional
    # transport retry. Hold the session in RAM and never log HTTP data.
    waiting(listener, identity, "Se încarcă evenimentele…")
    cookie = drop_workspace_read(listener)
    dropped = 1
    if select.select([listener], [], [], 1.5)[0]:
        require(secrets.compare_digest(drop_workspace_read(listener), cookie), "Altă sesiune la recitire.")
        dropped += 1
    nodes = c.screen(foreground.OFFLINE)
    retry.hidden(nodes, identity)
    require(sorted(" ".join(n.get("text").split()) for n in nodes if n.get("text"))
            == sorted((foreground.OFFLINE, foreground.RETRY, "Verifică internetul și încearcă din nou."))
            and all(n.get("content-desc", "") in ("", "Sarbato") and not n.get("hint") for n in nodes),
            "M041 — au rămas informații din invitație.")
    button = qa.actions.button(nodes, foreground.RETRY)
    m.target(button, foreground.RETRY)
    qa.actions.quiet(listener)
    c.note("offline", droppedReads=dropped, draftHidden=True)
    return cookie, button


def restore(listener, base, identity, *, offline, allowed, verify):
    foreground.resume(identity)
    cookie = None
    if offline:
        cookie, button = interrupted(listener, identity)
        verify("offline")
        rotation.tap(button)
    for path in ("workspaces", "me", base[1:] + "/bootstrap"):
        waiting(listener, identity, "Se verifică…" if offline else "Se încarcă evenimentele…")
        qa.actions.exchange(listener, "GET", path, 200, cookie=cookie)
    if allowed:
        waiting(listener, identity, retry.HEADING, "Se verifică…")
        qa.actions.exchange(listener, "GET", base[1:] + "/members", 200, cookie=cookie)
        invite.expanded_plan(invite.rights())
        m.checked(m.ALLOW, True)
        require(rotation.activity() == identity, "Activitate schimbată la recuperarea schiței.")
        qa.actions.quiet(listener)
        verify("restored")
        c.note("restored", afterMembers=True, sameActivity=True, sameSession=True, taskWrite=True)
        return

    # The fresh bootstrap already lacks team.invite. No further member read,
    # token request or invitation write may be needed for this refusal.
    nodes = c.screen("Acces restricționat")
    fixture.hidden(nodes)
    labels = {n.get("text") for n in nodes}
    require(rotation.activity() == identity and {
        local.EMAIL, "Drepturile tale s-au schimbat. Modificarea nu a fost trimisă.",
        "Redeschide evenimentul pentru a vedea drepturile actuale.", "Înapoi la evenimente", "Schimbă contul"
    } <= labels and "Acest cont nu are acces la eveniment." not in labels,
            "M203 — activitate, cont sau explicație greșită pentru dreptul retras.")
    # Only the actor's account label is expected. Check accessibility text too.
    require(not any(n.get("class") in ("android.widget.EditText", "android.widget.CheckBox",
                                       "android.widget.Spinner") for n in nodes)
            and not any(marker in n.get(key, "").replace(local.EMAIL, "")
                        for n in nodes for key in ("text", "content-desc", "hint", "state-description")
                        for marker in ("@", m.COLLEAGUE.split("@")[0], invite.ROLE, invite.RIGHTS, invite.SEND,
                                       "Verifică accesul", "Plan ·", m.ALLOW, "token=", "://")),
            "M203 — date din schiță vizibile după retragere.")
    qa.actions.quiet(listener)
    verify("denied")
    c.note("denied", offline=offline, draftHidden=True, sameActivity=True, membershipActive=True)

    c.click("Înapoi la evenimente")
    for path in ("workspaces", "me"):
        qa.actions.exchange(listener, "GET", path, 200, cookie=cookie)
    nodes = c.screen(c.TITLE)
    require("Evenimentele mele" in {n.get("text") for n in nodes} and not rotation.fields(nodes)
            and not any(m.COLLEAGUE in n.get(k, "") for n in nodes for k in ("text", "content-desc", "hint")),
            "Eveniment pierdut sau destinatar încă vizibil.")
    qa.actions.quiet(listener)
    verify("events")


def exercise(owner, owner_id, base, actor, recipient, port):
    partner, user, _ = actor
    colleague, target_id, inbox = recipient
    initial = fixture.directory(owner, base, owner_id)
    root, = initial["members"]
    require(not initial["invitations"] and "team.update_role" in root["capabilities"]
            and qa.api._request(colleague, "/me")["user"]["id"] == target_id
            and len({owner_id, user, target_id}) == 3, "Conturi de test sau echipă incorecte.")
    # Only the setup invitation to the delegate is accepted. The third account
    # must stay outside the workspace throughout both revocations.
    delegated, messages = fixture.invite(owner, base, actor, local.EMAIL, fixture.PARTNER)
    key = str(UUID(delegated["id"]))
    standard = set(delegated["capabilities"])
    require({GRANT, "team.read", "task.write", "planning.read"} <= standard,
            "Rolul de coorganizator nu permite proba.")
    version = fixture.check_member(fixture.directory(owner, base, owner_id), user, local.EMAIL,
                                   fixture.PARTNER, delegated)
    allowed = True

    def verify(phase):
        data = fixture.directory(owner, base, owner_id)
        current, = [row for row in data["members"] if row["id"] == root["id"]]
        scope = qa.api._request(partner, base + "/bootstrap")
        ws, member = scope["workspace"], scope["membership"]
        expected = standard if allowed else standard - {GRANT}
        require(current["version"] == root["version"] and set(current["capabilities"]) == set(root["capabilities"])
                and base == "/workspaces/" + ws["id"] and ws["title"] == c.TITLE
                and ws["status"] == "active" and ws["eventType"] == "conference"
                and member["id"] == key and set(member["capabilities"]) == expected,
                "Proprietarul, evenimentul sau drepturile nu corespund.")
        for directory in (data, qa.api._request(partner, base + "/members")):
            require(len(directory["members"]) == 2 and not directory["invitations"]
                    and fixture.check_member(directory, user, local.EMAIL, fixture.PARTNER, member) == version,
                    "Invitație ori schimbare neașteptată în echipă.")
        require(qa.api._request(colleague, "/workspaces") == [] and qa.inbox(m.COLLEAGUE) == inbox
                and qa.inbox(local.EMAIL) == messages, "Destinatar adăugat sau mesaj suplimentar.")
        m.forbidden(colleague, base + "/bootstrap")
        c.note("effective", phase=phase, version=version, canInvite=allowed, members=2,
               invitations=0, newMail=0, recipientAccess=403)

    def change(enable):
        nonlocal version, allowed
        require(enable != allowed, "Schimbare redundantă a dreptului.")
        verify("before-change")
        overrides = [] if enable else [{"capability": GRANT, "effect": "deny"}]
        result = qa.api._request(owner, base + "/members/" + key, method="PATCH", csrf=qa.workspace.csrf(owner),
                                 body={"version": version, "capabilityOverrides": overrides})
        require(result["id"] == key and result["userId"] == user and result["version"] == version + 1
                and set(result["capabilities"]) == (standard if enable else standard - {GRANT}),
                "Schimbarea nu este limitată la dreptul de a invita.")
        version, allowed = version + 1, enable
        verify("changed")

    verify("initial")
    with rotation.reverse(port):
        c.sign_in(expected="Evenimentele mele")
        for offline in (False, True):
            if offline:
                # The previous rejection cleared the selected event and its draft.
                change(True)
            c.step("M202 · destinatar nou și rol de familie " + ("după refacerea dreptului" if offline else "inițial"))
            rotation.tap(m.row_for(c.TITLE, "event"))
            c.screen("PLANUL TĂU")
            c.click("Mai mult")
            c.screen("Mai mult")
            # Start guarding before the very first team request. No Android
            # writes may pass between opening the editor and leaving the event.
            with _relay(c, qa) as listener:
                try:
                    c.click("Echipă")
                    qa.actions.exchange(listener, "GET", base[1:] + "/members", 200)
                    c.screen("Membri")
                    draft()
                    qa.actions.quiet(listener)
                    verify("draft")
                    if not offline:
                        c.step("M203 · reîncercare cu drept valabil")
                        restore(listener, base, foreground.background(), offline=True, allowed=True, verify=verify)
                    c.step("M203 · retragere în fundal " + ("cu întrerupere și reluare" if offline else "cu revenire directă"))
                    identity = foreground.background()
                    change(False)
                    qa.actions.quiet(listener)
                    restore(listener, base, identity, offline=offline, allowed=False, verify=verify)
                    if offline:
                        c.click("Deconectare")
                        qa.actions.exchange(listener, "GET", "auth/csrf", 200)
                        qa.actions.exchange(listener, "DELETE", "auth/session", 204)
                        login.welcome()
                        login.qa.no_saved_session()
                        qa.actions.quiet(listener)
                        verify("logout")
                except (Exception, SystemExit, KeyboardInterrupt):
                    # The normal failure cleanup restores a direct route. Stop
                    # pending Android requests before that can happen.
                    login.stop_localqa()
                    try:
                        verify("failure")
                    except (Exception, SystemExit):
                        c.note("failure-readback-not-confirmed")
                    raise
    c.note("verified-before-cleanup", androidTeamWrites=0, revocations=2, recipientInvited=False, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        fixture.exercise = exercise
        fixture.run()
        print("PASS M203 · revenire cu acces, două retrageri, destinatar neinvitat, echipă curățată.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M203", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
