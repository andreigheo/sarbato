"""Close a failed isolated localQa picker test through its own event list."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import sys
import time
spec = spec_from_file_location("work", Path(__file__).with_name("android-workspace-tour.py"))
w = module_from_spec(spec)
spec.loader.exec_module(w)
c = w.tour
w.installed_apk()
with w.qa.private_api(journey=True):
    w.rotation.preflight()
    with w.rotation.reverse(w.rotation.API[1]):
        try:
            w.login.qa.no_saved_session()
        except Exception:
            c.launch()
            for attempt in range(6):
                current = w.local.snapshot()
                visible = {node.get("package") for node in current if node.get("package")}
                labels = {n.get("text") for n in current if n.get("package") == w.local.PKG}
                if labels.intersection({"Am o invitație","Evenimentele mele"}):
                    break
                if visible and visible <= {"com.google.android.documentsui","com.android.documentsui"}:
                    w.local.shell("input","keyevent","KEYCODE_BACK")
                elif any("launcher" in name for name in visible):
                    c.launch()
                print("selector", any("documentsui" in name for name in visible),
                      "localQa", len(labels), "launcher", any("launcher" in name for name in visible),
                      "sistem", "android" in visible, flush=True)
                time.sleep(.5)
            if "Evenimentele mele" not in labels:
                w.rotation.tap(w.login.welcome())
            nodes = c.screen("Evenimentele mele")
            matches = [n for n in nodes if re.fullmatch("Forum[0-9a-f]{8}", n.get("text") or "")]
            if sys.argv[1:] == ["summary"]:
                labels = [n.get("text") for n in nodes if n.get("text")]
                w.require(not matches and labels.count("Ana & Mihai") == 1 and
                          {"TM", "12 septembrie 2027", "Brașov", "Proprietar", "Deconectare"} <= set(labels)
                          and set(labels) <= {"TM", "Evenimentele mele", "Ana & Mihai", "12 septembrie 2027",
                                              "Brașov", "Proprietar", "Spațiile mele", "Deconectare", "Creează un eveniment"},
                          "Alt cont decât cel de verificare M014.")
            else:
                w.require(len(matches) == 1, "Cont de test neașteptat.")
            c.click("Deconectare")
            w.login.welcome()
            w.login.qa.no_saved_session()
    w.login.stop_localqa()
    w.rotation.port_free()
print("PASS sesiune de test localQa închisă.")
