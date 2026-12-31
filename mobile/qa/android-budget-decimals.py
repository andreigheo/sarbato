#!/usr/bin/env python3
"""M012 · estimare numerică veche, zecimale, monedă și preferințe într-o schiță privată."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import re
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request

sys.dont_write_bytecode = True
spec = spec_from_file_location("summary", Path(__file__).with_name("android-setup-summary.py"))
summary = module_from_spec(spec)
spec.loader.exec_module(summary)
runner, resume, c, qa, require = summary.runner, summary.resume, summary.c, summary.qa, summary.require
PAGE = summary.ROWS[2][0]
INITIAL, FINAL = "12.345,67", "12.345,68"


def prepare(owner):
    base, original = summary.prepare(owner)
    budget = dict(confirmed=True, amount=12345.67, currency="USD", priorities=["Muzica"],
                  flexibility="strict", contributors="noi", extra={"origin": "localQa"})
    style = dict(original["style"], formality="casual", colors="Verde", extra=["localQa"])
    req = Request(qa.api._BASE + base + "/onboarding", method="PATCH",
                  headers={"Content-Type": "application/json", "If-Match": str(original["version"]),
                           "X-CSRF-Token": qa.workspace.csrf(owner)},
                  data=json.dumps(dict(budget=budget, style=style)).encode())
    with owner.open(req, timeout=16) as response:
        require(response.status == 200, "Pregătirea estimării în USD a eșuat.")
        initial = json.load(response)["data"]
    require(initial["version"] == original["version"] + 1 and initial["budget"] == budget
            and initial["style"] == style, "Estimarea numerică sau preferințele diferă.")
    return base, initial


def audit(owner, base, expected, currency, cents):
    require(qa.api._request(owner, base + "/onboarding") == expected, "Schița diferă la recitire.")
    workspace = qa.api._request(owner, base + "/bootstrap")["workspace"]
    require(workspace["id"] == expected["workspaceId"] and workspace["currency"] == "RON",
            "Moneda evenimentului s-a schimbat înaintea finalizării.")
    commercial = qa.api._request(owner, base + "/dashboard")["commercial"]
    budget = commercial["budget"]
    require(commercial["currency"] == currency and budget["targetTotalMinor"] == cents
            and budget["configured"] is False, "Estimare, monedă sau stare incorectă în sumarul serviciului.")
    ledger = qa.api._request(owner, base + "/budget")
    require(ledger["plan"] is None and ledger["summary"] is None and ledger["items"] == ledger["categories"] == [],
            "A apărut un buget operațional.")
    for path in ("/expenses", "/payments", "/payment-schedules"):
        require(qa.api._request(owner, base + path)["items"] == [], "Cheltuială, plată sau scadență neașteptată.")
    c.note("readback", version=expected["version"], estimateCurrency=currency, cents=cents,
           workspaceCurrency=workspace["currency"], configured=False)


def summary_row(amount, currency, restart=False):
    if restart:
        resume.restore_setup(summary.prefs.VERIFY)
        button, _ = c.intents.wait_for(c.local, "Button", summary.prefs.VERIFY, timeout=15)
        c.rotation.tap(button)
    nodes = c.screen(summary.prefs.SUMMARY)
    row, = [node for node in nodes if node.get("clickable") == node.get("enabled") == "true"
            and [child.get("text") for child in node.iter("node") if child.get("text")]
            == [PAGE, f"{amount} {currency} · Grădină"]]
    return row


def editor(value, currency):
    nodes = c.screen("Pasul 3 din 4")
    field, = c.rotation.fields(nodes)
    button, = [n for n in nodes if n.get("content-desc") == "Monedă · " + currency]
    require(field.get("text") == value and button.get("text") == currency
            and [n.get("text") for n in nodes if n.get("checked") == "true"] == ["Grădină"],
            "Suma, moneda sau stilul nu corespund.")
    return field, button


def check_error(visible):
    nodes = c.screen("Pasul 3 din 4")
    errors = [n for n in nodes if n.get("text") ==
              "Introdu o sumă fără separatori de mii, cu cel mult două zecimale."]
    require(len(errors) == int(visible), "Mesajul sumei nu corespunde valorii.")
    if not visible:
        return
    field, = c.rotation.fields(nodes)
    caption, = [n for n in nodes if n.get("text") == "Ce stil vă place?"]
    def rect(node):
        return list(map(int, re.findall(r"-?\d+", node.get("bounds"))))
    x, y, r, b = rect(errors[0])
    require(0 <= x < r <= 500 and rect(field)[3] <= y < b <= rect(caption)[1],
            "Eroarea acoperă suma sau alegerea stilului.")
    c.note("inline-error", bounds=[x, y, r, b], fieldBottom=rect(field)[3], styleTop=rect(caption)[1])


def options(edit):
    c.click("Mai multe opțiuni")
    c.sleep(.5)
    for label, before, after in (("Formalitate", "Relaxat", "Formal"), ("Buget", "Strict", "Flexibil"),
                                 ("Cine contribuie?", "Doar noi doi", "Noi și familiile")):
        if edit:
            c.click(f"{label} · {before}")
            dialog = c.screen(label)
            row, = [n for n in dialog if n.get("text") == after]
            c.rotation.tap(row)
        c.controls(f"{label} · {after}")
        if label == "Formalitate":
            require(c.controls("Culori preferate", editor=True).get("text") == "Verde", "Culoare diferită.")
            if edit:
                c.fill("Stiluri de evitat", "Rustic")
            require(c.controls("Stiluri de evitat", editor=True).get("text") == "Rustic", "Preferință diferită.")
    require(c.controls("Muzica").get("checked") == "true", "Prioritate pierdută.")
    c.capture("M012-advanced-edited" if edit else "M012-advanced-restored")
    for _ in range(9):
        toggle = c.visible_control(c.rotation.snapshot(), "Mai puține opțiuni")
        if toggle is not None:
            c.rotation.tap(toggle)
            c.sleep(1)
            return
        c.local.shell("input", "swipe", "482", "260", "482", "860", "530")
    raise AssertionError("Nu pot restrânge opțiunile.")


def exercise(owner):
    c.step("M012 · sumă numerică în USD, fără cheie budget în secțiune")
    c.sign_in()
    base, initial = prepare(owner)
    audit(owner, base, initial, "USD", 1234567)
    c.rotation.tap(summary_row(INITIAL, "USD", restart=True))
    field, _ = editor(INITIAL, "USD")
    c.capture("M012-decimal-usd")

    c.step("M012 · refuzul celei de-a treia zecimale și corectare")
    c.rotation.tap(field)
    editor("12345,67", "USD")
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_9")
    editor("12345,679", "USD")
    c.click("Continuă")
    c.sleep(1)
    c.capture("M012-decimal-invalid")
    check_error(True)
    require(qa.api._request(owner, base + "/onboarding") == initial, "Sumă invalidă salvată.")
    require(editor("12345,679", "USD")[0].get("focused") == "true", "Corectarea nu a rămas în editor.")
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL", "KEYCODE_DEL", "KEYCODE_8")
    _, button = editor("12345,68", "USD")
    check_error(False)
    c.capture("M012-decimal-corrected")
    c.rotation.tap(button)
    rows = [n for n in c.screen("Monedă") if n.get("class") == "android.widget.CheckedTextView"]
    require(sorted(n.get("text") for n in rows) == ["EUR", "RON", "USD"]
            and [n.get("text") for n in rows if n.get("checked") == "true"] == ["USD"],
            "Moneda din schiță nu este selectată.")
    c.capture("M012-decimal-currencies")
    euro, = [n for n in rows if n.get("text") == "EUR"]
    c.rotation.tap(euro)
    editor(FINAL, "EUR")
    c.step("M012 · formalitate, stil de evitat, flexibilitate și contribuții")
    options(True)

    c.step("M012 · revenire din fundal cu estimare și preferințe nesalvate")
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    c.sleep(2)
    require(b"Status: ok" in c.local.shell("am", "start", "-W", *runner.login.roles.LAUNCH), "Reluare eșuată.")
    editor(FINAL, "EUR")
    c.capture("M012-decimal-return")
    audit(owner, base, initial, "USD", 1234567)

    c.step("M012 · salvare unică și recitire în EUR înainte de finalizare")
    c.click("Continuă")
    summary_row(FINAL, "EUR")
    c.capture("M012-decimal-summary")
    saved = qa.api._request(owner, base + "/onboarding")
    require(saved["version"] == initial["version"] + 1
            and saved["budget"] == dict(initial["budget"], amount=12345.68, budget="12345.68", currency="EUR",
                                        flexibility="flexibil", contributors="familii")
            and saved["style"] == dict(initial["style"], formality="formal", avoid="Rustic")
            and all(saved[key] == initial[key] for key in ("workspaceId", "id", "status", "completedAt", "currentStep",
                                                          "couple", "dateEvents", "location", "guests",
                                                          "existingProgress", "planningPreferences")),
            "Salvare incorectă sau câmpuri pierdute.")
    audit(owner, base, saved, "EUR", 1234568)
    c.step("M012 · repornire și recitire fără rescrierea schiței")
    c.rotation.tap(summary_row(FINAL, "EUR", restart=True))
    editor(FINAL, "EUR")
    c.capture("M012-decimal-restarted")
    options(False)
    audit(owner, base, saved, "EUR", 1234568)
    summary.audit(owner, base, saved)
    c.failure_logout()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M012 · USD, corectare, preferințe și 12.345,68 EUR, fără buget operațional.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M012", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
