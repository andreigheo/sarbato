"""M011 · edit a private wedding from summary, interrupt, save and reopen."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("summary", Path(__file__).with_name("android-setup-summary.py"))
summary = module_from_spec(spec)
spec.loader.exec_module(summary)
runner, resume, c, w, qa, require = summary.runner, summary.resume, summary.c, summary.w, summary.qa, summary.require
FIELDS = {"Locație": "SalaTest", "Adresa locației": "AdresaTest", "Persoane cu transport": "21",
          "Persoane cu cazare": "14"}


def exercise(owner):
    c.step("M011 · completare adresă, transport, cazare")
    c.sign_in()
    base, original = summary.prepare(owner)
    c.rotation.tap(summary.reopen()[1])
    c.screen(summary.ROWS[1][0])
    c.click("Avem deja locația")
    c.click("Continuă")
    c.sleep(.5)
    c.capture("M011-missing-venue")
    require(qa.api._request(owner, base + "/onboarding") == original, "Locație goală acceptată.")
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    c.controls("Avem deja locația")
    for label, value in FIELDS.items():
        if label == "Persoane cu transport":
            toggle = c.controls("Transport și cazare")
            c.rotation.tap(toggle)
        c.fill(label, value)
    c.capture("M011-entered")
    c.step("M011 · revenire din fundal cu date nesalvate")
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    c.sleep(2)
    require(b"Status: ok" in c.local.shell("am", "start", "-W", *runner.login.roles.LAUNCH), "Reluare eșuată.")
    c.sleep(3)
    c.capture("M011-return")
    require(qa.api._request(owner, base + "/onboarding") == original, "Scriere înainte de confirmare.")
    require(any(n.get("text") == summary.ROWS[1][0] for n in c.rotation.snapshot()), "Formular pierdut.")
    for label, value in FIELDS.items():
        require(c.controls(label, editor=True).get("text") == value, "Câmp pierdut la revenire.")
    c.step("M011 · salvare și recitire")
    c.click("Continuă")
    c.screen(summary.prefs.SUMMARY)
    saved = qa.api._request(owner, base + "/onboarding")
    require(saved["version"] == original["version"] + 1 and
            saved["location"] == dict(original["location"], venueSelected=True, venue="SalaTest",
                                      venueAddress="AdresaTest") and
            saved["guests"] == dict(original["guests"], transport="21", accommodation="14") and
            all(saved[key] == original[key] for key in ("workspaceId", "couple", "dateEvents", "budget",
                                                        "style", "existingProgress", "planningPreferences")),
            "Salvare incorectă.")
    resume.restore_setup(summary.prefs.VERIFY)
    button, _ = c.intents.wait_for(c.local, "Button", summary.prefs.VERIFY, timeout=15)
    c.rotation.tap(button)
    c.screen(summary.prefs.SUMMARY)
    c.click(summary.ROWS[1][0])
    c.screen(summary.ROWS[1][0])
    c.capture("M011-restored")
    for label, value in FIELDS.items():
        require(c.controls(label, editor=True).get("text") == value, "Câmp pierdut la repornire.")
    require(qa.api._request(owner, base + "/onboarding") == saved, "Rescriere la repornire.")
    people = qa.api._request(owner, base + "/guests")
    require(not people["items"] and people["summary"]["totalGuests"] == people["summary"]["totalHouseholds"] == 0,
            "Estimarea a produs persoane reale.")
    c.note("readback", transport=21, accommodation=14, estimate=86, guests=0, households=0)
    c.failure_logout()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M011 · revenire, adresă, transport, cazare, repornire și zero persoane.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M011", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
