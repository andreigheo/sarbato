"""M012 · întrerupe doar legătura dintre emulator și serviciul privat al probei."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("summary", Path(__file__).with_name("android-setup-summary.py"))
summary = module_from_spec(spec)
spec.loader.exec_module(summary)
runner, c, qa, require = summary.runner, summary.c, summary.qa, summary.require
REVIEW = sys.argv[2:] == ["summary"]
FRAME = "M014" if REVIEW else "M012"
PAGE = summary.prefs.SUMMARY if REVIEW else summary.ROWS[2][0]


def form():
    if REVIEW:
        summary.summary()
        return
    nodes = c.screen(PAGE)
    field, = c.rotation.fields(nodes)
    require(field.get("text") == "50.001" and
            [n.get("text") for n in nodes if n.get("checked") == "true"] == ["Grădină", "Tradițional"]
            and any(n.get("content-desc") == "Monedă · RON" for n in nodes),
            "Suma, stilurile sau moneda s-au pierdut.")


def exercise(owner):
    c.step(f"{FRAME} · înainte de întrerupere")
    c.sign_in()
    base, initial = summary.prepare(owner)
    if REVIEW:
        summary.reopen()
    else:
        c.rotation.tap(summary.reopen()[2])
        field, = c.rotation.fields(c.screen(PAGE))
        require(field.get("text") == "50.000", "Estimare inițială diferită.")
        c.rotation.tap(field)
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL", "KEYCODE_1")
        c.click("Tradițional")
        form()
    c.capture(f"{FRAME}-before-offline")
    port = runner.rotation.DEVICE_PORT
    relay = f"tcp:{runner.rotation.API[1]}"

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

    require(dedicated(), "Conexiune privată neidentificată.")
    c.step(f"{FRAME} · salvare fără conexiune, anulare și verificarea datelor locale")
    try:
        c.local.adb("reverse", "--remove", port)
        runner.rotation.port_free()
        c.sleep(7)
        c.click(summary.GENERATE if REVIEW else "Continuă")
        _, dialog = c.intents.wait_for(c.local, "TextView", "Verifică datele", timeout=22)
        detail, = [n.get("text") for n in dialog if n.get("resource-id") == "android:id/message"]
        require("Nu am putut confirma rezultatul." in detail and "înlocuiește modificările locale" in detail,
                "Mesajul nu explică efectul reîncărcării.")
        c.capture(f"{FRAME}-offline")
        c.dialog_button("Anulează")
        form()
        c.capture(f"{FRAME}-offline-cancel")
        runner.rotation.port_free()
        summary.audit(owner, base, initial)
        c.step(f"{FRAME} · redeschidere fără rețea, fără a afișa date private")
        instance = c.rotation.activity()
        c.local.shell("input", "keyevent", "KEYCODE_HOME")
        c.sleep(2)
        require(b"Status: ok" in c.local.shell("am", "start", "-W", *runner.login.roles.LAUNCH),
                "Reluare eșuată.")
        protected()
        require(c.rotation.activity() == instance, "Activitate schimbată.")
        c.capture(f"{FRAME}-offline-protected")
    finally:
        if not dedicated():
            c.local.adb("reverse", "--no-rebind", port, relay)
        require(dedicated(), "Conexiunea privată nu a revenit.")
        c.note("restored")

    c.step(f"{FRAME} · reconectare și verificarea datelor")
    c.rotation.tap(protected())
    c.sleep(3)
    nodes = c.rotation.snapshot()
    c.note("return", editor=bool(c.rotation.fields(nodes)),
           home=any(n.get("text") == "PLANUL TĂU" for n in nodes))
    require(any(n.get("text") == PAGE for n in nodes), "Formular pierdut după întrerupere.")
    form()
    c.capture(f"{FRAME}-offline-restored")
    summary.audit(owner, base, initial)
    if REVIEW:
        c.failure_logout()
        runner.login.qa.no_saved_session()
        return
    c.click("Continuă")
    nodes = c.screen(summary.prefs.SUMMARY)
    require(any(n.get("text") == "50.001 lei · Grădină, Tradițional" for n in nodes),
            "Lipsește estimarea din rezumat.")
    c.capture(f"{FRAME}-online")
    saved = qa.api._request(owner, base + "/onboarding")
    require(saved == dict(initial, updatedAt=saved["updatedAt"], version=initial["version"] + 1,
                          budget=dict(initial["budget"], budget="50001"),
                          style=dict(initial["style"], styles=["garden", "traditional"])),
            "Versiune incorectă sau date pierdute.")
    summary.audit(owner, base, saved)
    c.failure_logout()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, summary.HEIGHT)
        print("PASS M014 · finalizare offline refuzată, anulare, reconectare fără scriere." if REVIEW else "PASS M012 · salvare offline refuzată, anulare, reconectare și o singură scriere explicită.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL", FRAME, c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
