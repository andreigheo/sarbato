#!/usr/bin/env python3
"""M057. Real local worker, deterministic fixture message, Android review and execution."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
SUBJECT = "AtelierLocal"
TASK = "PregatireAtelier"
REVISED = "PregatireSala"
MESSAGE = "Creeaza un task " + TASK
PROPOSAL = "Propunere de task"


def exercise(owner, *, apply_once=None):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"workspace.update", "copilot.read", "copilot.use", "copilot.review_proposals",
             "copilot.create_proposal", "copilot.approve_low_risk", "copilot.execute_proposals",
             "task.read", "task.write"} <= grants, "Acces incomplet.")
    workspace_id = str(UUID(base.split("/")[-1]))
    route = base + "/copilot"

    def read(path):
        return qa.api._request(owner, route + path)

    def tasks():
        return qa.api._request(owner, base + "/tasks")["items"]

    def local_only(settings):
        require(settings["workspaceId"] == workspace_id and settings["id"]
                and settings["memoryEnabled"] is False and settings["webResearchEnabled"] is False
                and settings["proactiveSuggestions"] is False, "Setările nu permit proba locală.")

    # The worker may request embeddings independently of its provider choice.
    # Disable memory on this new workspace and check persistence before any message.
    c.step("M057 · izolare în spațiul sintetic")
    initial = read("/settings")
    require(initial["workspaceId"] == workspace_id and initial["id"] is None
            and not read("/conversations")["items"] and not tasks(), "Spațiul nu este nou.")
    settings = qa.api._request(owner, route + "/settings", method="PATCH", csrf=qa.workspace.csrf(owner),
                               body={"version": initial["version"], "memoryEnabled": False,
                                     "webResearchEnabled": False, "proactiveSuggestions": False})
    local_only(settings)
    w.restore()
    w.enter_more()
    c.click("Asistent")
    w.wait_page("Asistent", "Nu ai încă nicio conversație.")
    c.fill("Subiectul conversației", SUBJECT)
    c.click("Începe o conversație")
    w.wait_page(SUBJECT, c.TITLE, "Trimite mesajul")
    conversation, = read("/conversations")["items"]
    conversation_id = str(UUID(conversation["id"]))
    path = "/conversations/" + conversation_id
    thread = read(path)
    require(thread["title"] == SUBJECT and thread["status"] == "active" and not thread["messages"]
            and not thread["proposals"], "Conversație neașteptată.")
    c.step("M057 · cerere deterministă unică prin API privat")
    # Never tap Android's send action here. It chooses mode=auto. Issue exactly
    # one fixed command using the deterministic contract, without context or web.
    local_only(read("/settings"))
    request = Request(qa.api._BASE + route + path + "/messages", method="POST",
                      headers={"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                               "Idempotency-Key": str(uuid4())},
                      data=json.dumps({"mode": "deterministic", "research": False, "content": MESSAGE}).encode())
    with owner.open(request, timeout=16) as response:
        require(response.status in (200, 201), "Mesaj neacceptat.")
        sent = json.load(response)["data"]
    require(sent["message"]["conversationId"] == sent["run"]["conversationId"] == conversation_id
            and sent["message"]["content"] == MESSAGE, "Mesajul nu corespunde.")
    run_id = str(UUID(sent["run"]["id"]))
    deadline = monotonic() + 70
    while True:
        run = read("/runs/" + run_id)
        require(run["conversationId"] == conversation_id and run["id"] == run_id, "Cerere diferită.")
        if run["status"] == "completed":
            break
        require(run["status"] in ("queued", "running") and monotonic() < deadline,
                "Workerul local nu a finalizat cererea.")
        sleep(1)
    require(run["provider"] == "deterministic" and run["model"] is None and run["fallbackUsed"] is False
            and run["webResearch"] is None and run["plan"] is None, "Procesare neașteptată.")
    row, = run["proposals"]
    proposal_id = str(UUID(row["id"]))
    require(row["title"] == PROPOSAL and row["runId"] == run_id, "Propunere diferită.")
    c.note("verified", provider="deterministic", research=False, memory=False)

    def verify(state, version, title):
        proposal = read("/proposals/" + proposal_id)
        require(proposal["id"] == proposal_id and proposal["runId"] == run_id
                and proposal["riskLevel"] == "low" and proposal["status"] == state
                and proposal["version"] == version, "Starea propunerii diferă.")
        action, = proposal["actions"]
        require(action["workspaceId"] == workspace_id and action["proposalId"] == proposal_id
                and action["actionType"] == "CREATE_TASK" and action["riskLevel"] == "LOW"
                and action["payload"]["title"] == title and action["payload"]["priority"] == "medium",
                "Acțiune sau destinație incorectă.")
        if state == "ready_for_review":
            require(not proposal["approvals"], "Aprobare prematură.")
        else:
            approval, = proposal["approvals"]
            require(approval["decision"] == "APPROVE" and approval["proposalVersion"] == 2,
                    "Versiune aprobată incorect.")
        if state != "executed":
            require(not proposal["executions"] and not tasks(), "Aplicare înainte de confirmare.")
            return
        execution, = proposal["executions"]
        resource, = execution["result"]["resources"]
        task, = tasks()
        require(execution["status"] == "COMPLETED" and resource["type"] == "Task"
                and resource["id"] == task["id"] and task["title"] == title
                and task["status"] == "not_started", "Resursa creată nu corespunde.")
        detail = qa.api._request(owner, base + "/tasks/" + str(UUID(task["id"])))
        require(detail["id"] == task["id"] and detail["title"] == title, "Sarcină negăsită.")
        return task["id"]

    verify("ready_for_review", 1, TASK)
    c.step("M057 · examinare și modificare exclusiv în propunere")
    c.back()
    w.wait_page("Asistent", c.TITLE)
    c.click(SUBJECT)
    c.click(PROPOSAL)
    w.wait_page(PROPOSAL, "De verificat · Versiunea 1", "Risc redus")
    c.capture("M057")
    c.click("Modifică sarcina propusă")
    c.screen("Sarcină propusă")
    field = c.controls("Titlu", editor=True)
    require(field.get("text") == TASK, "Titlu generat incorect.")
    c.rotation.tap(field)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(TASK)))
    c.fill("Titlu", REVISED)
    c.click("Salvează propunerea")
    c.screen("Actualizezi propunerea?")
    c.dialog_button("Salvează")
    w.wait_page(PROPOSAL, "De verificat · Versiunea 2")
    verify("ready_for_review", 2, REVISED)
    c.step("M057 · anulare și aprobare fără execuție")
    c.click("Aprobă propunerea")
    c.screen("Aprobi propunerea?")
    c.dialog_button("Anulează")
    verify("ready_for_review", 2, REVISED)
    c.click("Aprobă propunerea")
    c.dialog_button("Aprobă")
    w.wait_page(PROPOSAL, "Aprobată · Versiunea 3")
    verify("approved", 3, REVISED)
    c.step("M057 · execuție separată și deschiderea resursei")
    c.click("Aplică propunerea")
    c.screen("Aplici modificările în " + c.TITLE + "?")
    c.capture("execute-confirmation")
    c.dialog_button("Anulează")
    verify("approved", 3, REVISED)
    c.click("Aplică propunerea")
    if apply_once is None:
        c.dialog_button("Aplică")
        w.wait_page(PROPOSAL, "Aplicată · Versiunea 4")
    else:
        apply_once(base, proposal_id)
    task_id = verify("executed", 4, REVISED)
    c.click("Deschide sarcina")
    c.screen("Sarcină")
    c.screen(REVISED)
    c.capture("created-task")
    c.step("M057 · repornire și recitire fără execuție dublă")
    w.restore()
    w.enter_more()
    c.click("Asistent")
    c.click("Propunerile evenimentului")
    c.click(PROPOSAL)
    w.wait_page(PROPOSAL, "Aplicată · Versiunea 4")
    c.controls("Deschide sarcina")
    require(verify("executed", 4, REVISED) == task_id, "Sarcină diferită după repornire.")
    local_only(read("/settings"))
    require([m["role"] for m in read(path)["messages"]] == ["user", "assistant"],
            "Număr incorect de mesaje.")
    c.back()
    c.screen("Propunerile evenimentului")
    c.back()
    w.wait_page("Asistent", c.TITLE)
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
        print("PASS M057 propunere deterministă, aprobare, execuție și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M057", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
