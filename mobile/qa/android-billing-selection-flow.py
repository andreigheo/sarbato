#!/usr/bin/env python3
"""M277–M279, private FREE workspace. Stop unless checkout and portal are disabled."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("billing_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
BILLING = "Abonamentul evenimentului"
VERIFY = "Verificare plată"
SELECT = "Pachet ales"
ABANDON = "Plată anulată"


def snapshot(owner, base):
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + event["id"] and event["title"] == c.TITLE
            and event["role"] == "couple_owner" and event["eventType"] == "conference"
            and event["status"] == "active", "Eveniment neașteptat.")
    data = qa.api._request(owner, base + "/billing")
    require(data["provider"] == "disabled" and data["checkoutAvailable"] is False
            and data["portalAvailable"] is False and data["clientToken"] is None
            and all(pack["checkoutAvailable"] is False for pack in data["messageCreditPacks"]),
            "Furnizorul de plată trebuie să fie dezactivat.")
    require(data["subscription"]["plan"] == "FREE" and not data["transactions"]
            and data["messageCredits"]["purchased"] == 0, "Facturarea nu este în starea inițială.")
    return {key: data[key] for key in ("subscription", "transactions", "messageCredits", "usage", "plans")}


def overview():
    w.wait_page(BILLING, c.TITLE, prefix="Pachetul actual · ")


def open_billing():
    w.restore()
    w.enter_more()
    c.click(BILLING)
    overview()


def resume():
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    sleep(2)
    c.local.shell("am", "start", "-W", "-a", "android.intent.action.MAIN",
                  "-c", "android.intent.category.LAUNCHER", "-f", "0x10200000",
                  "-n", c.local.PKG + "/ro.sarbato.mobile.LaunchActivity")


def exercise(owner):
    c.sign_in()
    require(not qa.api._request(owner, "/workspaces"), "Contul de test nu este gol.")
    base, grants = w.prepare(owner)
    require({"workspace.billing.read", "workspace.billing.manage"} <= grants, "Acces incomplet.")
    before = snapshot(owner, base)
    plan, = [item for item in before["plans"] if item["key"] == "PLUS"]
    major, minor = divmod(plan["amountMinor"], 100)
    price = f'{major},{minor:02d} {plan["currency"]} pe lună'
    label = plan["name"] + " · " + price

    def unchanged():
        require(snapshot(owner, base) == before, "Abonamentul, istoricul, utilizarea sau creditele s-au schimbat.")
        w.assert_empty(owner, base)
        c.note("verified", plan="FREE", transactions=0, purchased=0, provider="disabled")

    def selection():
        w.wait_page(SELECT, "Confirmă pachetul", plan["name"], price, c.TITLE)
        c.controls("Plățile online nu sunt disponibile acum.")

    def abandoned():
        w.wait_page(ABANDON, "Ai renunțat la plată", label, c.TITLE,
                    "Pentru această alegere nu am deschis pagina de plată.")

    def verification():
        nodes = w.wait_page(VERIFY, "Starea abonamentului", c.TITLE, prefix="Pachetul actual · ")
        require(not any(n.get("text") in ("Plată înregistrată", "Pachetul este activ",
                                          "Plata a fost anulată") for n in nodes), "Rezultat de plată inventat.")
        c.controls("Credite disponibile · " + str(before["messageCredits"]["available"]))

    c.step("M277 · alegerea planului fără checkout și revenire din fundal")
    open_billing()
    c.click(label)
    selection()
    c.capture("M277", 1281)
    resume()
    selection()
    c.capture("M277-restored", 1281)
    unchanged()

    c.step("M279 · renunțare locală înainte de plată")
    c.click("Renunță")
    abandoned()
    c.capture("M279", 1281)
    resume()
    abandoned()
    c.capture("M279-restored", 1281)
    unchanged()
    c.click("Vezi pachetul ales")
    selection()
    c.back()
    overview()

    c.step("M278 · verificare în mod citire, fără tranzacție")
    c.click("Verifică starea plății")
    verification()
    c.capture("M278", 1281)
    resume()
    verification()
    c.capture("M278-restored", 1281)
    c.click("Istoricul plăților")
    w.wait_page("Istoricul plăților", "Nu există plăți înregistrate.")
    c.back()
    verification()
    c.click("Înapoi la abonament")
    overview()
    unchanged()

    c.step("recitire după repornire și închiderea sesiunii private")
    open_billing()
    unchanged()
    w.back_from_billing()
    c.click("Setări și cont")
    w.wait_page("Setări și cont", "Profil", "Preferințe")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1281)
        print("PASS selecție, abandon local și verificare fără checkout.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL selectare pachet", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
