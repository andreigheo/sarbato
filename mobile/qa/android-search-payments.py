#!/usr/bin/env python3
"""M055 · o singură citire pentru toate soldurile, apoi poziția și tranșa parțială."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from android_resume_inflight import _relay

spec = spec_from_file_location("ledger", Path(__file__).with_name("android-tab-budget.py"))
b = module_from_spec(spec)
spec.loader.exec_module(b)
c, w, qa, require, menu = b.c, b.w, b.qa, b.require, b.menu


def exercise(owner):
    require(menu.ui.display() == b.BASE and not menu._access.bound(), "Alt profil de afișare.")
    base = b.seed(owner)
    initial = b.readback(owner, base)
    term = "Tran"
    hits = qa.api._request(owner, base + "/search?q=" + term)["items"]
    expected = {s["name"]: b.money(s["amountMinor"] - s["paidMinor"]) for s in initial[2]}
    require(len(hits) == 3 and all(r["type"] == "payment_schedule" for r in hits)
            and {r["id"]: r["title"] for r in hits} == {s["id"]: s["name"] for s in initial[2]},
            "Rezultate din afara probei de plată.")
    c.sign_in(expected=menu.events.LIST)
    w.wait_page(menu.events.LIST, c.TITLE, menu.WEDDING.display_date, menu.WEDDING.location)
    c.click(c.TITLE)
    menu.home(b.BASE)
    w.enter_more()
    field = "Caută în eveniment"
    c.click(field)
    w.wait_page("Căutare", "Caută")
    c.fill(field, term)
    c.step("M055 · trei solduri și o singură citire a registrului de tranșe")
    with _relay(c, qa) as listener:
        c.click("Caută")
        for path in (base + "/search?q=" + term, "/documents?workspaceId=" + base.split("/")[-1] + "&search=" + term,
                     base + "/bootstrap", base + "/payment-schedules", base + "/budget", base + "/bootstrap"):
            qa.actions.exchange(listener, "GET", path[1:], 200)
        nodes = w.wait_page("Căutare", "PLĂȚI", *expected, *expected.values())
        qa.actions.quiet(listener)
        for title, value in expected.items():
            row, = [n for n in nodes if n.get("clickable") == "true" and
                    any(v.get("text") == title for v in n.iter("node"))]
            name, status, amount = [v for v in row.iter("node") if v.get("text")]
            require(name.get("text") == title and amount.get("text") == value
                    and amount.get("content-desc") == "Rest de plată · " + value
                    and status.get("text") == ("Achitată parțial" if title == "Tranșă Sală" else "De plată"),
                    "Soldul sau starea nu corespund tranșei.")
            start, _, stop, _ = menu.bounds(amount)
            require(max(menu.bounds(n)[2] for n in (name, status)) <= start < stop <= 474,
                    "Suma se suprapune peste numele tranșei.")
            menu.measure(row, (0, 0, 500, 1025), b.BASE)
        b.capture(nodes, "M055-payments.png", b.BASE)
        b.record("balances", amounts=sorted(expected.values()), scheduleReads=1, writes=0)
    c.back()
    menu.tap(menu.navigation(w.more(), menu.MORE, b.BASE)[1][menu.HOME])
    menu.home(b.BASE)
    b.search_budget(owner, base, initial)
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
        print("PASS M055 · trei solduri, recitire și revenire la rezultate.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        b.record("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
