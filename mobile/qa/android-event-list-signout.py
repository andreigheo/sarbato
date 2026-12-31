"""Close a verified interrupted localQa event-list fixture without clearing app data."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import errno
import socket
import sys

spec = spec_from_file_location("events", Path(__file__).with_name("android-event-list.py"))
events = module_from_spec(spec)
spec.loader.exec_module(events)
w, c, require = events.w, events.c, events.require
w.installed_apk()
digest = c.diagnostics[-1]["sha256"]
port, lot = sys.argv[1:]
require(lot.isdigit() and port.isdigit() and 1024 < int(port) < 65536, "Identificatori incorecți.")
archive = Path(__file__).parent / "integration" / digest[:8]
previous = archive / "previous" / lot / "event-list-offline"
require(digest in (archive / ("lot-" + lot + ".txt")).read_text() and
        not (previous / "audit.json").exists() and
        (previous / "M020.png").read_bytes() == (archive / "event-list-profiles/M020.png").read_bytes()
        == c.local.adb("exec-out", "screencap", "-p"), "Ecranul de test nu coincide.")
events.listing()
route = c.local.adb("reverse", "--list").strip().split()
require(len(route) == 3 and route[1:] == [b"tcp:4000", ("tcp:" + port).encode()], "Altă conexiune.")
with socket.socket() as check:
    require(check.connect_ex(("127.0.0.1", int(port))) == errno.ECONNREFUSED, "Port încă activ.")
c.local.adb("reverse", "--remove", "tcp:4000")
with events.qa.private_api(journey=True):
    c.rotation.preflight(logout_only=True)
    with c.rotation.reverse(c.rotation.API[1]):
        events.listing()
        c.click("Deconectare")
        w.login.welcome()
    w.login.stop_localqa()
    w.login.qa.no_saved_session()
    c.rotation.port_free()
print("PASS M020 · profilul sintetic a fost deconectat, fără sesiune sau redirecționare rămasă.")
