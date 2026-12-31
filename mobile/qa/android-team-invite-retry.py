#!/usr/bin/env python3
"""M202–M203 · întrerupe citirea membrilor sau a contului la revenire, fără trimitere."""
from functools import partial
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import select
import signal
import socket
import sys
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_access_retry import drop_workspace_read
from android_resume_inflight import _relay

spec = spec_from_file_location("invite", Path(__file__).with_name("android-team-rotate.py"))
invite = module_from_spec(spec)
spec.loader.exec_module(invite)
m, c, qa, require = invite.m, invite.c, invite.qa, invite.require
rotation = m.rotation
foreground = m.team.load("android-expense-access")
foreground.c, foreground.login, foreground.rotation, foreground.local = c, m.login, rotation, m.local
HEADING = "Verificăm accesul"
WARNING = "Nu am putut verifica accesul. Încearcă din nou."
RETRY = "Încearcă din nou"


def hidden(nodes, identity):
    private = ("@", "token=", "://", c.TITLE, invite.INVITE, invite.RIGHTS, invite.ROLE,
               invite.SEND, "Verifică accesul", "Email", "Plan ·", m.ALLOW)
    require(nodes and rotation.activity() == identity and not any(
        word in node.get(key, "") for node in nodes for key in ("text", "content-desc", "hint", "state-description")
        for word in private) and not any(n.get("class") in ("android.widget.EditText", "android.widget.Spinner",
                                                           "android.widget.CheckBox") for n in nodes),
        "M202–M203 — schiță vizibilă înaintea confirmării accesului sau activitate schimbată.")


def drop_members(listener, base):
    # EOF only on this conference's authenticated GET. Do not invent a response,
    # forward a write or store any request bytes in the evidence directory.
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        with client.makefile("rb") as stream:
            require(stream.readline(512).startswith(f"GET /api/v1{base}/members HTTP/".encode()),
                    "M202–M203 — altă cerere la întrerupere.")
            cookie = None
            remaining = 32768
            while True:
                line = stream.readline(remaining + 1)
                remaining -= len(line)
                require(remaining >= 0 and line.endswith(b"\r\n"), "Antet incomplet.")
                if line == b"\r\n":
                    break
                if line[:7].lower() == b"cookie:":
                    require(cookie is None, "Sesiune duplicată.")
                    cookie = line[7:].strip()
            require(cookie and b"=" in cookie, "Sesiunea lipsește la recitirea membrilor.")
            return cookie


def retry(listener, base, frame):
    c.step(frame + " · revenire cu citirea echipei întreruptă după verificarea contului")
    activity = foreground.background()
    foreground.resume(activity)
    for path in ("workspaces", "me", base[1:] + "/bootstrap"):
        require(select.select([listener], [], [], 10)[0], "Reverificarea contului s-a oprit.")
        hidden(rotation.snapshot(), activity)
        qa.actions.exchange(listener, "GET", path, 200)

    def waiting():
        require(select.select([listener], [], [], 10)[0], "Lipsește cererea listei de membri.")
        nodes = rotation.snapshot()
        hidden(nodes, activity)
        require(any(n.get("text") in (HEADING, "Se verifică…") for n in nodes),
                "Starea de verificare a echipei lipsește.")

    waiting()
    cookie = drop_members(listener, base)
    dropped = 1
    # Android can transparently repeat a GET once on an unexpected EOF.
    if select.select([listener], [], [], 1.5)[0]:
        require(secrets.compare_digest(drop_members(listener, base), cookie), "Sesiune diferită la întrerupere.")
        dropped += 1
    # c.screen rejects all errors starting with „Nu am putut”. This one is expected.
    _, nodes = c.intents.wait_for(m.local, "TextView", WARNING, timeout=16)
    hidden(nodes, activity)
    ok = qa.actions.button(nodes, "Am înțeles")
    require(ok.get("resource-id") == "android:id/button1" and ok.get("enabled") == ok.get("clickable") == "true",
            "Dialogul de avertizare nu poate fi închis.")
    m.capture(frame + "-members-interrupted")
    c.dialog_button("Am înțeles")
    nodes = c.screen(HEADING)
    hidden(nodes, activity)
    button = qa.actions.button(nodes, RETRY)
    m.target(button, RETRY)
    m.capture(frame + "-members-retry")
    qa.actions.quiet(listener)
    c.note("members-interrupted", frame=frame, droppedReads=dropped, draftHidden=True)
    # TeamDraft already has a valid bootstrap. A manual retry reads the members only.
    rotation.tap(button)
    waiting()
    qa.actions.exchange(listener, "GET", base[1:] + "/members", 200, cookie=cookie)
    if frame == "M202":
        invite.form()
    else:
        nodes = invite.rights()
        require(any(n.get("content-desc") == "Plan · Editare · Restrânge" for n in nodes),
                "M203 — categoria Plan sau excepția nu a revenit.")
        m.checked(m.ALLOW, True)
    require(rotation.activity() == activity, "Reîncercarea a schimbat activitatea.")
    m.capture(frame + "-members-restored")
    qa.actions.quiet(listener)
    c.note("members-restored", frame=frame, sameSession=True, retries=1, status=200, exception=frame == "M203")


def bootstrap_retry(listener, base, frame):
    c.step(frame + " · întreruperea primei citiri a evenimentelor la revenire")
    activity = foreground.background()
    foreground.resume(activity)
    require(select.select([listener], [], [], 10)[0], "Lipsește reverificarea contului.")
    loading = rotation.snapshot()
    hidden(loading, activity)
    require(any(n.get("text") == "Se încarcă evenimentele…" for n in loading),
            "Lipsește protecția inițială a schiței.")
    cookie = drop_workspace_read(listener)
    dropped = 1
    if select.select([listener], [], [], 1.5)[0]:
        require(secrets.compare_digest(drop_workspace_read(listener), cookie), "Sesiune diferită la întrerupere.")
        dropped += 1

    def offline(nodes, *, busy=False):
        hidden(nodes, activity)
        action = "Se verifică…" if busy else RETRY
        button = qa.actions.button(nodes, action)
        require(sorted(" ".join(n.get("text").split()) for n in nodes if n.get("text"))
                == sorted(("Nu ai conexiune", "Verifică internetul și încearcă din nou.", action))
                and all(n.get("content-desc", "") in ("", "Sarbato") and not n.get("hint") for n in nodes)
                and button.get("enabled") == str(not busy).lower()
                and not any(n is not button and n.get("clickable") == "true" for n in nodes),
                "M041 — alte date sau comenzi vizibile la reîncercare.")
        if not busy:
            m.target(button, RETRY)
        return button

    button = offline(c.screen("Nu ai conexiune"))
    m.capture("M041-" + frame + "-offline")
    qa.actions.quiet(listener)
    c.note("workspace-interrupted", frame=frame, droppedReads=dropped, draftHidden=True)
    c.step("M041 · reverificarea contului și a echipei pentru " + frame)
    rotation.tap(button)
    root = base[1:]
    for label, route in (("events", "workspaces"), ("account", "me"), ("access", root + "/bootstrap")):
        require(select.select([listener], [], [], 10)[0], "Recitirea contului s-a oprit.")
        offline(rotation.snapshot(), busy=True)
        if label == "access":
            m.capture("M041-" + frame + "-waiting")
        qa.actions.exchange(listener, "GET", route, 200, cookie=cookie)
        c.note("workspace-retry-read", frame=frame, resource=label, status=200, draftHidden=True)

    # A missing checkpoint would open Home here. Distinguish it without
    # forwarding an unexpected request or recording the event identifier.
    require(select.select([listener], [], [], 10)[0], "Lipsește recitirea membrilor.")
    client, peer = listener.accept()
    with client:
        client.settimeout(5)
        if client.recv(128, socket.MSG_PEEK).startswith(f"GET /api/v1/{root}/dashboard ".encode()):
            c.note("unexpected-home", frame=frame, draftRestored=False)
            raise rotation.Failure("Reîncercarea a deschis Acasă în locul formularului.")
        waiting = rotation.snapshot()
        hidden(waiting, activity)
        require(any(n.get("text") in (HEADING, "Se verifică…") for n in waiting),
                "Formularul nu a rămas protejat până la recitirea membrilor.")
        qa.actions.exchange(SimpleNamespace(accept=lambda: (client, peer)), "GET", root + "/members",
                            200, cookie=cookie)
    if frame == "M202":
        invite.form()
    else:
        invite.expanded_plan(invite.rights())
        m.checked(m.ALLOW, True)
    require(rotation.activity() == activity, "Reîncercarea a schimbat activitatea.")
    m.capture(frame + "-bootstrap-restored")
    qa.actions.quiet(listener)
    c.note("workspace-retry-restored", frame=frame, sameSession=True, retries=1, members=200,
           roleRetained=True, exception=frame == "M203")


def exercise(owner, viewer, user, initial, *, race=False, retry=retry):
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    member = qa.api._request(owner, base + "/bootstrap")["membership"]
    require(member["roleTemplate"] == "couple_owner"
            and {"team.read", "team.invite", "task.write"} <= set(member["capabilities"])
            and qa.api._request(viewer, "/me")["user"]["id"] == user, "Conturi ori acces incorecte.")

    def unchanged():
        data = qa.api._request(owner, base + "/members")
        only, = data["members"]
        require(only["id"] == member["id"] and only["role"] == "couple_owner" and not data["invitations"]
                and not qa.api._request(viewer, "/workspaces") and qa.inbox(m.COLLEAGUE) == initial,
                "Invitație, acces sau mesaj neașteptat.")
        m.forbidden(viewer, base + "/bootstrap")

    unchanged()
    c.sign_in(c.TITLE)
    m.open_team()
    m.press(invite.INVITE)
    c.screen(invite.INVITE)
    c.fill("Email", m.COLLEAGUE)
    m.selected_role()
    selector, = [n for n in rotation.snapshot() if n.get("class") == "android.widget.Spinner"]
    rotation.tap(selector)
    option, _ = c.intents.wait_for(m.local, "CheckedTextView", invite.ROLE)
    rotation.tap(option)
    invite.form()
    with _relay(c, qa) as listener:
        retry(listener, base, "M202")
        unchanged()
        m.press("Verifică accesul")
        invite.rights()
        m.group("Plan", "Doar citire")
        rotation.tap(m.checked(m.ALLOW, False))
        m.checked(m.ALLOW, True)
        retry(listener, base, "M203")
        unchanged()
        c.step("M203 · verificare rezumat și anulare fără acordarea accesului")
        m.group("Plan", "Editare", False)
        m.press(invite.SEND)
        dialog = c.screen("Anulează", "Button")
        expected = [m.COLLEAGUE, invite.ROLE + " · " + c.TITLE, "Permite · " + m.ALLOW]
        require(any(n.get("text", "").splitlines() == expected for n in dialog), "Rezumatul nu corespunde.")
        c.dialog_button("Anulează")
        c.screen(invite.SEND, "Button")
        c.back()
        invite.form()
        qa.actions.quiet(listener)
    c.back()
    c.screen("Membri")
    unchanged()
    c.back()
    c.screen("Mai mult")
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    m.login.welcome()
    m.login.qa.no_saved_session()
    unchanged()
    c.note("verified", cancelled=True, invitations=0, messages=0, colleagueAccess=403, logout=True)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["bootstrap"]):
        sys.exit("android-team-invite-retry.py OUTPUT [bootstrap]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    m.exercise = partial(exercise, retry=bootstrap_retry) if sys.argv[2:] else exercise
    try:
        require(not qa.private_env(), "Sunt necesare două conturi sintetice și Mailpit local.")
        m.run()
        print("PASS M202–M203 · schiță ascunsă, apoi recuperată după recitirea echipei, fără invitație.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M202–M203", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
