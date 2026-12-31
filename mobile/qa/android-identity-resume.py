"""Continue a pre-save M010 profile check on the verified private account."""
from pathlib import Path
import errno
import json
import runpy
import socket
import sys
import tempfile
import traceback
import android_event_identity_profiles as p

t = runpy.run_path(str(Path(__file__).with_name("android-identity-wedding.py")))
w, c = t["w"], t["c"]
local, require = c.local, w.require
w.installed_apk()
digest = c.diagnostics[-1]["sha256"]
port, lot = sys.argv[1:]
require(lot.isdigit() and port.isdigit() and 1024 < int(port) < 65536, "Date incorecte.")
archive = Path(__file__).parent / "integration" / digest[:8]
record = (archive / ("lot-" + lot + ".txt")).read_text()
require(digest in record and "M010 · momente temporare" in record
        and p.ui.display() == p.BASE and not p._access.bound(), "Alt profil.")
route = local.adb("reverse", "--list").strip().split()
require(len(route) == 3 and route[1:] == [b"tcp:4000", ("tcp:" + port).encode()], "Altă conexiune.")
with socket.socket() as check:
    require(check.connect_ex(("127.0.0.1", int(port))) == errno.ECONNREFUSED, "Port încă activ.")
root = Path(tempfile.mkdtemp(prefix="sarbato-registration-"))
print(root, flush=True)
c.target = root / "identity-resume"
c.target.mkdir()
c.screen("Momentele zilei")
require(c.controls("Recepție").get("checked") == "false" and
        c.controls("Alte momente, câte unul pe rând", editor=True).get("text") == "CeremonieQA",
        "Formular neidentificat.")
local.adb("reverse", "--remove", "tcp:4000")
with w.qa.private_api(journey=True):
    c.rotation.preflight(1055, logout_only=True)
    with c.rotation.reverse(c.rotation.API[1]):
        try:
            t["finish_moments"]()
            c.step("M010 · calendar după revenire")
            t["choose_date"](interrupt=True)
            c.screen("Pasul 1 din 4")
            c.capture("M010")
            p.check(c)
        except Exception as exc:
            print("FAIL M010", c.stage, type(exc).__name__, [(Path(f.filename).name,f.lineno)
                  for f in traceback.extract_tb(exc.__traceback__)], flush=True)
            raise
        finally:
            (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
            c.failure_logout()
            w.login.qa.no_saved_session()
            w.login.stop_localqa()
    c.rotation.port_free()
print("PASS M010 · revenire, calendar, profiluri și deconectare.")
