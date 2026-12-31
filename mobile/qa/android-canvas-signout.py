"""Close a verified localQa wedding session after the host rebooted without keeping its relay."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import hashlib
import sys

spec = spec_from_file_location("work", Path(__file__).with_name("android-workspace-tour.py"))
w = module_from_spec(spec)
spec.loader.exec_module(w)
c = w.tour
w.installed_apk()
digest = w.tour.diagnostics[-1]["sha256"]
evidence = Path(__file__).parent / "integration" / digest[:8] / "previous"
# Require a retained, unfinished profile test on exactly this package.
w.require(len(sys.argv) == 2 and sys.argv[1].isdigit(), "Lipsește lotul întrerupt.")
run = evidence / sys.argv[1] / "canvas-profiles"
log = evidence.parent / ("lot-" + sys.argv[1] + ".txt")
w.require(run.is_dir() and not (run / "audit.json").exists() and digest in log.read_text()
          and "PASS" not in log.read_text() and (run/"M062-landscape-04.png").is_file()
          and hashlib.sha256((run/"M062.png").read_bytes()).hexdigest() ==
          "7523ad166feef497df6152232c545cf561444d0a99559487dd29c7aa671d8836",
          "Lipsește dovada selecției de test.")
with w.qa.private_api(journey=True):
    w.rotation.preflight(logout_only=True)
    with w.rotation.reverse(w.rotation.API[1]):
        c.launch()
        w.rotation.tap(w.login.welcome())
        nodes = w.wait_page("Evenimentele mele", "Ana & Mihai", "Deconectare")
        labels = [n.get("text") for n in nodes]
        w.require(labels.count("Ana & Mihai") == 1 and "TM" in labels and w.login.EMPTY not in labels
                  and sum(n.get("content-desc") == "Setările contului" for n in nodes) == 1,
                  "Alt profil de test.")
        c.click("Deconectare")
        w.login.welcome()
    w.login.stop_localqa()
    w.login.qa.no_saved_session()
    w.rotation.port_free()
print("PASS M062 · profil sintetic confirmat, deconectat după repornire, fără sesiune sau releu rămas.")
