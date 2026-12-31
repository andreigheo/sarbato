"""Lose one committed plan response on the private localQa reverse route."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import re
from threading import Event, Thread
from time import sleep
from uuid import UUID


@contextmanager
def drop_apply_response(runner, base, proposal_id):
    """Wrap the confirmation and optional reconciliation, inside runner.run()."""
    qa, c, local, rotation, require = runner.qa, runner.c, runner.local, runner.rotation, runner.require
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
            and event["eventType"] == "wedding" and event["role"] == "couple_owner"
            and event["status"] == "active" and "planning.apply" in event["capabilities"],
            "Cont sau spațiu de test neconfirmat.")
    route = base + "/plan-proposals/" + str(UUID(proposal_id))
    proposal = qa.api._request(owner, route)
    require(proposal["id"] == proposal_id and proposal["workspaceId"] == event["id"]
            and proposal["status"] == "ready_for_review" and not qa.api._request(owner, base + "/tasks")["items"],
            "Aplicarea impune o propunere nouă fără sarcini existente.")

    endpoint = "/api/v1" + route
    workspace = re.compile(re.escape("/api/v1" + base) + r"(?:/[a-zA-Z0-9_-]+)*")
    loss = dict(dropped=False, status=None, taskCount=None, patches=0, reconciled=0, applies=0)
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
            path = self.path.partition("?")[0]
            apply = self.command == "POST" and self.path == endpoint + "/apply"
            patch = self.command == "PATCH" and self.path == endpoint
            read = self.command == "GET" and (
                path in ("/api/v1/auth/csrf", "/api/v1/me", "/api/v1/workspaces") or workspace.fullmatch(path))
            require((read or patch or apply) and self.headers.get_all("Host") == ["127.0.0.1:4000"]
                    and "Transfer-Encoding" not in self.headers and "Expect" not in self.headers
                    and "Cookie" in self.headers and not failed.is_set(), "Cerere localQa neașteptată.")
            if not read:
                require(not loss["applies"] and self.headers.get("If-Match") and self.headers.get("X-CSRF-Token")
                        and (patch or self.headers.get("Idempotency-Key")), "Scriere neautorizată sau repetată.")
            lengths = self.headers.get_all("Content-Length", [])
            size = int(lengths[0]) if lengths else 0
            require(len(lengths) <= 1 and (size == 0 if read else 0 < size <= 1048576), "Lungime incorectă.")
            body = self.rfile.read(size)
            require(len(body) == size, "Cerere incompletă.")
            headers = {key: self.headers[key] for key in (
                "Host", "Accept", "Content-Type", "Cookie", "X-CSRF-Token", "X-Correlation-ID",
                "If-Match", "Idempotency-Key", "User-Agent") if key in self.headers}
            headers["Connection"] = "close"
            if apply:
                loss["applies"] += 1
            with closing(HTTPConnection(host, port, timeout=12)) as upstream:
                upstream.request(self.command, self.path, body or None, headers)
                with upstream.getresponse() as response:
                    data = response.read()
                    if apply:
                        loss["status"] = response.status
                        if response.status in (200, 201):
                            result = json.loads(data)["data"]
                            require(result["proposalId"] == proposal_id and result["taskCount"] > 0
                                    and result["appliedAt"], "Aplicare neconfirmată.")
                            loss.update(dropped=True, taskCount=result["taskCount"])
                            finished.set()
                            # Close without any HTTP bytes, only after Nest returned the complete result.
                            return
                        finished.set()
                    if response.status == 200:
                        if patch:
                            loss["patches"] += 1
                        if read and path == endpoint and loss["dropped"]:
                            if json.loads(data)["data"]["status"] == "applied":
                                loss["reconciled"] += 1
                    self.send_response_only(response.status, response.reason)
                    for key, value in response.getheaders():
                        if key.lower() not in ("connection", "transfer-encoding", "content-length",
                                               "keep-alive", "trailer", "upgrade", "proxy-connection", "te"):
                            self.send_header(key, value)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(data)

        do_GET = do_PATCH = do_POST = dispatch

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
            yield loss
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
    c.note("apply-loss", **loss)
    require(not failed.is_set() and loss["applies"] == 1 and loss["dropped"],
            "Nu s-a întrerupt exact un răspuns de aplicare confirmat.")
