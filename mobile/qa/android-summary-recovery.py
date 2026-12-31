"""M014 · two taps, one completion, lost response and explicit reconciliation."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import socket
import sys
import traceback
from types import SimpleNamespace
from time import sleep

spec = spec_from_file_location("pending", Path(__file__).with_name("android-budget-inflight.py"))
pending = module_from_spec(spec)
spec.loader.exec_module(pending)
s, c, qa, require = pending.summary, pending.c, pending.qa, pending.require
rotation = c.rotation


def exercise(owner, port):
    c.step("M014 · rezumat înainte de finalizare")
    with rotation.reverse(port):
        c.sign_in()
        base, draft = s.prepare(owner)
        s.reopen()
        s.audit(owner, base, draft)
        button = c.controls(s.GENERATE)
        c.capture("M014")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(12)
        sleep(7)
        c.step("M014 · două apăsări și un singur răspuns pierdut")
        rotation.tap(button)
        rotation.tap(button)
        qa.actions.exchange(listener, "GET", "auth/csrf", 200)
        client, _ = listener.accept()
        with client:
            client.settimeout(10)
            raw = bytearray()
            header, data = qa.actions.qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
            require(header.startswith(f"POST /api/v1{base}/onboarding/complete HTTP/".encode("ascii"))
                    and data == {} and b"\r\nidempotency-key:" in header.lower()
                    and re.findall(rb'(?im)^if-match:[ \t]*"([0-9]+)"\r?$', header) == [str(draft["version"]).encode()],
                    "Finalizare diferită de cea așteptată.")
            with socket.create_connection(rotation.API, timeout=4) as api:
                api.settimeout(8)
                head = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
                api.sendall(head[:-2] + b"Connection: close\r\n\r\n" + raw[len(header):])
                response, result = qa.actions.qa.forward_json(api, SimpleNamespace(sendall=lambda _: None))
            status = int(response.split(b" ", 2)[1])
            c.note("complete", status=status, taps=2, responsesDelivered=0)
            require(status in (200, 201) and result["data"]["completed"] is True
                    and result["data"]["planGeneration"] == "not_started", "Finalizare neconfirmată.")
        qa.actions.quiet(listener)
        _, nodes = c.intents.wait_for(c.local, "TextView", "Verifică datele", timeout=20)
        require(any("Nu am putut confirma rezultatul" in n.get("text", "") for n in nodes), "Rezultat incert omis.")
        c.capture("M014-lost")
        qa.actions.quiet(listener)
    with rotation.reverse(port):
        def read(path):
            return qa.api._request(owner, base + path)
        saved = read("/onboarding")
        require(saved["status"] == "ready" and saved["completedAt"] and saved["version"] == draft["version"] + 1,
                "Versiune neașteptată după finalizare.")
        c.step("M014 · reîncărcare fără retrimitere")
        c.dialog_button("Reîncarcă")
        nodes = c.screen("Propunerea de plan")
        box, = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
        require(box.get("checked") == "false" and any(n.get("text") == s.GENERATE for n in nodes),
                "Acord implicit sau acțiune absentă.")
        c.capture("M014-reloaded")
        require(read("/onboarding") == saved and all(not read(path)["items"] for path in
                ("/plan-proposals", "/tasks", "/guests", "/expenses")), "Generare sau salvare suplimentară.")
        c.note("reloaded", before=draft["version"], after=saved["version"], proposals=0, consent=False)
        c.launch()
        rotation.tap(c.login.welcome())
        nodes = c.screen("Evenimentele mele")
        require(any(n.get("text") == s.TITLE for n in nodes), "Titlu diferit după finalizare.")
        c.click("Deconectare")
        c.login.welcome()
        c.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        pending.run(exercise)
        print("PASS M014 · două apăsări, o finalizare și recitire fără generare.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M014", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
