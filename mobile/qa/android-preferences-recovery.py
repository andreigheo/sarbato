"""M013 · verify unsaved preferences through private network failure and a concurrent edit."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request

sys.dont_write_bytecode = True
spec = spec_from_file_location("summary", Path(__file__).with_name("android-setup-summary.py"))
summary = module_from_spec(spec)
spec.loader.exec_module(summary)
p, c, qa, require = summary.prefs, summary.c, summary.qa, summary.require


def local():
    nodes = c.screen(p.PAGE)
    for i, key in enumerate(p.CHECKS):
        p.check_box(c.visible_control(nodes, key), i in (0, 3))
    p.choice("Notificări", "Zilnic", nodes)
    return nodes


def exercise(owner):
    c.step("M013 · locație rezervată și notificări zilnice")
    c.sign_in()
    base, initial = summary.prepare(owner)
    c.rotation.tap(summary.reopen()[3])
    p.select(p.PREFERENCES[0], p.page(True))
    c.click(p.CHECKS[0])
    local()
    c.capture("M013-unsaved")
    summary.audit(owner, base, initial)
    port, relay = c.rotation.DEVICE_PORT, f"tcp:{c.rotation.API[1]}"

    def dedicated():
        routes = c.local.adb("reverse", "--list").strip().splitlines()
        return len(routes) == 1 and routes[0].split()[-2:] == [port.encode(), relay.encode()] and relay != port

    def protected():
        retry, nodes = c.intents.wait_for(c.local, "Button", "Încearcă din nou", timeout=22)
        allowed = {"", "Nu ai conexiune", "Verifică internetul și încearcă din nou.", "Încearcă din nou"}
        require({n.get("text", "").strip() for n in nodes} <= allowed
                and all(n.get("content-desc", "") in ("", "Sarbato") for n in nodes)
                and not c.rotation.fields(nodes) and retry.get("clickable") == "true",
                "Date vizibile înainte de reverificarea accesului.")
        return retry

    def warning(message, name):
        c.click(p.VERIFY)
        _, nodes = c.intents.wait_for(c.local, "TextView", "Verifică datele", timeout=22)
        detail, = [n.get("text") for n in nodes if n.get("resource-id") == "android:id/message"]
        require(message in detail and "înlocuiește modificările locale" in detail, "Avertisment incomplet.")
        c.capture(name)

    c.step("M013 · refuz fără conexiune și protecție după revenirea din fundal")
    require(dedicated(), "Conexiune privată neidentificată.")
    try:
        c.local.adb("reverse", "--remove", port)
        c.rotation.port_free()
        c.sleep(7)
        warning("Nu am putut confirma rezultatul.", "M013-offline")
        c.dialog_button("Anulează")
        local()
        summary.audit(owner, base, initial)
        instance = c.rotation.activity()
        c.local.shell("input", "keyevent", "KEYCODE_HOME")
        c.sleep(2)
        require(b"Status: ok" in c.local.shell("am", "start", "-W", *c.login.roles.LAUNCH), "Reluare eșuată.")
        protected()
        require(c.rotation.activity() == instance, "Activitate schimbată.")
        c.capture("M013-protected")
    finally:
        if not dedicated():
            c.local.adb("reverse", "--no-rebind", port, relay)
        require(dedicated(), "Conexiunea privată nu a revenit.")

    c.step("M013 · reconectare și verificarea elementelor nesalvate")
    c.rotation.tap(protected())
    local()
    c.capture("M013-online")
    summary.audit(owner, base, initial)
    c.step("M013 · schimbare din altă sesiune, anulare și reîncărcare")
    data = dict(existingProgress=dict(initial["existingProgress"], music=True, entertainment=True))
    req = Request(qa.api._BASE + base + "/onboarding", method="PATCH", data=json.dumps(data).encode(),
                  headers={"Content-Type": "application/json", "If-Match": str(initial["version"]),
                           "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(req, timeout=16) as response:
        require(response.status == 200, "Modificare concurentă refuzată.")
        changed = json.load(response)["data"]
    require(changed == dict(initial, **data, version=initial["version"]+1, updatedAt=changed["updatedAt"]),
            "Modificare concurentă neașteptată.")
    warning("Datele s-au schimbat pe server.", "M013-warning")
    c.dialog_button("Anulează")
    local()
    summary.audit(owner, base, changed)
    warning("Datele s-au schimbat pe server.", "M013-retry")
    c.dialog_button("Reîncarcă")
    c.rotation.tap(summary.summary()[3])
    nodes = c.screen(p.PAGE)
    for i, key in enumerate(p.CHECKS):
        p.check_box(c.visible_control(nodes, key), i in (2, 3))
    p.choice("Notificări", "Săptămânal", nodes)
    c.capture("M013-server")
    summary.audit(owner, base, changed)
    c.failure_logout()
    c.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        summary.runner.run(exercise, summary.HEIGHT)
        print("PASS M013 · reconectare, conflict și reîncărcare explicită, fără suprascriere.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M013", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
