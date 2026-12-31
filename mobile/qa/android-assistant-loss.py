#!/usr/bin/env python3
"""M057. Drop only the response to a committed deterministic QA task execution."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import signal
import sys
import traceback
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import re
from threading import Event, Thread
from time import sleep
from uuid import UUID


sys.dont_write_bytecode = True
spec = spec_from_file_location("proposal", Path(__file__).with_name("android-assistant-proposal-flow.py"))
scenario = module_from_spec(spec)
spec.loader.exec_module(scenario)
runner, c, w, qa, require = scenario.runner, scenario.c, scenario.w, scenario.qa, scenario.require


@contextmanager
def drop_execution_response(base, proposal_id):
    """Wrap the confirmation and optional reconciliation, inside runner.run()."""
    local, rotation = runner.local, runner.rotation
    host, port = rotation.API
    device = rotation.DEVICE_PORT
    fixture = getattr(runner, "current_fixture", None)
    require(fixture and host == "127.0.0.1" and 1024 <= port <= 65535 and port != 4000
            and qa.api._BASE == f"http://127.0.0.1:{port}/api/v1" and device == "tcp:4000"
            and not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL),
            "Instanța privată localQa lipsește.")
    user_id, owner, _ = fixture
    marker = c.target.with_suffix(".event")
    require(marker.parent.name.startswith("sarbato-registration-") and not marker.is_symlink()
            and re.fullmatch(r"Forum[0-9a-f]{8}", c.TITLE) and marker.read_text("utf-8") == c.TITLE + "\n",
            "Evenimentul de test nu aparține acestei rulări.")
    user = qa.api._request(owner, "/me")["user"]
    event, = qa.api._request(owner, "/workspaces")
    require(user["id"] == user_id and user["email"] == local.EMAIL
            and base == "/workspaces/" + str(UUID(event["id"])) and event["title"] == c.TITLE
            and event["eventType"] == "conference" and event["role"] == "couple_owner"
            and event["status"] == "active" and "copilot.execute_proposals" in event["capabilities"],
            "Cont sau spațiu de test neconfirmat.")
    route = base + "/copilot/proposals/" + str(UUID(proposal_id))
    proposal = qa.api._request(owner, route)
    action, = proposal["actions"]
    approval, = proposal["approvals"]
    require(proposal["id"] == proposal_id and proposal["status"] == "approved" and proposal["version"] == 3
            and proposal["riskLevel"] == "low" and not proposal["executions"]
            and approval["decision"] == "APPROVE" and approval["proposalVersion"] == 2
            and approval["reviewerId"] == user_id and approval["workspaceId"] == event["id"]
            and approval["proposalId"] == proposal_id and action["workspaceId"] == event["id"]
            and action["proposalId"] == proposal_id and action["actionType"] == "CREATE_TASK"
            and action["payload"]["title"] == scenario.REVISED
            and not qa.api._request(owner, base + "/tasks")["items"], "Propunere de test neconfirmată.")
    run_path = base + "/copilot/runs/" + str(UUID(proposal["runId"]))
    run = qa.api._request(owner, run_path)
    require(run["provider"] == "deterministic" and run["status"] == "completed"
            and [p["id"] for p in run["proposals"]] == [proposal_id], "Cerere de test diferită.")
    thread_path = base + "/copilot/conversations/" + str(UUID(run["conversationId"]))
    endpoint = "/api/v1" + route
    allowed = {"/api/v1" + path for path in ("/auth/csrf", route, run_path, thread_path,
               base + "/bootstrap", base + "/members", base + "/copilot/tool-registry")}
    loss = dict(dropped=False, status=None, preflight=0, reconciled=0, applies=0)
    committed = {}
    finished, failed = Event(), Event()

    class Relay(HTTPServer):
        def handle_error(self, request, client_address):
            # Neither upstream exception details nor request lines belong in QA logs.
            failed.set()
            finished.set()

    class Handler(BaseHTTPRequestHandler):
        timeout = 12

        def log_message(self, *args):
            pass

        def send_error(self, *args, **kwargs):
            self.close_connection = True
            failed.set()
            finished.set()

        def dispatch(self):
            self.close_connection = True
            apply = self.command == "POST" and self.path == endpoint + "/execute"
            read = self.command == "GET" and self.path in allowed
            require((read or apply) and self.headers.get_all("Host") == ["127.0.0.1:4000"]
                    and "Transfer-Encoding" not in self.headers and "Expect" not in self.headers
                    and "Cookie" in self.headers and not failed.is_set(), "Cerere localQa neașteptată.")
            if apply:
                loss["applies"] += 1
                require(loss["applies"] == 1 and loss["preflight"] >= 1 and self.headers.get("If-Match") == '"3"'
                        and self.headers.get("X-CSRF-Token") and self.headers.get("Idempotency-Key"),
                        "Execuție repetată sau fără prevalidare.")
            lengths = self.headers.get_all("Content-Length", [])
            size = int(lengths[0]) if lengths else 0
            require(len(lengths) <= 1 and (size == 0 if read else 0 < size <= 128), "Lungime incorectă.")
            body = self.rfile.read(size)
            require(len(body) == size, "Cerere incompletă.")
            headers = {key: self.headers[key] for key in (
                "Host", "Accept", "Content-Type", "Cookie", "X-CSRF-Token", "X-Correlation-ID",
                "If-Match", "Idempotency-Key", "User-Agent") if key in self.headers}
            headers["Connection"] = "close"
            if apply:
                require(json.loads(body) == {"confirmHighRisk": False}, "Conținut neașteptat.")
            with closing(HTTPConnection(host, port, timeout=65 if apply else 12)) as upstream:
                upstream.request(self.command, self.path, body or None, headers)
                with upstream.getresponse() as response:
                    data = response.read()
                    require(response.status in (200, 201), "Răspuns NestJS neașteptat.")
                    if apply:
                        result = json.loads(data)["data"]
                        resource, = result["resources"]
                        require(resource["type"] == "Task" and str(UUID(resource["id"])) == resource["id"]
                                and str(UUID(result["executionId"])) == result["executionId"],
                                "Confirmarea nu identifică o singură sarcină.")
                        committed.update(result)
                        loss.update(status=response.status, dropped=True)
                        finished.set()
                        # Nest has completed the transaction. Return no HTTP bytes to Android.
                        return
                    if self.path == endpoint:
                        current = json.loads(data)["data"]
                        require(current["id"] == proposal_id, "Altă propunere la recitire.")
                        if loss["dropped"]:
                            execution, = current["executions"]
                            require(current["status"] == "executed" and current["version"] == 4
                                    and execution["status"] == "COMPLETED" and execution["result"] == committed
                                    and execution["id"] == committed["executionId"]
                                    and execution["requestedById"] == user_id, "Execuție nereconciliată.")
                            loss["reconciled"] += 1
                        else:
                            require(current == proposal, "Propunere modificată înainte de aplicare.")
                            loss["preflight"] += 1
                    self.send_response_only(response.status, response.reason)
                    for key, value in response.getheaders():
                        if key.lower() not in ("connection", "transfer-encoding", "content-length",
                                               "keep-alive", "trailer", "upgrade", "proxy-connection", "te"):
                            self.send_header(key, value)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(data)

        do_GET = do_POST = dispatch

    def routes():
        return [line.split()[-2:] for line in local.adb("reverse", "--list").splitlines() if line.strip()]

    original = f"tcp:{port}"
    previous = [device.encode(), original.encode()]
    require(routes() == [previous], "Releu privat neconfirmat.")
    with Relay(("127.0.0.1", 0), Handler) as server:
        temporary = f"tcp:{server.server_port}"
        ours = [device.encode(), temporary.encode()]
        thread = Thread(target=server.serve_forever, args=(.1,), daemon=True)
        thread.start()
        try:
            local.adb("reverse", "--remove", device)
            local.adb("reverse", "--no-rebind", device, temporary)
            require(routes() == [ours], "Releu temporar neconfirmat.")
            sleep(7)  # Let the previous direct Nest keep-alive expire before confirmation.
            yield loss, committed
            finished.wait(14)
        finally:
            try:
                current = routes()
                if ours in current:
                    local.adb("reverse", "--remove", device)
                    current = routes()
                if not any(row[0] == device.encode() for row in current):
                    local.adb("reverse", "--no-rebind", device, original)
                require(previous in routes(), "Releul inițial nu a fost restabilit.")
            finally:
                server.shutdown()
                thread.join()
    c.note("assistant-loss", **loss)
    require(not failed.is_set() and loss["applies"] == 1 and loss["dropped"],
            "Nu s-a întrerupt exact un răspuns de aplicare confirmat.")


def apply_once(base, proposal_id):
    c.step("M057 · răspuns întrerupt după execuție")
    with drop_execution_response(base, proposal_id) as (loss, committed):
        c.dialog_button("Aplică")
        nodes = w.wait_page("Aplicare neconfirmată", c.TITLE, "Verifică propunerea", "Înapoi la eveniment")
        require(loss["dropped"] and loss["applies"] == 1 and not loss["reconciled"]
                and not any(n.get("text") in ("Aplică propunerea", "Încearcă din nou") for n in nodes),
                "Starea incertă nu permite o nouă aplicare.")
        c.capture("unconfirmed")
        owner = runner.current_fixture[1]
        task, = qa.api._request(owner, base + "/tasks")["items"]
        require(task["id"] == committed["resources"][0]["id"] and task["title"] == scenario.REVISED,
                "Sarcina nu este salvată înainte de verificare.")
        c.step("M057 · recitire explicită fără retrimitere")
        c.click("Verifică propunerea")
        w.wait_page(scenario.PROPOSAL, "Aplicată · Versiunea 4")
        c.capture("reconciled")
        c.controls("Deschide sarcina")
        require(loss["reconciled"] >= 1 and loss["applies"] == 1, "Recitirea nu a fost confirmată.")


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(lambda owner: scenario.exercise(owner, apply_once=apply_once), height=1055)
        print("PASS M057 răspuns pierdut, recitire și o singură sarcină după repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M057", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
