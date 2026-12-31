"""Limit one local Android job read to a slow, genuine response. No synthetic data."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from threading import Event, Thread
from time import sleep
from uuid import UUID


@contextmanager
def slow_poll(c, qa, base, *, timeout=False):
    drop_completed = timeout
    host, port = c.rotation.API
    local, device, require = c.local, c.rotation.DEVICE_PORT, c.rotation.require
    require(host == "127.0.0.1" and port != 4000 and device == "tcp:4000" and
            qa.api._BASE == f"http://127.0.0.1:{port}/api/v1" and local.SERIAL == "emulator-5580" and
            local.PKG == "ro.sarbato.mobile.localqa", "Instanță locală neconfirmată.")
    event_id = str(UUID(base.removeprefix("/workspaces/")))
    workspace = "/api/v1/workspaces/" + event_id
    reads = []
    writes = []
    held, release, failed = Event(), Event(), Event()

    class Relay(ThreadingHTTPServer):
        def handle_error(self, *args):
            failed.set()
            release.set()

    class Handler(BaseHTTPRequestHandler):
        timeout = 15

        def log_message(self, *args):
            pass

        def dispatch(self):
            self.close_connection = True
            path = self.path.partition("?")[0]
            job = re.fullmatch(r"/api/v1/jobs/([a-f0-9-]{36})", path)
            require(self.headers.get_all("Host") == ["127.0.0.1:4000"] and
                    "Transfer-Encoding" not in self.headers and "Expect" not in self.headers and
                    "Cookie" in self.headers and (job or path.startswith(workspace + "/") or
                    path in ("/api/v1/auth/csrf", "/api/v1/me", "/api/v1/workspaces", workspace)),
                    "Altă rută decât proba privată.")
            length = int(self.headers.get("Content-Length", "0"))
            require(0 <= length <= 2048, "Corp neașteptat.")
            body = self.rfile.read(length)
            if self.command == "POST":
                require(path in (workspace + "/onboarding/complete", workspace + "/plan-generations")
                        and path not in writes and self.headers.get("Idempotency-Key") and
                        json.loads(body) == ({} if path.endswith("/complete") else {"mode":"deterministic"}),
                        "Scriere neașteptată.")
                writes.append(path)
            else:
                require(self.command == "GET" and not body, "Citire neașteptată.")
            headers = {k:v for k,v in self.headers.items() if k.lower() not in ("connection","keep-alive")}
            headers["Connection"] = "close"
            with closing(HTTPConnection(host, port, timeout=10)) as upstream:
                upstream.request(self.command, self.path, body or None, headers)
                with upstream.getresponse() as response:
                    data = response.read()
                    if job:
                        info = json.loads(data)["data"]
                        require(info["workspaceId"] == event_id and info["id"] == job[1], "Altă cerere.")
                        reads.append(info["status"])
                        if len(reads) == 2:
                            held.set()
                            if drop_completed:
                                require(info["status"] == "completed", "Răspunsul final încă lipsește.")
                                release.wait(20)
                                return
                            release.wait(9)
                    self.send_response_only(response.status, response.reason)
                    for key, value in response.getheaders():
                        if key.lower() not in ("connection", "transfer-encoding", "content-length", "keep-alive"):
                            self.send_header(key, value)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(data)

        do_GET = do_POST = dispatch

    def routes():
        return [line.split()[-2:] for line in local.adb("reverse", "--list").splitlines() if line.strip()]

    previous = [device.encode(), f"tcp:{port}".encode()]
    require(routes() == [previous], "Releu inițial diferit.")
    with Relay((host, 0), Handler) as server:
        ours = [device.encode(), f"tcp:{server.server_port}".encode()]
        thread = Thread(target=server.serve_forever, args=(.1,), daemon=True)
        thread.start()
        try:
            local.adb("reverse", "--remove", device)
            local.adb("reverse", "--no-rebind", device, ours[1].decode())
            require(routes() == [ours], "Releu temporar neconfirmat.")
            sleep(7)
            yield held, release
        finally:
            release.set()
            try:
                if routes() == [ours]:
                    local.adb("reverse", "--remove", device)
                if not routes():
                    local.adb("reverse", "--no-rebind", device, previous[1].decode())
                require(routes() == [previous], "Releul inițial nu a revenit.")
            finally:
                server.shutdown()
                thread.join()
                c.note("slow-poll", states=reads, writes=len(writes), failed=failed.is_set())
    require(not failed.is_set() and len(writes)==2 and held.is_set(), "Proba nu a întârziat citirea.")
