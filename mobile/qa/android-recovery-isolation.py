#!/usr/bin/env python3
"""M042 · revenire fără rețea, sesiune expirată în fundal și două evenimente distincte."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
import android_recovery_expiry as expiry
from android_recovery_network import disconnected

spec = spec_from_file_location("generation", Path(__file__).with_name("android-generation-flow.py"))
generation = module_from_spec(spec)
spec.loader.exec_module(generation)
runner, c, w, qa, require = generation.runner, generation.c, generation.w, generation.qa, generation.require
CONFERENCE = "Atelier de iarnă"
LIST = "Evenimentele mele"
OFFLINE = "Nu ai conexiune"


def conference(owner):
    body = dict(title=CONFERENCE, eventType="conference", organizerName="Echipa Test")
    request = Request(qa.api._BASE + "/workspaces", method="POST", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "Conferința de control nu a fost creată.")
        event = json.load(response)["data"]
    require(event["title"] == CONFERENCE and event["eventType"] == "conference"
            and event["role"] == "couple_owner" and event["status"] == "active",
            "Conferința de control diferă.")
    base = "/workspaces/" + str(UUID(event["id"]))
    route = base + "/onboarding"
    initial = qa.api._request(owner, route)
    budget = dict(initial["budget"], currency="EUR", budget="12345.67", flexibility="strict")
    preferences = dict(initial["planningPreferences"], concern="ziua", notifFreq="important")
    request = Request(qa.api._BASE + route, method="PATCH",
                      data=json.dumps(dict(budget=budget, planningPreferences=preferences)).encode(),
                      headers={"Content-Type": "application/json", "If-Match": str(initial["version"]),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "Preferințele conferinței nu s-au salvat.")
        changed = json.load(response)["data"]
    require(changed["workspaceId"] == event["id"] and changed["budget"] == budget
            and changed["planningPreferences"] == preferences and changed["version"] == initial["version"] + 1,
            "Configurarea conferinței nu este cea așteptată.")
    return base, changed


def protected_retry():
    nodes = c.screen(OFFLINE)
    expected = {OFFLINE, "Verifică internetul și încearcă din nou.", expiry.RETRY}
    retry = qa.actions.button(nodes, expiry.RETRY)
    require(expected <= {n.get("text") for n in nodes} and not c.rotation.fields(nodes)
            and all(n.get(k, "").strip() in {"", "Sarbato", *expected}
                    for n in nodes for k in ("text", "content-desc", "hint"))
            and retry.get("clickable") == retry.get("enabled") == "true",
            "Date private vizibile sau reîncercare indisponibilă fără rețea.")
    return retry


def verify_proposal(nodes, rows):
    summary = f"Sarcini selectate · {sum(row['included'] for row in rows)} din {len(rows)}"
    choices = [(n.get("text"), n.get("checked")) for n in nodes if n.get("class") == "android.widget.CheckBox"]
    require(any(n.get("text") == summary for n in nodes)
            and choices == [(row["title"], str(row["included"]).lower()) for row in rows[:4]]
            and all(CONFERENCE not in n.get(k, "") for n in nodes for k in ("text", "content-desc")),
            "Selecția propunerii sau evenimentul diferă.")


def exercise(owner):
    c.step("M042 · generare unică prin reguli pentru nuntă")
    c.sign_in()
    wedding = generation.prepare(owner)
    original = qa.api._request(owner, wedding + "/onboarding")
    require(original["budget"]["currency"] == "RON" and original["budget"]["amount"] == 80000
            and original["planningPreferences"]["assistanceLevel"] == "guided",
            "Bugetul sau asistența pentru nuntă lipsesc.")
    w.restore()
    c.click(expiry.CARD)
    c.screen(expiry.CARD)
    consent = c.controls("Permite folosirea detaliilor evenimentului de către serviciul AI de planificare, dacă este disponibil")
    require(consent.get("class") == "android.widget.CheckBox" and consent.get("checked") == "false",
            "Lipsește opțiunea fără serviciu AI.")
    c.click("Generează planul")
    _, nodes = c.intents.wait_for(c.local, "TextView", expiry.PAGE, timeout=85)
    path = wedding + "/plan-proposals"
    proposal, = qa.api._request(owner, path)["items"]
    detail = path + "/" + str(UUID(proposal["id"]))
    saved = qa.api._request(owner, detail)
    rows = list(expiry.tasks(saved))
    require(saved["status"] == "ready_for_review" and saved["provider"] == "deterministic"
            and saved["version"] == proposal["version"] and saved["id"] == proposal["id"]
            and wedding == "/workspaces/" + saved["workspaceId"] and len(rows) >= 4
            and not qa.api._request(owner, wedding + "/tasks")["items"], "Propunere inițială incorectă.")
    verify_proposal(nodes, rows)
    w.restore()
    c.controls(expiry.CARD)

    def unchanged():
        require(qa.api._request(owner, path)["items"] == [proposal]
                and qa.api._request(owner, detail) == saved
                and qa.api._request(owner, wedding + "/onboarding") == original
                and qa.api._request(owner, other + "/onboarding") == comparison
                and not qa.api._request(owner, wedding + "/tasks")["items"]
                and not qa.api._request(owner, other + "/tasks")["items"]
                and not qa.api._request(owner, other + "/plan-proposals")["items"],
                "Configurare, propunere sau sarcini schimbate între evenimente.")
        c.note("M042-isolated-drafts", wedding="RON", conference="EUR", bothUnchanged=True)

    with disconnected(c):
        c.step("M042 · trimitere în fundal din recuperare")
        c.click(expiry.CARD)
        identity, = [n.get("text") for n in c.screen(expiry.RECOVERY)
                     if n.get("text", "").startswith(c.TITLE + " · ")]
        date = identity.removeprefix(c.TITLE + " · ")
        require(date and date[0].isdigit(), "Lipsește data nunții.")
        activity = c.rotation.activity()
        c.capture("M042-before-home")
        c.local.shell("input", "keyevent", "KEYCODE_HOME")
        c.sleep(2)
        state = c.local.shell("dumpsys", "activity", runner.login.roles.ENTRY)
        require(b"Local Activity " + activity[1] + b" State:" in state and b"mStopped=true" in state
                and b"mResumed=false" in state, "Activitatea nu este în fundal.")

        c.step("M042 · a doua activitate în cont și expirarea sesiunii Android")
        other, comparison = conference(owner)
        events = qa.api._request(owner, "/workspaces")
        require(len(events) == 2 and {"/workspaces/" + e["id"]: e["title"] for e in events}
                == {wedding: c.TITLE, other: CONFERENCE} and wedding != other
                and qa.api._request(owner, "/me")["user"]["email"] == c.local.EMAIL,
                "Alt cont sau altă pereche de evenimente.")
        unchanged()
        peer, target = expiry._sessions(qa, owner)
        qa.api._request(owner, "/me/sessions/" + target, method="DELETE", expected=204,
                        csrf=qa.workspace.csrf(owner))
        remaining, = qa.api._request(owner, "/me/sessions")
        require(remaining["id"] == peer and remaining["current"] is True, "Sesiune greșită după revocare.")
        c.rotation.port_free()
        require(b"Status: ok" in c.local.shell("am", "start", "-W", *runner.login.roles.LAUNCH)
                and c.rotation.activity() == activity, "Revenirea nu a păstrat activitatea.")
        protected_retry()
        c.capture("M042-offline-protected")
        c.note("M042-offline", protected=True, sameActivity=True, revoked=True, workspaces=2)

    c.step("M042 · reconectare și verificarea nunții selectate")
    c.rotation.tap(protected_retry())
    expiry._login(c, qa, activity, unchanged)
    nodes = w.wait_page(c.TITLE, "PLANUL TĂU", expiry.CARD)
    current, replacement = expiry._sessions(qa, owner)
    require(current == peer and replacement != target and all(CONFERENCE not in n.get(k, "")
            for n in nodes for k in ("text", "content-desc")), "Sesiune neschimbată sau alt eveniment.")
    c.capture("M042-wedding")
    c.back()
    w.wait_page(LIST, c.TITLE, CONFERENCE)
    c.click(CONFERENCE)
    nodes = w.wait_page(CONFERENCE, "PLANUL TĂU", "Participanți")
    forbidden = (c.TITLE, date, expiry.CARD, expiry.PAGE, expiry.RECOVERY, "Aplică planul", "Sarcini selectate",
                 "Invitația ta", "Publică invitația", *(row["title"] for row in rows))
    require(not any(marker in n.get(k, "") for n in nodes for k in ("text", "content-desc", "hint")
                    for marker in forbidden), "Date din nuntă sau cerere de invitație la conferință.")
    c.capture("M042-conference")
    w.assert_empty(owner, other)
    unchanged()
    c.step("M042 · revenire din conferință la propunerea nunții")
    c.back()
    w.wait_page(LIST, c.TITLE, CONFERENCE)
    c.click(c.TITLE)
    w.wait_page(c.TITLE, "PLANUL TĂU", expiry.CARD)
    c.click(expiry.CARD)
    verify_proposal(c.screen(expiry.PAGE), rows)
    c.capture("M042-returned-proposal")
    unchanged()
    c.failure_logout()
    runner.login.qa.no_saved_session()
    c.note("M042-isolated", replaced=True, unchanged=True, weddingProposals=1, conferenceProposals=0,
           tasks=0, invitation=False, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-recovery-isolation.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise)
        print("PASS M042 · revenire fără conexiune, sesiune expirată și două evenimente izolate.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M042", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
