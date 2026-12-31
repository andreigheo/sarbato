#!/usr/bin/env python3
"""M088 · Search a private contract and cancel DocumentsUI without selecting a file."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
import json
import re
import secrets
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("contract", Path(__file__).with_name("android-contract-flow.py"))
contract = module_from_spec(spec)
spec.loader.exec_module(contract)
runner, c, w, qa, require = contract.runner, contract.c, contract.w, contract.qa, contract.require
HEIGHT = 1055
PROVIDER = contract.review.PROVIDER
PROMPT = "Caută un contract"
ADD = "Adaugă un document contractual"
EMPTY = "Niciun contract nu corespunde căutării."
MISSING = "FurnizorInexistent"


def target(node):
    x, y, r, b = map(int, re.findall(r"-?\d+", node.get("bounds")))
    require(node.get("enabled") == node.get("clickable") == "true" and min(r-x, b-y) >= 60
            and 0 <= x < r <= 500 and 0 <= y < b <= HEIGHT - 30, "Țintă sub 48 dp sau decupată.")
    return x, y, r, b


def tab(nodes, active, other):
    def button(label):
        found, = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == label]
        return found

    selected, switch = button(active), button(other)
    require(selected.get("selected") == "true" and selected.get("enabled") == "false"
            and switch.get("selected") == "false", "Fila activă este incorectă.")
    target(switch)
    return switch


def field(nodes, query):
    editor, = c.rotation.fields(nodes)
    value = editor.get("text", "")
    require(value == query if query else value in ("", PROMPT) and PROMPT in (value, editor.get("hint")),
            "Textul din căutare nu corespunde.")
    return editor


def contract_row(nodes):
    row, = [n for n in nodes if n.get("clickable") == "true"
            and any(v.get("text") == PROVIDER for v in n.iter("node"))]
    return row


def listing(query=""):
    absent = query == MISSING
    nodes = w.wait_page("Contracte", ADD, "Documente", EMPTY if absent else PROVIDER)
    switch = tab(nodes, "Contracte", "Documente")
    editor = field(nodes, query)
    search, = [n for n in nodes if n.get("content-desc") == "Caută"]
    icon, = [n for n in nodes if n.get("class") == "android.widget.ImageButton" and n.get("content-desc") == ADD]
    button, = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == ADD]
    top, bottom = target(icon), target(button)
    lens, box = target(search), target(editor)
    require(top[0] > 350 and top[3] <= min(lens[1], box[1]) and lens[2] <= box[0]
            and bottom[1] >= HEIGHT * .80 and bottom[0] < 250 < bottom[2],
            "Acțiunile din antet, căutare sau subsol sunt deplasate.")
    labels = [n.get("text", "") for n in nodes]
    require(labels.count(EMPTY) == int(absent) and labels.count(PROVIDER) == labels.count("Schiță") == int(not absent),
            "Rezultate reziduale, duplicate sau lipsă.")
    if not absent:
        row = contract_row(nodes)
        bounds = target(row)
        require(target(switch)[3] <= bounds[1] and bounds[3] <= bottom[1]
                and any(v.get("text") == "Schiță" for v in row.iter("node")), "Rând contractual incorect.")
    c.note("contract-list", matches=int(not absent), filtered=bool(query), icon=top, button=bottom)
    return editor, icon, button, switch


def search(previous, query):
    editor, *_ = listing(previous)
    if previous:
        c.rotation.tap(editor)
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(previous)))
        editor = field(c.rotation.snapshot(), "")
    if query:
        x, y, r, b = target(editor)
        c.local.type_at((x+r)//2, (y+b)//2, query)
    nodes = c.rotation.snapshot()
    field(nodes, query)
    lens, = [n for n in nodes if n.get("content-desc") == "Caută"]
    target(lens)
    c.rotation.tap(lens)
    return listing(query)


def cancel_options():
    c.rotation.tap(contract_row(c.rotation.snapshot()))
    contract.overview(pdf=False)
    title = "Opțiuni contract"
    icon, = [n for n in c.rotation.snapshot() if n.get("class") == "android.widget.ImageButton"
             and n.get("content-desc") == title]
    bounds = target(icon)
    require(bounds[0] > 350 and bounds[3] < 160, "Opțiunile nu sunt în antet.")
    c.capture("M089-empty", HEIGHT)
    c.rotation.tap(icon)
    cancel, nodes = c.intents.wait_for(c.local, "Button", "Renunță", timeout=16)
    require(cancel.get("resource-id") == "android:id/button2" and cancel.get("clickable") == "true"
            and {title, "Istoricul contractului", "Reîncarcă"} <= {n.get("text") for n in nodes},
            "Dialogul contractului nu include istoricul sau renunțarea.")
    c.capture("M089-options", HEIGHT)
    c.rotation.tap(cancel)
    contract.overview(pdf=False)
    c.back()
    listing()
    c.note("options-cancelled", bounds=bounds, historyVisible=True)


def cancel_picker(node, origin, query=None):
    # Do not log filenames or capture DocumentsUI. Only send Back while the picker is present.
    c.rotation.tap(node)
    deadline = monotonic() + 26
    while not contract.storage.picker():
        require(monotonic() < deadline, "Selectorul nativ nu s-a deschis.")
        sleep(.35)
    c.note("documents-ui", origin=origin, opened=True)
    for _ in range(4):
        if not contract.storage.picker():
            break
        c.back()
        sleep(.5)
    require(not contract.storage.picker(), "Selectorul nativ nu s-a închis.")
    # Cancelling must restore the filtered list after revalidating the event.
    deadline = monotonic() + 26
    while monotonic() < deadline:
        labels = {n.get("text") for n in c.rotation.snapshot()}
        require(not labels.intersection({"Am înțeles", "Acces restricționat"}), "Eroare după anulare.")
        if query is None and {"Încarcă document", "Nu am găsit documente."} <= labels:
            c.note("picker-cancelled", origin=origin, returned="documents")
            return empty_documents()[0]
        if ADD in labels and PROVIDER in labels:
            c.note("picker-cancelled", origin=origin, returned="contracts")
            return listing(query)
        if c.TITLE in labels and "PLANUL TĂU" in labels:
            c.note("picker-cancelled", origin=origin, returned="home")
            raise c.rotation.Failure("Anularea a redeschis Acasă în locul listei de contracte.")
        sleep(.4)
    raise c.rotation.Failure("Ecran necunoscut după anulare.")


def empty_documents():
    label = "Încarcă document"
    nodes = w.wait_page("Documente", label, "Nu am găsit documente.", "Contracte")
    contracts = tab(nodes, "Documente", "Contracte")
    icon, = [n for n in nodes if n.get("class") == "android.widget.ImageButton" and n.get("content-desc") == label]
    button, = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == label]
    top, bottom = target(icon), target(button)
    require(top[0] > 350 and top[3] < 160 and bottom[1] >= HEIGHT * .80 and bottom[0] < 250 < bottom[2],
            "Încărcarea nu este accesibilă în antet și subsol.")
    c.note("documents-list", icon=top, button=bottom)
    return contracts, icon


def abandon_file(query):
    name = "QA" + secrets.token_hex(8) + ".pdf"
    with contract.storage.download(name, "application/pdf", contract.storage.sample_pdf()):
        _, _, button, _ = listing(query)
        c.rotation.tap(button)
        contract.storage.choose_file(name)
        deadline = monotonic() + 20
        while monotonic() < deadline:
            labels = {n.get("text") for n in c.rotation.snapshot()}
            if "Previzualizarea nu este disponibilă. Verifică fișierul ales înainte de salvare." in labels:
                c.dialog_button("Am înțeles")
                break
            if {"Document nou", name} <= labels:
                break
            sleep(.4)
        w.wait_page("Document nou", name)
        c.back()
        listing(query)
        c.capture("M088-abandoned-file", HEIGHT)


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PRO")
    require({"booking.read", "contract.read", "document.read", "document.write", "document.upload"} <= grants,
            "Acces insuficient la contracte sau documente.")
    address = "v" + secrets.token_hex(8) + "@qa.test"
    with qa.new_account(address, "Test9" + secrets.token_hex(12), "SERVICE_PROVIDER") as (vendor, uid, messages):
        c.step("M088 · contract privat pentru căutare")
        booking, organization, contract_id = contract.seed(owner, base, vendor, uid, address)
        route = base + "/contracts/" + contract_id
        workspace = base.split("/")[-1]

        def audit():
            row, = qa.api._request(owner, base + "/contracts")["items"]
            detail = qa.api._request(owner, route)
            version = detail["currentVersion"]
            require(row["id"] == detail["id"] == contract_id and detail["workspaceId"] == workspace
                    and detail["bookingId"] == booking and detail["vendorOrganizationId"] == organization
                    and detail["status"] == "DRAFT" and version["summary"] == contract.SUMMARY
                    and version["partySnapshots"]["vendor"]["displayName"] == PROVIDER
                    and not qa.api._request(owner, route + "/documents")["items"]
                    and not qa.api._request(owner, "/documents?workspaceId=" + workspace)["items"]
                    and qa.inbox(address) == messages, "Contract străin, document sau notificare neașteptată.")
            return row, detail

        initial = audit()
        w.restore()
        w.enter_more()
        c.click("Contracte")
        listing()
        c.capture("M088", HEIGHT)
        c.step("M088 · rezultat absent, apoi furnizor cu litere mici și ștergerea filtrului")
        search("", MISSING)
        c.capture("M088-empty", HEIGHT)
        query = PROVIDER.lower()
        _, icon, _, _ = search(MISSING, query)
        c.capture("M088-provider", HEIGHT)
        c.step("M088 · selector nativ din antet, fără alegerea unui fișier")
        _, _, button, _ = cancel_picker(icon, "header", query)
        c.capture("M088-after-header", HEIGHT)
        require(audit() == initial, "Anularea din antet a schimbat contractul.")
        c.step("M088 · selector nativ din subsol, fără alegerea unui fișier")
        cancel_picker(button, "footer", query)
        require(audit() == initial, "Anularea din subsol a schimbat contractul.")
        c.capture("M088-cancelled", HEIGHT)
        c.step("M088 · renunțare după alegerea unui PDF sintetic")
        abandon_file(query)
        require(audit() == initial, "Abandonarea documentului a schimbat contractul.")
        _, _, _, documents = search(query, "")
        c.capture("M088-restored", HEIGHT)
        c.step("M088 · Documente și revenire la Contracte")
        c.rotation.tap(documents)
        _, upload = empty_documents()
        c.capture("M088-documents", HEIGHT)
        contracts = cancel_picker(upload, "documents-header")
        c.capture("M090-cancelled", HEIGHT)
        c.rotation.tap(contracts)
        listing()
        c.capture("M088-return", HEIGHT)
        c.step("M089 · opțiuni cu istoric și renunțare fără acțiune")
        cancel_options()
        c.back()
        w.more()
        require(audit() == initial, "Navigarea a schimbat contractul.")
        w.assert_empty(owner, base)
        c.note("verified", contractUnchanged=True, documents=0, notifications=0, cancelled=3, abandoned=1)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-contract-search.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M088 și M090 · căutare, trei anulări și un PDF abandonat fără modificări.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M088", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
