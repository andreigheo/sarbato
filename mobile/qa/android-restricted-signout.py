"""Close only the synthetic M040 account matching the interrupted run."""
from pathlib import Path
import runpy
from android_profiles import profile

t = runpy.run_path(str(Path(__file__).with_name("android-team-decline.py")))["team"]
tour = t.load("android-workspace-tour")
tour.installed_apk()
digest = tour.tour.diagnostics[-1]["sha256"]
proof = Path(__file__).parent / "integration" / digest[:8] / "restricted-return"
t.require("logout-not-confirmed" in (proof / "audit.json").read_text(), "Sesiune necunoscută.")
with t.qa.private_api(journey=True):
    t.rotation.preflight(logout_only=True)
    with t.rotation.reverse(t.rotation.API[1]):
        t.c.launch()
        t.rotation.tap(t.login.welcome())
        t.c.screen("Forumul meu")
        with profile("compact"):
            t.c.screen("Forumul meu")
            t.require(t.local.adb("exec-out", "screencap", "-p") == (proof / "M040-compact.png").read_bytes(),
                      "Cont diferit de proba întreruptă.")
        t.c.screen("Forumul meu")
        t.c.click("Deconectare")
        t.login.welcome()
        t.login.qa.no_saved_session()
        t.login.stop_localqa()
print("PASS M040 · lista sintetică identică, deconectare confirmată.")
