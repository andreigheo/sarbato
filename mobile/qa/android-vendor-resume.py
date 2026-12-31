"""Finish TalkBack on the exact synthetic preview interrupted after profile restoration."""
import errno
import json
from pathlib import Path
import runpy
import socket
import sys
import tempfile
import android_vendor_profiles as profiles

v = runpy.run_path(str(Path(__file__).with_name("android-context-list.py")))["vendor"]
c, local, require = v.c, v.local, v.require
tour = v.team.load("android-workspace-tour")
tour.installed_apk()
digest = tour.tour.diagnostics[-1]["sha256"]
port, lot = sys.argv[1:]
require(lot.isdigit() and port.isdigit() and 1024 < int(port) < 65536, "Date incorecte.")
archive = Path(__file__).parent / "integration" / digest[:8]
previous = archive / "previous" / lot / "vendor-invite-profiles"
record = (archive / ("lot-" + lot + ".txt")).read_text()
require(digest in record and "M028 · tall" in record and "PASS" not in record and
        profiles.ui.display() == profiles.BASE and not profiles._access.bound() and
        (previous / "M028.png").read_bytes() == local.adb("exec-out", "screencap", "-p"),
        "Lotul sau ecranul nu corespunde.")
events = json.loads((previous / "M028-profiles.json").read_text())
for name in ("reference", "compact", "tall", "landscape"):
    controls = {key for row in events if row.get("profile") == name for key in row["controls"]}
    require(controls == set(profiles.ORDER), "Profil incomplet.")
route = local.adb("reverse", "--list").strip().split()
require(len(route) == 3 and route[1:] == [b"tcp:4000", ("tcp:" + port).encode()], "Altă conexiune.")
with socket.socket() as check:
    require(check.connect_ex(("127.0.0.1", int(port))) == errno.ECONNREFUSED, "Port încă activ.")
root = Path(tempfile.mkdtemp(prefix="sarbato-registration-"))
print(root, flush=True)
c.target = root / "vendor-resume"
c.target.mkdir()
local.adb("reverse", "--remove", "tcp:4000")
with v.qa.private_api(journey=True):
    v.rotation.preflight(logout_only=True)
    with v.rotation.reverse(v.rotation.API[1]):
        try:
            c.note("restored", previous=lot, identical=True)
            profiles.verify_reader_return(c)
        finally:
            (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
            c.back()
            c.screen(v.login.EMPTY)
            v.logout()
            v.login.stop_localqa()
    v.rotation.port_free()
print("PASS M028 · TalkBack, revenire la geometria inițială și deconectare.")
