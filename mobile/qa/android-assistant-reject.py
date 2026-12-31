#!/usr/bin/env python3
"""M057. Real local worker, deterministic fixture message, Android rejection without execution."""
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
REASON = "DejaOrganizat"
MESSAGE = "Creeaza un task " + TASK
PROPOSAL = "Propunere de task"


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"workspace.update", "copilot.read", "copilot.use", "copilot.review_proposals",
             "copilot.create_proposal",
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

    def verify(state, version):
        proposal = read("/proposals/" + proposal_id)
        require(proposal["id"] == proposal_id and proposal["runId"] == run_id
                and proposal["riskLevel"] == "low" and proposal["status"] == state
                and proposal["version"] == version, "Starea propunerii diferă.")
        action, = proposal["actions"]
        require(action["workspaceId"] == workspace_id and action["proposalId"] == proposal_id
                and action["actionType"] == "CREATE_TASK" and action["riskLevel"] == "LOW"
                and action["payload"]["title"] == TASK and action["payload"]["priority"] == "medium",
                "Acțiune sau destinație incorectă.")
        require(not proposal["executions"] and not tasks(), "Sarcină creată fără acord.")
        if state == "ready_for_review":
            require(not proposal["approvals"], "Decizie prematură.")
        else:
            review, = proposal["approvals"]
            require(review["proposalId"] == proposal_id and review["workspaceId"] == workspace_id
                    and review["reviewerId"] == runner.current_fixture[0] and review["reason"] == REASON
                    and review["decision"] == "REJECT" and review["proposalVersion"] == 1,
                    "Decizia salvată nu corespunde propunerii și motivului.")
        return proposal

    def open_list():
        w.wait_page("Asistent", c.TITLE)
        c.click("Propunerile evenimentului")
        w.wait_page("Propunerile evenimentului", PROPOSAL, "De verificat sau aplicat")

    def confirm_dialog():
        c.click("Respinge")
        nodes = c.screen("Respingi propunerea?")
        expected = (f"{PROPOSAL} · versiunea 1\n{c.TITLE} · risc redus\n"
                    f"Sarcină · {TASK}\nFără termen · Neatribuită")
        require(any(node.get("text", "").split() == expected.split() for node in nodes),
                "Rezumat incorect la respingere.")

    def inspect_rejected():
        nodes = w.wait_page(PROPOSAL, "Respinsă · Versiunea 2", "Risc redus")
        c.inspect_controls(("Respinsă · versiunea 1", "Propunerea a fost respinsă."), nodes)
        texts = [n.get("text", "") for n in nodes + list(c.rotation.snapshot())]
        require(any(REASON in text.split() for text in texts), "Motivul respingerii lipsește.")
        require(not {"Aprobă propunerea", "Respinge", "Aplică propunerea", "Deschide sarcina",
                     "Modifică sarcina propusă"}.intersection(texts), "Acțiuni după respingere.")

    initial_proposal = verify("ready_for_review", 1)
    c.step("M057 · anularea respingerii păstrează propunerea și motivul")
    c.back()
    open_list()
    c.click(PROPOSAL)
    w.wait_page(PROPOSAL, "De verificat · Versiunea 1", "Risc redus")
    c.capture("M057")
    c.fill("Motiv, opțional", REASON)
    confirm_dialog()
    c.capture("cancel-rejection")
    c.dialog_button("Anulează")
    require(c.controls("Motiv, opțional", editor=True).get("text") == REASON, "Motiv pierdut la anulare.")
    require(verify("ready_for_review", 1) == initial_proposal, "Anularea a schimbat propunerea.")
    c.step("M057 · respingere fără aplicare")
    confirm_dialog()
    c.dialog_button("Respinge")
    inspect_rejected()
    c.capture("rejected")
    rejected = verify("rejected", 2)
    require(rejected["actions"] == initial_proposal["actions"], "Acțiune modificată la respingere.")
    c.step("M057 · repornire, filtrul de verificare și recitirea deciziei")
    w.restore()
    w.enter_more()
    c.click("Asistent")
    open_list()
    c.click("De verificat sau aplicat")
    nodes = w.wait_page("Propunerile evenimentului", "Toate propunerile recente",
                        "Nu există propuneri în această listă.")
    require(not any(n.get("text") == PROPOSAL for n in nodes), "Propunere respinsă încă de verificat.")
    c.capture("pending-empty")
    c.click("Toate propunerile recente")
    w.wait_page("Propunerile evenimentului", PROPOSAL, "De verificat sau aplicat")
    c.click(PROPOSAL)
    inspect_rejected()
    require(verify("rejected", 2) == rejected, "Decizie schimbată după repornire.")
    c.note("verified", status="rejected", version=2, reviews=1, tasks=0, executions=0)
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
        print("PASS M057 propunere deterministă, anulare, respingere și recitire fără sarcini noi.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M057", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
