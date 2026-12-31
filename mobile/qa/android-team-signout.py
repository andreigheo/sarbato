"""Reopen the private synthetic preview after interruption, without answering it."""
import errno
from pathlib import Path
import re
import runpy
import socket
import sys

t = runpy.run_path(str(Path(__file__).with_name("android-team-decline.py")))["team"]
c, local, require = t.c, t.local, t.require
tour = t.load("android-workspace-tour")
tour.installed_apk()
digest = tour.tour.diagnostics[-1]["sha256"]
port, lot = sys.argv[1:]
require(lot.isdigit() and port.isdigit() and 1024 < int(port) < 65536, "Date incorecte.")
record = (Path(__file__).parent / "integration" / digest[:8] / ("lot-" + lot + ".txt")).read_text()
require(digest in record and any("pregătire " + case in record for case in ("loss-decline", "profiles", "limit", "concurrent")) and "PASS" not in record,
        "Lotul nu corespunde.")
c.screen("Invitație în echipă")
c.controls("Verifică invitația")
route = local.adb("reverse", "--list").strip().split()
require(len(route) == 3 and route[1:] == [b"tcp:4000", ("tcp:" + port).encode()], "Altă conexiune.")
with socket.socket() as check:
    require(check.connect_ex(("127.0.0.1", int(port))) == errno.ECONNREFUSED, "Port încă activ.")
local.adb("reverse", "--remove", "tcp:4000")
with t.qa.private_api(journey=True):
    t.rotation.preflight(logout_only=True)
    with t.rotation.reverse(t.rotation.API[1]):
        c.click("Verifică invitația")
        c.controls("Schimbă contul")
        texts = [n.get("text", "") for n in local.snapshot() if n.get("package") == local.PKG]
        require(any(re.fullmatch(r"a[0-9a-f]{6}@qa\.test", s) for s in texts)
                and any(re.fullmatch(r"Echipa[0-9a-f]{8}", s) for s in texts)
                and "Vizualizator" in texts, "Identitate sintetică neconfirmată.")
        if "pregătire profiles" in record:
            for node in local.snapshot():
                text = node.get("text", "")
                print(node.get("class","").split(".")[-1],len(text), node.get("clickable"), node.get("bounds"), text if text in ("Eveniment","Rolul tău","Refuză","Data","Expiră","Acceptă invitația","Schimbă contul") else "")
        c.back()
        c.screen(t.login.EMPTY)
        c.click("Deconectare")
        c.sleep(2)
        t.login.qa.no_saved_session()
    t.login.stop_localqa()
    t.rotation.port_free()
print("PASS M026 · sesiune sintetică închisă fără decizie.")
