#!/usr/bin/env python3
"""M012 · două sesiuni ale aceluiași organizator editează o singură schiță privată."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request

sys.dont_write_bytecode = True
spec = spec_from_file_location("budget_return", Path(__file__).with_name("android-budget-return.py"))
budget_return = module_from_spec(spec)
spec.loader.exec_module(budget_return)
runner, summary = budget_return.runner, budget_return.summary
c, qa, require = budget_return.c, budget_return.qa, budget_return.require
LOCAL = ("50.001", "EUR", ["Grădină", "Tradițional"])
SERVER = ("62.000,25", "RON", ["Modern"])
WARNING = ("Datele s-au schimbat pe server. Notează modificările locale înainte de a reîncărca. "
           "Reîncărcarea înlocuiește modificările locale.")


def editor(value, currency, selected):
    nodes = c.screen("Pasul 3 din 4")
    field, = c.rotation.fields(nodes)
    button, = [n for n in nodes if n.get("content-desc") == "Monedă · " + currency]
    choices = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    require(field.get("text") == value and button.get("text") == currency
            and [n.get("text") for n in choices] == ["Grădină", "Modern", "Tradițional", "Minimalist"]
            and [n.get("text") for n in choices if n.get("checked") == "true"] == selected
            and all(n.get("enabled") == "true" for n in (field, button, *choices)),
            "M012 — suma, moneda, stilurile sau posibilitatea de editare diferă.")
    return field, button


def local_changes():
    field, _ = editor("50.000", "RON", ["Grădină"])
    c.rotation.tap(field)
    require(editor("50000", "RON", ["Grădină"])[0].get("focused") == "true", "M012 — suma nu are focus.")
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL", "KEYCODE_1")
    c.click("Tradițional")
    _, button = editor(LOCAL[0], "RON", LOCAL[2])
    c.rotation.tap(button)
    euro, = [n for n in c.screen("Monedă") if n.get("text") == "EUR"
             and n.get("class") == "android.widget.CheckedTextView"]
    c.rotation.tap(euro)
    editor(*LOCAL)
    c.capture("M012-conflict-local")


def concurrent_save(owner, base, draft):
    route = base + "/onboarding"
    require(qa.api._request(owner, route) == draft, "M012 — salvare locală prematură.")
    change = dict(budget=dict(draft["budget"], budget="62000.25", priorities=["Muzica"]),
                  style=dict(draft["style"], styles=["modern"], colors="Alb"))
    request = Request(qa.api._BASE + route, method="PATCH", data=json.dumps(change).encode(),
                      headers={"Content-Type": "application/json", "If-Match": str(draft["version"]),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "M012 — actualizarea din a doua sesiune a eșuat.")
        saved = json.load(response)["data"]
    require(saved == dict(draft, **change, version=draft["version"] + 1, updatedAt=saved["updatedAt"]),
            "M012 — versiune sau conținut concurent incorect.")
    c.note("second-session", initial=draft["version"], saved=saved["version"])
    return saved


def conflict(filename, action="Continuă"):
    c.click(action)
    nodes = c.screen("Verifică datele")
    message, = [n for n in nodes if n.get("resource-id") == "android:id/message"]
    require(message.get("text") == WARNING, "M012 — lipsește avertismentul explicit de conflict.")
    for action, label in (("button1", "Reîncarcă"), ("button2", "Anulează")):
        button, = [n for n in nodes if n.get("resource-id") == "android:id/" + action]
        require(button.get("text", "").casefold() == label.casefold()
                and button.get("enabled") == button.get("clickable") == "true",
                "M012 — alegerea între anulare și reîncărcare nu este disponibilă.")
    c.capture(filename)


def server_row(restart=False):
    if restart:
        budget_return.resume.restore_setup(summary.prefs.VERIFY)
        button, _ = c.intents.wait_for(c.local, "Button", summary.prefs.VERIFY, timeout=15)
        c.rotation.tap(button)
    nodes = c.screen(summary.prefs.SUMMARY)
    row, = [n for n in nodes if n.get("clickable") == n.get("enabled") == "true"
            and [child.get("text") for child in n.iter("node") if child.get("text")]
            == [summary.ROWS[2][0], "62.000,25 lei · Modern"]]
    require(summary.TITLE in {n.get("text") for n in nodes}, "M012 — altă nuntă după reîncărcare.")
    return row


def exercise(owner):
    c.step("M012 · sumă, monedă și stil locale")
    c.sign_in()
    base, draft = summary.prepare(owner)
    c.rotation.tap(summary.reopen()[2])
    local_changes()
    saved = concurrent_save(owner, base, draft)

    def unchanged():
        require(qa.api._request(owner, base + "/onboarding") == saved,
                "M012 — versiunea celeilalte sesiuni a fost suprascrisă.")
        c.note("preserved", version=saved["version"], unchanged=True)

    c.step("M012 · refuzul salvării și anulare fără pierderea datelor locale")
    unchanged()
    conflict("M012-conflict-warning")
    unchanged()
    c.dialog_button("Anulează")
    editor(*LOCAL)
    c.capture("M012-conflict-cancelled")
    unchanged()

    c.step("M012 · al doilea refuz și reîncărcarea explicită a schiței")
    conflict("M012-conflict-retry")
    unchanged()
    c.dialog_button("Reîncarcă")
    row = server_row()
    c.capture("M012-conflict-summary")
    c.rotation.tap(row)
    editor(*SERVER)
    c.capture("M012-conflict-server")
    unchanged()

    c.step("M012 · versiunea concurentă după repornire")
    c.rotation.tap(server_row(restart=True))
    editor(*SERVER)
    c.capture("M012-conflict-restarted")
    summary.audit(owner, base, saved)
    commercial = qa.api._request(owner, base + "/dashboard")["commercial"]
    require(commercial["currency"] == "RON" and commercial["budget"]["targetTotalMinor"] == 6200025
            and commercial["budget"]["configured"] is False, "M012 — estimarea concurentă diferă în sumar.")
    for path in ("/payments", "/payment-schedules"):
        require(not qa.api._request(owner, base + path)["items"], "M012 — plăți sau scadențe neașteptate.")
    c.failure_logout()
    runner.login.qa.no_saved_session()


def summary_conflict(owner):
    c.step("M014 · modificare din altă sesiune înainte de finalizare")
    c.sign_in()
    base, draft = summary.prepare(owner)
    summary.reopen()
    saved = concurrent_save(owner, base, draft)
    conflict("M014-conflict", summary.GENERATE)
    c.dialog_button("Anulează")
    summary.summary()
    summary.audit(owner, base, saved)
    c.step("M014 · recitirea explicită a datelor noi")
    conflict("M014-retry", summary.GENERATE)
    c.dialog_button("Reîncarcă")
    server_row()
    c.capture("M014-updated")
    server_row(restart=True)
    summary.audit(owner, base, saved)
    c.failure_logout()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    review = sys.argv[2:] == ["summary"]
    frame = "M014" if review else "M012"
    if len(sys.argv) != 2 and not review:
        sys.exit("Utilizare — android-budget-conflict.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(summary_conflict if review else exercise, summary.HEIGHT)
        print(f"PASS {frame} · conflict, anulare, reîncărcare explicită și repornire fără suprascriere.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL", frame, c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
