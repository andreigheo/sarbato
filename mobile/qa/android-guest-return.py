#!/usr/bin/env python3
"""Resume the same private guest invitation before and after the synthetic grant expires."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import signal
import sys
from time import monotonic, sleep
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("guest", Path(__file__).with_name("android-guest-flow.py"))
g = module_from_spec(spec)
spec.loader.exec_module(g)
w, c, qa, login, require = g.workspace, g.c, g.qa, g.login, g.require
local = c.local
HEIGHT = 1055
TARGET = local.PKG + "/ro.sarbato.mobile.InviteActivity"
EXPIRED = "Redeschide invitația"
CLOSE = "Închide"


def activity(resumed, expected=None):
    # Return only the ActivityRecord and task identifiers for the local guest.
    pattern = rb"ActivityRecord\{(\w+)\s+u\d+\s+" + re.escape(TARGET.encode()) + rb"\s+t(\d+)\b"
    deadline = monotonic() + 10
    while monotonic() < deadline:
        lines = local.shell("dumpsys activity activities | grep -F '" + TARGET + "' || true")
        front = set(re.findall(rb"(?:topResumedActivity|mResumedActivity|ResumedActivity)\s*[:=]\s*" + pattern, lines))
        stack = re.findall(rb"(?m)^[ \t]*(?:\*[ \t]+)?Hist\s*#\d+:\s*" + pattern, lines)
        if len(stack) == 1 and (expected is None or stack[0] == expected) and front == ({stack[0]} if resumed else set()):
            return stack[0]
        sleep(.25)
    raise c.rotation.Failure("Activitatea invitatului nu a ajuns în starea cerută.")


def instance(stopped, expected=None):
    # Filter dumpsys on device. Never serialize the Intent or its data.
    deadline = monotonic() + 10
    while monotonic() < deadline:
        lines = local.shell("dumpsys activity " + TARGET +
                            " | grep -E '^ *ACTIVITY |Local Activity |mStopped=|mResumed=' || true")
        pid = re.findall(rb"\bpid=(\d+)", lines)
        instances = re.findall(rb"Local Activity ([0-9a-fA-F]+) State:", lines)
        if len(pid) == len(instances) == 1 and (b"mStopped=true" if stopped else b"mStopped=false") in lines \
                and (b"mResumed=false" if stopped else b"mResumed=true") in lines:
            identity = (pid[0], instances[0])
            require(expected is None or identity == expected, "Procesul sau instanța invitației s-a schimbat.")
            return identity
        sleep(.2)
    raise c.rotation.Failure("Starea activității invitației nu a fost confirmată.")


def exercise(owner, user_id, *, draft=False):
    # Use the normal recoverable Forum marker produced by workspace.prepare.
    c.TITLE = "Forum" + g.secrets.token_hex(4)
    base, household, people, recipient, version, link = g.fixture(owner)
    invitation = g.public_read(link, "invitation")
    event, = invitation["events"]
    require(invitation["household"]["id"] == household and invitation["invitation"]["baseVersionId"] == version
            and event["title"] == w.SESSION and event["rsvpEnabled"] is True, "Invitație incorectă.")
    secret = link.split("token=", 1)[1]
    frame = "M071" if draft else "M070"
    answers = dict(zip(g.NAMES, ("Particip", "Nu particip")))

    def audit(expired=False):
        group, = qa.api._request(owner, base + "/rsvp-dashboard")["items"]
        entry, = qa.api._request(owner, base + "/invitation-recipients")["items"]
        require(group["householdId"] == household and {p["guestId"] for p in group["members"]} == set(people)
                and group["submission"] is None and entry["id"] == recipient and entry["rsvpCompletedAt"] is None
                and entry["householdId"] == household and entry["invitationVersionId"] == version
                and [row["channel"] for row in entry["activeLinks"]] == ([] if expired else ["MANUAL"])
                and not qa.api._request(owner, base + "/campaigns")["items"], "Grup, RSVP sau campanii modificate.")
        if draft and not expired:
            data = g.public_read(link, "rsvp/bootstrap")
            rsvp = data["rsvp"]
            require(data["allowEdits"] and data["household"]["id"] == household
                    and [row["id"] for row in data["household"]["members"]] == people
                    and rsvp["submissionId"] is None and rsvp["version"] == 1 and not rsvp["responses"],
                    "Schița a fost trimisă sau formularul s-a schimbat.")

    def clean(nodes, private=False):
        forbidden = [secret, "token=", "://"]
        if private:
            forbidden += [g.GROUP, c.TITLE, w.SESSION, *g.NAMES, *people, household, recipient, version,
                          "Programul zilei", "Confirmă prezența", "Ghidul zilei", "Vezi programul"]
            if draft:
                forbidden += ["Cine vine?", "Trimite răspunsul", "Răspuns trimis", "Trimiți răspunsul?"]
                require(not any(n.get("class") in ("android.widget.RadioButton", "android.widget.EditText")
                                for n in nodes), "Câmpuri RSVP vizibile după expirare.")
        require(not any(value.casefold() in n.get(key, "").casefold()
                        for n in nodes for key in ("text", "content-desc", "hint") for value in forbidden),
                "Conținut privat expus.")

    def cover():
        nodes = c.screen("Pentru " + g.GROUP)
        clean(nodes)
        c.inspect_controls((c.TITLE, "Programul zilei"), nodes)
        clean(c.rotation.snapshot())

    def inspect_draft():
        nodes = w.wait_page("Cine vine?", g.GROUP, *g.NAMES)
        clean(nodes)
        expected = {f"{name} · {w.SESSION} · {choice}": str(choice == selected).lower()
                    for name, selected in answers.items() for choice in ("Particip", "Nu particip", "Nu știu încă")}
        radios = [n for n in nodes if n.get("class") == "android.widget.RadioButton"]
        require(len(radios) == len(expected) and all(n.get("enabled") == n.get("checkable") == "true" for n in radios)
                and {n.get("content-desc"): n.get("checked") for n in radios} == expected
                and not {"Răspuns trimis", "Trimiți răspunsul?"}.intersection(n.get("text") for n in nodes),
                "Selecția individuală a răspunsurilor nu s-a păstrat.")

    c.step("M070 · invitație privată accesată o singură dată")
    audit()
    g.share.private_share(link, allow_resume=True)
    cover()
    task = activity(True)
    identity = instance(False)
    g.capture("M070")
    require(g.public_read(link, "invitation")["interaction"]["invitationOpenedAt"], "Acces neînregistrat.")

    def background():
        local.shell("input", "keyevent", "KEYCODE_HOME")
        activity(False, task)
        instance(True, identity)

    def resume():
        # No second link delivery, launcher intent or forced activity recreation.
        activity(False, task)
        instance(True, identity)
        local.shell("am", "task", "focus", task[1].decode("ascii"))
        activity(True, task)
        instance(False, identity)

    if draft:
        c.step("M071 · două alegeri distincte fără trimitere")
        c.click("Confirmă prezența")
        c.screen("Cine vine?")
        for name, choice in answers.items():
            g.choose(name, choice)
        inspect_draft()
        g.capture("M071")
        audit()
    c.step(frame + " · revenire cu acces încă valabil")
    background()
    resume()
    if draft:
        inspect_draft()
        g.capture("M071-resumed")
        c.note("draft-resume", selected=2, submissions=0)
    else:
        cover()
    audit()
    c.note("valid-resume", same_instance=True)

    c.step(frame + " · expirarea accesului manual cu invitația în fundal")
    background()
    require(g.public_read(link, "invitation")["household"]["id"] == household,
            "Acces indisponibil înainte de expirare.")
    g.expire_fixture(user_id, base, household, recipient)
    for endpoint in ("invitation", "rsvp/bootstrap"):
        denied = g.public_read(link, endpoint, expired=True)
        require(not {"household", "invitation", "rsvp", "events"}.intersection(denied),
                "Date de grup returnate după expirare.")
    c.step(frame + " · revenire fără datele grupului după expirare")
    resume()
    deadline = monotonic() + 24
    while monotonic() < deadline:
        nodes = c.rotation.snapshot()
        clean(nodes, private=True)
        if {EXPIRED, CLOSE} <= {n.get("text") for n in nodes}:
            break
        sleep(.25)
    else:
        raise c.rotation.Failure("Lipsește refuzul accesului la revenire.")
    close = c.controls(CLOSE)
    require(close.get("class") == "android.widget.Button" and close.get("clickable") == "true",
            "Închiderea nu este accesibilă.")
    clean(c.rotation.snapshot(), private=True)
    g.capture("expired-on-return")
    c.note("expired-resume", same_instance=True, invitation=401, rsvp=401, group_visible=False)
    c.click(CLOSE)
    audit(expired=True)
    login.qa.no_saved_session()


def run(*, draft=False):
    require(not os.getenv("ADB_TRACE") and not qa.private_env() and g.HEIGHT == HEIGHT
            and g.share.PKG == local.PKG == "ro.sarbato.mobile.localqa"
            and g.share.local.SERIAL == local.SERIAL == "emulator-5580"
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL), "Profil localQa incorect.")
    w.installed_apk()
    with qa.private_api(journey=True):
        c.rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = c.rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, user_id, messages), c.rotation.reverse(port):
            try:
                exercise(owner, user_id, draft=draft)
                require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["draft"]):
        sys.exit("android-guest-return.py OUTPUT [draft]")
    draft = sys.argv[2:] == ["draft"]
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run(draft=draft)
        print("PASS M071 schiță păstrată la revenire și ascunsă după expirare, fără trimitere." if draft else
              "PASS M070 revenire în invitație, acces valid apoi expirat, fără RSVP.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M071" if draft else "FAIL M070", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
