"""M009 · continue from the last scroll after a terminated profile run."""
from pathlib import Path
import errno
import json
import runpy
import socket
import sys
import tempfile
import android_event_types_profiles as p

t = runpy.run_path(str(Path(__file__).with_name("android-event-types.py")))
w, c = t["w"], t["c"]
local, require = c.local, w.require
w.installed_apk()
digest = c.diagnostics[-1]["sha256"]
port, lot = sys.argv[1:]
require(lot.isdigit() and port.isdigit() and 1024 < int(port) < 65536, "Date incorecte.")
archive = Path(__file__).parent / "integration" / digest[:8]
previous = archive / "previous" / lot / "event-types-profiles"
record = (archive / ("lot-" + lot + ".txt")).read_text()
require(digest in record and "M009 · landscape" in record and (previous / "M009-landscape-06.png").exists()
        and p.ui.display() == p.ui.PROFILES["landscape"] and not p._access.bound(), "Alt profil.")
route = local.adb("reverse", "--list").strip().split()
require(len(route) == 3 and route[1:] == [b"tcp:4000", ("tcp:" + port).encode()], "Altă conexiune.")
with socket.socket() as check:
    require(check.connect_ex(("127.0.0.1", int(port))) == errno.ECONNREFUSED, "Port încă activ.")
root = Path(tempfile.mkdtemp(prefix="sarbato-registration-"))
print(root, flush=True)
c.target = root / "event-types-resume"
c.target.mkdir()
_, boxes, controls, _ = p._frame(c, p.ui.PROFILES["landscape"])
require("Continuă" in controls and "Alt eveniment" in controls, "Poziție diferită.")
p.ui.capture(c.target / "M009-landscape-07.png", 1136, 640)
c.note("continued", previous=lot, labels=boxes, controls=controls)
p.ui.configure(p.BASE)
t["picker"]("Nuntă")
require((previous / "M009.png").read_bytes() == local.adb("exec-out", "screencap", "-p"), "Ecran diferit.")
local.adb("reverse", "--remove", "tcp:4000")
with w.qa.private_api(journey=True):
    c.rotation.preflight(logout_only=True)
    with c.rotation.reverse(c.rotation.API[1]):
        try:
            initial = p._frame(c, p.BASE)[1]
            p._accessibility(c)
            p._restore(c, initial, "talkback")
        finally:
            (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
            c.back()
            c.screen(w.login.EMPTY)
            c.click("Deconectare")
            w.login.welcome()
            w.login.qa.no_saved_session()
            w.login.stop_localqa()
    c.rotation.port_free()
print("PASS M009 · ultimele comenzi, revenire, TalkBack și deconectare.")
