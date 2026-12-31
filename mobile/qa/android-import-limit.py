#!/usr/bin/env python3
"""M187–189 · PLUS rejects 201 new participants without committing any row."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
from time import monotonic, sleep
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("guest_import", Path(__file__).with_name("android-import-flow.py"))
flow = module_from_spec(spec)
spec.loader.exec_module(flow)
runner, c, w, qa, require = flow.runner, flow.c, flow.w, flow.qa, flow.require
LIMIT_MESSAGE = "Limita de participanți ar fi depășită. Omite unele rânduri sau verifică abonamentul."
READY = ("201 gata de import", "Persoane noi · 201", "Înregistrări existente păstrate · 0")


def await_mapping(name):
    deadline = monotonic() + 115
    while monotonic() < deadline:
        nodes = c.rotation.snapshot()
        texts = {n.get("text", "").strip() for n in nodes if n.get("package") == c.local.PKG}
        if "Potrivește coloanele" in texts and "Se verifică…" not in texts:
            require({name, "201 rânduri", "Prenume", "Email"} <= texts, "Mapare sau fișier diferit.")
            return
        require(not texts.intersection({"Recitește", "Am înțeles", "AM ÎNȚELES", "Import indisponibil",
                                        "Import încheiat", "Acces restricționat", "Nu am putut procesa fișierul."}),
                "Importul nu a ajuns la verificare.")
        if "Verifică progresul" in texts and "Se verifică…" not in texts:
            flow.click("Verifică progresul")
        sleep(1)
    raise c.rotation.Failure("Prelucrarea fișierului nu a fost confirmată.")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require("guest.import" not in grants, "Spațiul inițial nu are drepturile așteptate.")
    grants = runner.test_plan(owner, base, "PLUS")
    require({"guest.import", "guest.read", "guest.read_pii", "workspace.billing.read"} <= grants,
            "Drepturi incomplete pentru verificarea cotei.")

    def unchanged():
        billing = qa.api._request(owner, base + "/billing")
        usage = billing["usage"]["MAX_GUESTS"]
        require(billing["subscription"]["plan"] == "PLUS" and usage["limit"] == 200 and usage["used"] == 0,
                "Plan sau consum diferit.")
        records = qa.api._request(owner, base + "/guests")
        groups = qa.api._request(owner, base + "/households")
        require(records["summary"]["totalGuests"] == 0 and not records["items"] and not groups["items"]
                and not records.get("nextCursor") and not groups.get("nextCursor"),
                "Importul a înscris persoane sau grupuri.")
        w.assert_empty(owner, base)
        c.note("readback", plan="PLUS", limit=200, used=0, guests=0, groups=0)

    def enter():
        w.restore()
        c.click("Participanți")
        c.screen("Cine participă?")
        c.click("Importă lista")
        w.wait_page(flow.PAGE, "Alege fișierul")

    c.step("M187 · fișier privat cu 201 de persoane, cotă PLUS de 200")
    unchanged()
    enter()
    # Two distinct people share a contact. Only an explicit row decision can
    # clear this warning again after a restart. No invitations are created.
    flow.CSV = ("Prenume,Email\n" + "".join(
        f"Persoana{i:03d},contact{max(i, 2):03d}@qa.test\n" for i in range(1, 202)
    )).encode("utf-8")
    with flow.local_table() as name:
        flow.select_file(name)
        await_mapping(name)
    flow.click("Verifică lista")
    w.wait_page("Verificare", "200 gata de import", "O posibilă dublură")
    flow.click("Rezolvă problemele")
    w.wait_page("Posibilă dublură", "Din fișier · rândul 3", "Persoana002")
    flow.click("Adaugă separat")
    w.wait_page("Verificare", *READY)
    flow.capture("before-limit")
    unchanged()

    c.step("M188 · refuzul importului peste cotă fără înscrieri parțiale")
    flow.click("Confirmă importul")
    nodes = c.screen("Confirmă importul")
    require(any(c.TITLE in node.get("text", "") and name in node.get("text", "")
                and "Persoane noi · 201" in node.get("text", "") for node in nodes),
            "Confirmarea privește alt eveniment, fișier sau număr de persoane.")
    c.dialog_button("Importă")
    c.screen(LIMIT_MESSAGE)
    flow.capture("limit-reached")
    c.dialog_button("Am înțeles")
    w.wait_page("Verificare", *READY)
    unchanged()

    c.step("M189 · decizia rămâne salvată după repornire și recitirea importului")
    enter()
    flow.click("Ultimul import")
    await_mapping(name)
    flow.click("Vezi verificarea curentă")
    nodes = w.wait_page("Verificare", *READY)
    require(not any(n.get("text") in {"O posibilă dublură", "Rezolvă problemele", "Import încheiat"}
                    for n in nodes), "Decizie pierdută sau import finalizat.")
    flow.capture("limit-restored")
    flow.click("Toate rândurile")
    w.wait_page("Toate rândurile", "Rândurile 1–30 din 201")
    flow.click("Rândul 3 · Persoana002")
    w.wait_page("Posibilă dublură", "Din fișier · rândul 3 · Selectată", "Decizie · Persoană nouă")
    flow.capture("decision-restored")
    unchanged()
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare: android-import-limit.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        c.rotation.tap = flow.tap
        runner.run(exercise, 1281)
        print("PASS M187–189 · cotă PLUS, 201 refuzate, zero înscrieri, decizie păstrată.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL import-limit", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
