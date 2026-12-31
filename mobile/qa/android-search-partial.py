#!/usr/bin/env python3
"""M055 · întreruperi separate la documente și solduri, cu același termen."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import secrets
import select
import signal
import socket
import sys
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_resume_inflight import _relay

spec = spec_from_file_location("ledger", Path(__file__).with_name("android-tab-budget.py"))
b = module_from_spec(spec)
spec.loader.exec_module(b)
c, w, qa, require, menu = b.c, b.w, b.qa, b.require, b.menu
FIELD, CLEAR, TERM = "Caută în eveniment", "Șterge căutarea", "Tran"
WARNING = "Nu am putut verifica documentele. Reîncearcă mai târziu."
ERROR = "Nu am putut încărca rezultatele. Verifică legătura la internet."
RETRY = "Reîncearcă căutarea"
VIEW = (0, 0, 500, 1025)


def interrupt(listener, path, *, cookie=None, bootstrap=None):
    # EOF only on the chosen authenticated GET, including Android's optional
    # transport retry. After the vault fails, bootstrap is a separate real GET.
    dropped = 0
    while True:
        if dropped and not bootstrap and not select.select([listener], [], [], 1.5)[0]:
            return cookie, dropped
        client, peer = listener.accept()
        with client:
            client.settimeout(4)
            if dropped and bootstrap and client.recv(128, socket.MSG_PEEK).startswith(b"GET /api/v1/workspaces/"):
                accepted = SimpleNamespace(accept=lambda: (client, peer))
                qa.actions.exchange(accepted, "GET", bootstrap, 200, cookie=cookie)
                return cookie, dropped
            require(dropped < 2, "Prea multe reluări ale citirii întrerupte.")
            with client.makefile("rb") as stream:
                require(stream.readline(512).startswith(f"GET /api/v1/{path} HTTP/".encode()),
                        "Altă cerere la întrerupere.")
                current = None
                remaining = 32768
                while True:
                    line = stream.readline(remaining + 1)
                    remaining -= len(line)
                    require(remaining >= 0 and line.endswith(b"\r\n"), "Antet incomplet.")
                    if line == b"\r\n":
                        break
                    if line[:7].lower() == b"cookie:":
                        require(current is None, "Sesiune duplicată.")
                        current = line[7:].strip()
                require(current and b"=" in current and (cookie is None or secrets.compare_digest(current, cookie)),
                        "Sesiune absentă sau diferită.")
                cookie = current
                dropped += 1


def check_page(nodes, *allowed):
    field, = c.rotation.fields(nodes)
    clear, = [n for n in nodes if n.get("content-desc") == CLEAR]
    labels = {"", "Înapoi", "Căutare", FIELD, CLEAR, "×", TERM, *allowed}
    require(field.get("text") == TERM and field.get("enabled") == "true"
            and all(n.get(k, "").strip() in labels for n in nodes for k in ("text", "content-desc", "hint")),
            "Termen schimbat sau date dintr-o stare anterioară.")
    menu.measure(clear, VIEW, b.BASE)


def balances(expected, *warnings):
    nodes = w.wait_page("Căutare", "PLĂȚI", *expected, *expected.values(), *warnings)
    check_page(nodes, "PLĂȚI", "De plată", "Achitată parțial", *warnings, *expected, *expected.values(),
               *("Rest de plată · " + value for value in expected.values()))
    for title, value in expected.items():
        row, = [n for n in nodes if n.get("clickable") == "true"
                and any(v.get("text") == title for v in n.iter("node"))]
        name, status, amount = [v for v in row.iter("node") if v.get("text")]
        require(name.get("text") == title and amount.get("text") == value
                and amount.get("content-desc") == "Rest de plată · " + value
                and status.get("text") == ("Achitată parțial" if title == "Tranșă Sală" else "De plată"),
                "Sold sau stare diferită de registru.")
        menu.measure(row, VIEW, b.BASE)
    return nodes


def exercise(owner):
    require(menu.ui.display() == b.BASE and not menu._access.bound(), "Alt profil de afișare.")
    base = b.seed(owner)
    initial = b.readback(owner, base)
    search = base[1:] + "/search?q=" + TERM
    docs = "documents?workspaceId=" + base.split("/")[-1] + "&search=" + TERM
    boot, schedules = base[1:] + "/bootstrap", base[1:] + "/payment-schedules"
    hits = qa.api._request(owner, "/" + search)["items"]
    expected = {s["name"]: b.money(s["amountMinor"] - s["paidMinor"]) for s in initial[2]}
    require(len(hits) == 3 and all(r["type"] == "payment_schedule" for r in hits)
            and {r["id"]: r["title"] for r in hits} == {s["id"]: s["name"] for s in initial[2]}
            and not qa.api._request(owner, "/" + docs)["items"], "Rezultate din afara probei de plată.")
    c.sign_in(expected=menu.events.LIST)
    w.wait_page(menu.events.LIST, c.TITLE, menu.WEDDING.display_date, menu.WEDDING.location)
    c.click(c.TITLE)
    menu.home(b.BASE)
    w.enter_more()
    c.click(FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(FIELD, TERM)
    with _relay(c, qa) as listener:
        c.step("M055 · documente indisponibile și trei solduri verificate")
        c.click("Caută")
        qa.actions.exchange(listener, "GET", search, 200)
        cookie, count = interrupt(listener, docs, bootstrap=boot)
        for path in (schedules, base[1:] + "/budget", boot):
            qa.actions.exchange(listener, "GET", path, 200, cookie=cookie)
        nodes = balances(expected, WARNING, RETRY)
        retry = qa.actions.button(nodes, RETRY)
        menu.measure(retry, VIEW, b.BASE)
        qa.actions.quiet(listener)
        b.capture(nodes, "M055-documents-interrupted.png", b.BASE)
        b.record("documents-interrupted", droppedReads=count, balances=len(expected), termKept=True)

        c.step("M055 · reîncercare fără editare și întreruperea citirii soldurilor")
        menu.tap(retry)
        for path in (search, docs, boot):
            qa.actions.exchange(listener, "GET", path, 200, cookie=cookie)
        _, count = interrupt(listener, schedules, cookie=cookie)
        nodes = w.wait_page("Căutare", ERROR, RETRY)
        check_page(nodes, ERROR, RETRY)
        retry = qa.actions.button(nodes, RETRY)
        menu.measure(retry, VIEW, b.BASE)
        qa.actions.quiet(listener)
        b.capture(nodes, "M055-payments-interrupted.png", b.BASE)
        b.record("payments-interrupted", droppedReads=count, balances=0, termKept=True)

        c.step("M055 · reîncercare explicită, aceeași sesiune și aceleași tranșe")
        menu.tap(retry)
        for path in (search, docs, boot, schedules, base[1:] + "/budget", boot):
            qa.actions.exchange(listener, "GET", path, 200, cookie=cookie)
        nodes = balances(expected)
        qa.actions.quiet(listener)
        b.capture(nodes, "M055-partial-recovered.png", b.BASE)
        b.record("recovered", balances=len(expected), warnings=0, termKept=True, manualRetries=2, writes=0)
    c.back()
    menu.tap(menu.navigation(w.more(), menu.MORE, b.BASE)[1][menu.HOME])
    menu.home(b.BASE)
    c.back()
    w.wait_page(menu.events.LIST, c.TITLE)
    require(b.readback(owner, base) == initial, "Registru modificat în timpul căutării.")
    c.click("Deconectare")
    b.runner.login.welcome()
    b.runner.login.qa.no_saved_session()
    b.record("closed", unchanged=True, logout=True)


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        b.runner.run(exercise, 1055)
        print("PASS M055 · documente întrerupte, solduri întrerupte și reîncercare.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        b.record("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
