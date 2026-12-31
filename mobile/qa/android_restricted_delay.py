"""Hold the last genuine read across a second background transition on the private AVD."""
from contextlib import closing
from http.client import HTTPConnection, parse_headers
import json
import select
import socket
from time import sleep


def exercise(t, workspace, revoke, hide, resume):
    host, port = t.rotation.API
    c, qa, require = t.c, t.qa, t.require
    require(host == "127.0.0.1" and port != 4000 and qa.actions.rotation is t.rotation
            and qa.api._BASE == f"http://{host}:{port}/api/v1", "API privată incorectă.")
    c.step("M040 · citirea veche sosește după a doua revenire")
    with socket.create_server((host, 0), backlog=4) as listener, t.rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(10)
        sleep(7)
        resume()
        for path in ("workspaces", "me"):
            qa.actions.exchange(listener, "GET", path, 200)
        client, _ = listener.accept()
        route = f"/api/v1/workspaces/{workspace}/bootstrap"
        with client, client.makefile("rb") as stream, closing(HTTPConnection(host, port, timeout=8)) as direct:
            client.settimeout(10)
            require(stream.readline(2048).split()[:2] == [b"GET", route.encode()], "Altă resursă.")
            headers = parse_headers(stream)
            require(headers.get_all("Host") == ["127.0.0.1:4000"] and len(headers.get_all("Cookie", [])) == 1
                    and "Transfer-Encoding" not in headers and headers.get("Content-Length", "0") == "0",
                    "Cerere locală neverificată.")
            direct.request("GET", route, headers={"Cookie": headers["Cookie"], "Connection": "close"})
            with direct.getresponse() as response:
                data = response.read()
                require(response.status == 200 and json.loads(data)["data"]["workspace"]["id"] == workspace,
                        "Accesul inițial nu a fost verificat.")
            hide()
            revoke()
            resume()
            client.sendall(b"HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Type: application/json\r\nContent-Length: "
                           + str(len(data)).encode() + b"\r\n\r\n" + data)
        for path in ("workspaces", "me"):
            require(select.select([listener], [], [], 10)[0], "Reverificarea lipsește.")
            nodes = t.rotation.snapshot()
            require(any(n.get("text") == "Se încarcă evenimentele…" for n in nodes)
                    and not any(c.TITLE in n.get(k, "") for n in nodes for k in ("text", "content-desc")),
                    "Date vechi reafișate.")
            c.capture("M040-pending-" + path)
            qa.actions.exchange(listener, "GET", path, 200)
            c.note("fresh-check", resource=path, oldTitleVisible=False)
        qa.actions.quiet(listener)
