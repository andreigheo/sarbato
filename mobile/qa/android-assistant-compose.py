#!/usr/bin/env python3
"""M057. Enter one message on Android, use the planning rules and leave the proposal untouched."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
from time import monotonic, sleep
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("draft", Path(__file__).with_name("android-calendar-draft.py"))
draft = module_from_spec(spec)
spec.loader.exec_module(draft)
runner, c, w, qa, require = draft.runner, draft.c, draft.w, draft.qa, draft.require
SUBJECT = "AtelierLocal"
TASK = "PregatireAtelier"
MESSAGE = "Creeaza un task " + TASK
RULES = "Folosește regulile de planificare"
WEB = "Permite căutarea pe internet"
SEND = "Trimite mesajul"
PROPOSAL = "Propunere de task"


def compose_form(message, by_rules, online=False):
    nodes = w.wait_page(SUBJECT, c.TITLE, "Mesaj", RULES, WEB, SEND)
    field, = c.rotation.fields(nodes)
    require(field.get("text", "") == message and field.get("enabled") == "true", "Conținut diferit în editor.")
    checks = {}
    for label, checked, enabled in ((RULES, by_rules, True), (WEB, online, not by_rules)):
        node, = [n for n in nodes if n.get("text") == label]
        require(node.get("class") == "android.widget.CheckBox" and node.get("checkable") == "true"
                and node.get("checked") == str(checked).lower() and node.get("enabled") == str(enabled).lower()
                and (not enabled or node.get("clickable") == "true"), "Opțiuni de procesare incorecte.")
        checks[label] = node
    return field, checks


def confirm_rules():
    compose_form(MESSAGE, True)
    c.click(SEND)
    dialog = c.screen("Trimiți mesajul?")
    expected = (c.TITLE + "\nCererea folosește din limita asistentului.\n"
                "Răspunsul va folosi regulile de planificare.")
    require(any(n.get("text", "").split() == expected.split() for n in dialog)
            and not any("serviciu AI" in n.get("text", "") or "poate căuta pe internet" in n.get("text", "")
                        or "Memoria asistentului" in n.get("text", "") for n in dialog),
            "Confirmarea nu garantează folosirea exclusivă a regulilor.")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    workspace = str(UUID(base.split("/")[-1]))
    require({"workspace.update", "copilot.read", "copilot.use", "copilot.create_proposal",
             "task.read", "task.write"} <= grants, "Drepturi incomplete.")
    route = base + "/copilot"

    def read(path):
        return qa.api._request(owner, route + path)

    def no_tasks():
        require(not qa.api._request(owner, base + "/tasks")["items"], "Sarcină creată fără aplicare.")

    c.step("M057 · configurarea privată a regulilor")
    w.assert_empty(owner, base)
    no_tasks()
    initial = read("/settings")
    require(initial["workspaceId"] == workspace and initial["id"] is None
            and not read("/proposals")["items"], "Spațiul nu este nou.")
    options = dict(memoryEnabled=False, webResearchEnabled=False, proactiveSuggestions=False)
    saved = qa.api._request(owner, route + "/settings", method="PATCH", csrf=qa.workspace.csrf(owner),
                            body={"version": initial["version"], **options})

    def isolated():
        settings = read("/settings")
        require(settings["workspaceId"] == saved["workspaceId"] == workspace
                and settings["id"] == saved["id"] and settings["id"]
                and settings["version"] == saved["version"]
                and all(settings[key] is False and saved[key] is False for key in options),
                "Setările private nu au fost confirmate.")

    isolated()
    w.restore()
    w.enter_more()
    c.click("Asistent")
    w.wait_page("Asistent", "Nu ai încă nicio conversație.")
    c.fill("Subiectul conversației", SUBJECT)
    c.click("Începe o conversație")
    field, _ = compose_form("", False)
    conversation, = read("/conversations")["items"]
    conversation_id = str(UUID(conversation["id"]))
    path = "/conversations/" + conversation_id
    original = read(path)
    require(original["title"] == SUBJECT and original["status"] == "active" and not original["messages"]
            and not original["proposals"], "Conversație existentă.")

    def unsent():
        isolated()
        require(read(path) == original and not read("/proposals")["items"], "Mesaj sau propunere înainte de acord.")
        no_tasks()

    c.step("M057 · schimbarea modului dezactivează și debifează căutarea")
    c.rotation.tap(field)
    sleep(.25)
    # Fixed literal fixture only. Android's input command translates %s into a space.
    c.local.shell("input", "text", "Creeaza%sun%stask%sPregatireAtelier")
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    _, checks = compose_form(MESSAGE, False)
    c.rotation.tap(checks[WEB])
    _, checks = compose_form(MESSAGE, False, online=True)
    c.rotation.tap(checks[RULES])
    confirm_rules()
    c.capture("rules-confirmation")
    c.dialog_button("Anulează")
    compose_form(MESSAGE, True)
    unsent()

    c.step("M057 · mesaj netrimis și reguli păstrate după HOME")
    identity = draft.background()
    unsent()
    draft.resume(identity)
    compose_form(MESSAGE, True)
    c.capture("M057-compose")
    unsent()
    c.step("M057 · confirmare unică exclusiv prin interfața Android")
    confirm_rules()
    unsent()
    c.dialog_button("Trimite")

    deadline = monotonic() + 70
    while True:
        thread = read(path)
        roles = [message["role"] for message in thread["messages"]]
        require(roles in ([], ["user"], ["user", "assistant"]) and monotonic() < deadline,
                "Cerere nefinalizată sau mesaje duplicate.")
        if len(roles) == 2:
            break
        sleep(1)
    sent, reply = thread["messages"]
    require(sent["conversationId"] == reply["conversationId"] == conversation_id
            and sent["content"] == MESSAGE and reply["content"].strip(), "Conversație incorectă.")
    proposal, = thread["proposals"]
    proposal_id = str(UUID(proposal["id"]))
    run_id = str(UUID(proposal["runId"]))
    run = read("/runs/" + run_id)
    require(run["id"] == run_id and run["conversationId"] == conversation_id and run["status"] == "completed"
            and run["provider"] == "deterministic" and run["model"] is None and run["fallbackUsed"] is False
            and run["webResearch"] is None and run["plan"] is None and run["proposals"] == [proposal],
            "Cerere diferită de regulile locale.")
    detail = read("/proposals/" + proposal_id)
    action, = detail["actions"]
    require(detail["id"] == proposal_id and detail["runId"] == run_id and detail["title"] == PROPOSAL
            and detail["status"] == "ready_for_review" and detail["version"] == 1
            and not detail["approvals"] and not detail["executions"] and action["workspaceId"] == workspace
            and action["proposalId"] == proposal_id and action["actionType"] == "CREATE_TASK"
            and action["payload"]["title"] == TASK, "Propunere incorectă sau aplicată.")
    c.step("M057 · răspuns și propunere fără aplicare")
    # After ten automatic polls the Android page offers a GET-only manual refresh.
    nodes = c.rotation.snapshot()
    if any(n.get("text", "").startswith("Verificarea automată s-a oprit.") for n in nodes):
        c.click("Verifică răspunsul")
    nodes = w.wait_page(SUBJECT, c.TITLE, "Tu", MESSAGE, "Asistent")
    c.capture("rules-answer")
    c.inspect_controls(("Detalii și feedback", "Propuneri", PROPOSAL), nodes)
    c.click(PROPOSAL)
    w.wait_page(PROPOSAL, "De verificat · Versiunea 1", "Risc redus")
    c.capture("M057")
    c.back()
    w.wait_page(SUBJECT, c.TITLE, "Tu", MESSAGE)
    c.back()
    w.wait_page("Asistent", c.TITLE)
    isolated()
    require(read(path) == thread and read("/proposals/" + proposal_id) == detail
            and [p["id"] for p in read("/proposals")["items"]] == [proposal_id],
            "Mesaj, răspuns sau propunere suplimentară.")
    no_tasks()
    c.note("verified", provider="deterministic", messages=2, proposals=1, tasks=0, memory=False, web=False)
    c.back()
    w.more()
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, height=1055)
        print("PASS M057 mesaj Android prin reguli, anulare, HOME și propunere fără aplicare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M057", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
