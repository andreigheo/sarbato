#!/usr/bin/env python3
"""A single organizer switches between two synthetic events with distinct task lists."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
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
SECOND = "AniversareLocala"
TASK = "ScenaConferinta"


def exercise(owner):
    c.sign_in()
    first, grants = w.prepare(owner)
    require({"task.write","task.read","planning.read"} <= grants, "Rol greșit.")
    req = Request(qa.api._BASE + "/workspaces", method="POST",
                  data=json.dumps(dict(title=SECOND,eventType="birthday")).encode(),
                  headers={"Content-Type":"application/json","Idempotency-Key":str(uuid4()),
                           "X-CSRF-Token":qa.workspace.csrf(owner)})
    with owner.open(req,timeout=12) as response:
        require(response.status == 201,"Al doilea eveniment nu a fost creat.")
        event = json.load(response)["data"]
    second = "/workspaces/" + str(UUID(event["id"]))
    require(second != first and event["title"] == SECOND and event["eventType"] == "birthday",
            "Al doilea eveniment nu este distinct.")
    w.restore()
    c.step("sarcină privată conferinței")
    c.click("Adaugă o sarcină")
    c.screen("Sarcină nouă")
    c.fill("Titlu",TASK)
    c.click("Creează sarcina")
    c.screen(TASK)
    c.back()
    w.home()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele",c.TITLE,SECOND)
    c.capture("two-events")
    c.click(SECOND)
    c.controls("PLANUL TĂU")
    require(not any(n.get("text") in (TASK,c.TITLE) for n in c.rotation.snapshot()),"Date vechi pe Acasă.")
    c.step("căutare în aniversare")
    menu = w.enter_more(SECOND, "Caută în eveniment")
    require(not any(c.TITLE in n.get("text", "") or TASK in n.get("text", "") for n in menu),
            "Datele conferinței apar în meniul aniversării.")
    c.click("Caută în eveniment")
    c.fill("Caută în eveniment",TASK)
    c.click("Caută")
    c.screen("Nu am găsit rezultate. Încearcă alt termen.")
    c.capture("empty-search")
    require(not qa.api._request(owner,second + "/tasks")["items"]
            and not qa.api._request(owner,second + "/search?q=" + TASK)["items"],"Date în al doilea spațiu.")
    w.assert_empty(owner,second)
    c.step("revenire în conferință după repornire")
    w.restore()
    w.enter_more()
    c.click("Caută în eveniment")
    c.fill("Caută în eveniment",TASK)
    c.click("Caută")
    c.screen("SARCINI")
    c.capture("positive-search")
    result, = [node for node in c.local.snapshot() if node.get("package") == c.local.PKG
               and node.get("class") == "android.widget.TextView" and node.get("text") == TASK]
    c.rotation.tap(result)
    c.screen("Sarcină")
    item, = qa.api._request(owner,first + "/tasks")["items"]
    require(item["title"] == TASK,"Sarcina a fost pierdută.")
    w.assert_empty(owner,first)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele",c.TITLE,SECOND)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise)
        print("PASS izolare evenimente, căutare și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL izolare", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
