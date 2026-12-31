"""M095–096. Only the synthetic organizer and the private workspace's own activity."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"workspace.read", "team.read"} <= grants, "Acces incomplet.")
    user, handle, _ = runner.current_fixture
    members = qa.api._request(owner, base + "/members")
    member, = members["members"]
    require(owner is handle and member["userId"] == user and not members["invitations"], "Alt membru.")
    w.restore()
    c.step("M094 · organizare și navigare")
    w.enter_more(c.TITLE, "Caută în eveniment")
    c.capture("M094")
    c.step("M095 · rol, cont și eveniment")
    c.click("Echipă")
    w.wait_page("Echipă", c.TITLE, "Membri", "Proprietar", member["name"] + " (tu)")
    c.capture("M095")
    c.click("Proprietar")
    c.screen("Rolul acestui cont nu poate fi modificat aici.")
    c.dialog_button("Am înțeles")
    w.wait_page("Echipă", "Membri", "Proprietar")
    c.back()
    w.more()
    c.step("M096 · două categorii în același eveniment")
    deadline = monotonic() + 40
    while True:
        rows = qa.api._request(owner, base + "/activity?limit=50")["items"]
        if {"onboarding", "workspace"} <= {row["category"] for row in rows}:
            break
        require(monotonic() < deadline, "Activitatea nu a ajuns la server.")
        sleep(1)
    summary = next(row["summary"] for row in rows if row["category"] == "workspace" and row["action"] == "created")
    ready = "Configurarea evenimentului este gata."
    c.click("Activitate")
    nodes = w.wait_page("Activitate", c.TITLE, summary, ready)
    c.capture("M096")
    icon, = [node for node in nodes if node.get("content-desc") == "Filtrează activitatea"]
    c.rotation.tap(icon)
    c.screen("Categoria activității")
    c.click("Eveniment")
    nodes = w.wait_page("Activitate", c.TITLE, summary, "Toate categoriile")
    require(not any(n.get("text") == ready for n in nodes), "Filtrul include altă categorie.")
    c.capture("category")
    c.click(summary)
    w.wait_page("Detalii activitate", summary, "Vezi aceeași categorie")
    c.back()
    w.wait_page("Activitate", summary, "Toate categoriile")
    c.click("Toate categoriile")
    w.wait_page("Activitate", summary, ready)
    w.restore()
    w.enter_more()
    c.click("Activitate")
    w.wait_page("Activitate", summary, ready)
    require(qa.api._request(owner, base + "/members") == members, "Modificare neașteptată a echipei.")
    w.assert_empty(owner, base)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise)
        print("PASS echipă, istoric, filtru, detalii și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL istoric", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
