#!/usr/bin/env python3
"""M178–179 · Concurrent draft changes on a private conference, 500 × 1058."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("rsvp_private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
HEIGHT = 1058
FORM, SAVE = "Formular RSVP", "Salvează schița"
COMPARE = "Compară formularul"
LOCAL = "Folosește valoarea de pe telefon pentru transport"
REMOTE = "Folosește valoarea de pe telefon pentru cazare"


def checked(label, expected, toggle=False):
    node = c.controls(label)
    require(node.get("checkable") == "true" and node.get("checked") == str(expected).lower()
            and node.get("enabled") == "true", "Opțiunea nu are starea așteptată.")
    if toggle:
        c.rotation.tap(node)
        checked(label, not expected)


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require({"rsvp.read", "rsvp.configure"} <= grants, "Acces incomplet la formular.")
    w.assert_empty(owner, base)
    endpoint = base + "/rsvp-form"

    def read():
        result = qa.api._request(owner, endpoint)
        require(base == "/workspaces/" + str(UUID(result["workspaceId"])) and result["published"] is None
                and result["draft"]["immutable"] is False and result["draft"]["publishedAt"] is None,
                "Formular din alt eveniment sau publicat.")
        return result

    def put(config, prior=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if prior is not None:
            headers["If-Match"] = str(prior["version"])
        request = Request(qa.api._BASE + endpoint, method="PUT", headers=headers,
                          data=json.dumps({"config": config}).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status == 200, "Schița de test nu s-a salvat.")
            written = json.load(response)["data"]
        require(written == read(), "Recitirea schiței este diferită.")
        return written

    def verify_change(before, after, key):
        require(after["id"] == before["id"] and after["version"] == before["version"] + 1
                and after["draft"]["id"] != before["draft"]["id"]
                and after["draft"]["versionNumber"] == before["draft"]["versionNumber"] + 1
                and after["draft"]["config"] == {**before["draft"]["config"], key: True},
                "Versiune incorectă sau modificări în afara opțiunii selectate.")

    def open_form(version):
        w.restore()
        w.enter_more()
        c.click("Destinatari și răspunsuri")
        w.wait_page("Distribuire", "Confirmări RSVP")
        c.click("Confirmări RSVP")
        return w.wait_page(FORM, c.TITLE, prefix=f"Schiță · {version} ")

    def check_summary(nodes):
        labels = {"Alegere meniu", "Transport", "Cazare"}
        visible = [node for node in nodes if node.get("text") in labels]
        require(len(visible) == 3 and {n.get("text") for n in visible} == labels and
                all(n.get("checkable") == n.get("checked") == n.get("enabled") == "true"
                    for n in visible), "Lipsesc opțiuni active din prima pagină.")

    c.step("M179 · opțiune locală pe formular nepublicat")
    first = put(dict(deadline=None, languages=["ro", "en"], transportQuestion=False,
                     accommodationQuestion=False, menuSelection=False, closedMessage="Test local"))
    require(first["draft"]["versionNumber"] == 1, "Schiță inițială neașteptată.")
    open_form(1)
    checked("Transport", False)
    checked("Cazare", False)
    c.click("Întrebare")
    w.wait_page("Întrebare nouă", "Ai nevoie de transport?")
    checked("Include în formular", False, toggle=True)
    c.capture("M179", HEIGHT)
    c.click("Aplică în formular")
    w.wait_page(FORM, c.TITLE)
    checked("Transport", True)
    checked("Cazare", False)
    require(read() == first, "Alegerea locală a scris în formular.")

    c.step("M178 · actualizare concurentă prin API și refuzul versiunii vechi")
    second = put(dict(first["draft"]["config"], accommodationQuestion=True), first)
    verify_change(first, second, "accommodationQuestion")
    c.click(SAVE)
    w.wait_page(COMPARE, "Transport", "Cazare")
    require(read() == second, "Versiunea veche a suprascris schimbarea concurentă.")
    checked(LOCAL, True)
    checked(REMOTE, False)
    c.capture("M178-conflict", HEIGHT)
    c.click("Deschide versiunea de pe server")
    c.screen("Renunți la copia locală?")
    c.dialog_button("Anulează")
    checked(LOCAL, True, toggle=True)
    checked(LOCAL, False, toggle=True)
    checked(REMOTE, False)
    c.step("M178 · altă modificare în timpul comparației")
    newer = put(dict(second["draft"]["config"], menuSelection=True), second)
    verify_change(second, newer, "menuSelection")
    c.click("Continuă editarea")
    w.wait_page(COMPARE, "Transport", "Alegere meniu")
    checked(LOCAL, True)
    checked("Folosește valoarea de pe telefon pentru alegere meniu", False)
    c.capture("M178-rebased", HEIGHT)
    require(read() == newer, "Recitirea a suprascris a doua modificare.")
    c.click("Continuă editarea")
    check_summary(w.wait_page(FORM, c.TITLE, prefix="Schiță · 3 "))
    c.capture("M178-merged", HEIGHT)
    require(read() == newer, "Combinarea a salvat fără confirmare.")

    c.step("M178 · salvare combinată și a doua salvare fără modificări")
    c.click(SAVE)
    c.screen("Schița a fost salvată.")
    c.dialog_button("Am înțeles")
    w.wait_page(FORM, c.TITLE, prefix="Schiță · 4 ")
    combined = read()
    verify_change(newer, combined, "transportQuestion")
    c.click(SAVE)
    c.screen("Nu există modificări de salvat.")
    c.capture("M178-unchanged", HEIGHT)
    c.dialog_button("Am înțeles")
    require(read() == combined, "Salvarea identică a creat o versiune nouă.")
    c.step("M178 · recitire după repornire")
    check_summary(open_form(4))
    c.capture("M178-restored", HEIGHT)
    require(read() == combined and qa.api._request(owner, base + "/invitation-site") is None
            and not qa.api._request(owner, base + "/invitation-recipients")["items"]
            and not qa.api._request(owner, base + "/campaigns")["items"],
            "Modificare neașteptată după repornire sau distribuire necerută.")
    c.note("verified-rsvp", draft=combined["draft"]["versionNumber"], staleRejected=True, secondChange=True,
           merged=True, unchanged=True, restarted=True, published=False)
    c.step("M178 · trei opțiuni confirmate după repornire")
    runner.login.stop_localqa()
    c.launch()
    w.rotation.tap(runner.login.welcome())
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-rsvp-conflict.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M178–179 · conflict RSVP, combinare, salvare identică și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL conflict RSVP", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
