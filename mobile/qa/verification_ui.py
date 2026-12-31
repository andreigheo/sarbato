"""M006 via real M003 offline recovery, isolated localQa and no server route."""
from pathlib import Path
import sys
from time import sleep
from android_profiles import _load, _layout

form = _load("errors")
roles = _load("roles")
local = roles.local
ADDRESS = "ana@example.com"


def open_page(baseline=False):
    form.preflight()
    local.shell("am", "start", "-S", "-W", *roles.LAUNCH)
    sleep(2)
    local.expect("Creează un cont", True)
    sleep(.7)
    nodes = form.ui.snapshot()
    form.check_form(nodes)
    # The rules appear after entering the password and disappear when both
    # fields match. Resolve each target from the current, masked form.
    for label, value in ((form.FIRST, "Ana"), (form.LAST, "Dumitrescu"), (form.EMAIL, ADDRESS),
                         (form.PASSWORD, local.PASSWORD), (form.CONFIRM, local.PASSWORD)):
        form.enter(nodes, label, value)
        nodes = form.ui.snapshot()
    form.check_form(nodes)
    consent = form.ui.find(nodes, "CheckBox")
    form.ui.tap(nodes, "CheckBox", consent["content-desc"])
    nodes = form.ui.snapshot()
    form.require(form.ui.find(nodes, "CheckBox")["checked"] == "true", "Acord neconfirmat.")
    form.no_reverse()
    form.ui.tap(nodes, "Button", form.SUBMIT)
    local.expect("Am primit codul", True)
    sleep(.7)
    local.expect("Confirmă adresa de email" if baseline else "Verifică emailul")
    nodes = _layout.snapshot()
    fields = [n for n in nodes if n["class"] == "android.widget.EditText"]
    form.require(len(fields) == 1 and fields[0]["text"] in (("", "Cod de 6 cifre") if baseline else ("",)) and
                 any(ADDRESS in n["text"] for n in nodes), "Stare incorectă la verificare.")
    return nodes


if __name__ == "__main__":
    path = Path(sys.argv[1])
    path.mkdir(parents=True, exist_ok=True)
    try:
        open_page("--baseline" in sys.argv)
        _layout.capture(path / "android.png", 500, 1055)
        print("PASS M006 — intrare offline, adresă de referință, cod gol", flush=True)
    finally:
        local.shell("am", "force-stop", local.PKG)
