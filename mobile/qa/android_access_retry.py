"""Drop a single account read on the private Android test relay."""
from android_profiles import _layout as ui


def drop_workspace_read(listener):
    # Close only this authenticated GET. Do not send a simulated HTTP response
    # or store headers in the audit. The cookie stays in memory for comparison.
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        with client.makefile("rb") as stream:
            ui.require(stream.readline(512).startswith(b"GET /api/v1/workspaces HTTP/"),
                       "cerere diferită de recitirea evenimentelor.")
            cookie = None
            remaining = 32768
            while True:
                line = stream.readline(remaining + 1)
                remaining -= len(line)
                ui.require(remaining >= 0 and line.endswith(b"\r\n"), "antet incomplet.")
                if line == b"\r\n":
                    break
                if line[:7].lower() == b"cookie:":
                    ui.require(cookie is None, "sesiune duplicată.")
                    cookie = line[7:].strip()
            ui.require(cookie and b"=" in cookie, "sesiune lipsă.")
            return cookie
