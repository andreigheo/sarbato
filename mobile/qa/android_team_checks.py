"""Private Mailpit invitations. No links, credentials or response bodies in reports."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
import json
import re


@contextmanager
def missing_response(t, token, verb, workspace, *, vendor=False):
    host, port = t.rotation.API
    t.require(host == "127.0.0.1" and t.qa.api._BASE == f"http://{host}:{port}/api/v1"
              and port != 4000 and re.fullmatch(r"[A-Za-z0-9_-]{43}", token)
              and verb in ("accept", "decline"), "Context de test invalid.")
    endpoint = ("/api/v1/vendor-invitations/" if vendor else "/api/v1/team-invitations/" + token + "/") + verb
    state = dict(attempts=0, status=None, dropped=False, failed=False)

    class Server(HTTPServer):
        def handle_error(self, *_):
            state["failed"] = True

    class Handler(BaseHTTPRequestHandler):
        timeout = 12

        def log_message(self, *_):
            pass

        def dispatch(self):
            self.close_connection = True
            post = self.command == "POST" and self.path == endpoint
            read = self.command == "GET" and self.path in (
                "/api/v1/auth/csrf", "/api/v1/workspaces", "/api/v1/me")
            t.require((post or read) and self.headers.get_all("Host") == ["127.0.0.1:4000"]
                      and "Cookie" in self.headers and "Transfer-Encoding" not in self.headers
                      and len(self.headers.get_all("Content-Length", [])) <= 1, "Cerere neașteptată.")
            length = int(self.headers.get("Content-Length", "0"))
            t.require((0 < length < 128) if vendor and post else length == 0, "Lungime neașteptată.")
            body = self.rfile.read(length) if length else None
            if body is not None:
                t.require(json.loads(body) == {"token": token}, "Invitație neconfirmată.")
            if post:
                state["attempts"] += 1
                t.require(self.headers.get("X-CSRF-Token") and state["attempts"] == 1, "Confirmare repetată.")
            headers = {k: self.headers[k] for k in ("Host", "Cookie", "X-CSRF-Token", "Content-Type",
                       "Accept", "User-Agent", "X-Correlation-ID") if k in self.headers}
            with closing(HTTPConnection(host, port, timeout=12)) as conn:
                conn.request(self.command, self.path, body=body, headers=headers)
                with conn.getresponse() as response:
                    data = response.read()
                    if post:
                        state["status"] = response.status
                        t.require(response.status == 201, "Răspuns nereușit.")
                        result = json.loads(data)["data"]
                        t.require((result["vendorOrganizationId" if vendor else "workspaceId"] == workspace and result["membershipId"])
                                  if verb == "accept" else result["declined"] is True, "Răspuns greșit.")
                        state["dropped"] = True
                        return
                    self.send_response_only(response.status)
                    self.send_header("Content-Type", response.getheader("Content-Type"))
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(data)

        do_GET = do_POST = dispatch

    with Server((host, 0), Handler) as server, t.rotation.reverse(server.server_port):
        thread = Thread(target=server.serve_forever, args=(.1,), daemon=True)
        thread.start()
        try:
            t.c.sleep(7)
            yield
        finally:
            server.shutdown()
            thread.join()
            t.c.note("confirmation", action=verb, **state)
    t.require(state["dropped"] and not state["failed"] and state["attempts"] == 1, "Proba nu e concludentă.")


def check(t, mode, owner, owner_id, viewer, viewer_id, initial):
    c, qa, require = t.c, t.qa, t.require
    port = t.rotation.API[1]
    c.step("M026 · pregătire " + mode)
    with t.rotation.reverse(port):
        c.sign_in()
        workspace = t.team.studio.create_workspace(owner, event_date="2027-09-12")
        base = "/workspaces/" + workspace
        link = t.team.invitation(owner, initial, workspace)
        token = link.partition("?token=")[2]
        original = t.audit(owner, owner_id, viewer, viewer_id, base, True)
        t.open_link(link)
        c.controls(c.TITLE)
        t.safe_nodes(token)
        c.capture("M026")
        if mode == "profiles":
            import android_team_profiles
            android_team_profiles.check(c)
            c.click("Acceptă invitația")
            c.dialog_button("Anulează")
            c.controls("Refuză")
            require(t.audit(owner, owner_id, viewer, viewer_id, base, True) == original,
                    "Anularea a schimbat invitația.")
            c.back()
            t.empty_account(token)
        else:
            verb = mode.split("-")[1]
            if verb == "accept":
                c.click("Acceptă invitația")
                c.screen("Acceptă invitația?")
            else:
                t.confirmation(token)

    def verify():
        if verb == "decline":
            t.empty_account(token)
            t.audit(owner, owner_id, viewer, viewer_id, base, False)
        else:
            c.controls(c.TITLE)
            event, = qa.api._request(viewer, "/workspaces")
            team = qa.api._request(owner, base + "/members")
            member, = [m for m in team["members"] if m["userId"] == viewer_id]
            require(event["id"] == workspace and event["role"] == member["role"] == "viewer"
                    and "task.write" not in event["capabilities"] and member["status"] == "active"
                    and len(team["members"]) == 2 and not team["invitations"], "Acces incorect.")
            c.note("access-verified", members=2, workspaces=1, role="viewer")

    if mode != "profiles":
        c.step("M026 · pierderea răspunsului la " + verb)
        with missing_response(t, token, verb, workspace):
            c.dialog_button("Acceptă" if verb == "accept" else "Refuză")
            t.c.intents.wait_for(t.local, "TextView", "Nu am putut confirma rezultatul. Verifică accesul sau recitește invitația înainte de a decide din nou.")
            require(not any(n.get("text") in ("Acceptă invitația", "Refuză") for n in t.safe_nodes(token)),
                    "Repetarea deciziei este posibilă.")
            c.capture("M026-uncertain")
    with t.rotation.reverse(port):
        if mode != "profiles":
            c.step("M026 · recitire fără retrimiterea răspunsului")
            c.click("Recitește invitația")
            t.c.intents.wait_for(t.local, "TextView", "Nu am putut confirma răspunsul. Invitația nu mai este disponibilă. Verifică accesul în cont.")
            t.rejected(viewer, "/team-invitations/" + token, 409, "TOKEN_INVALID")
            c.capture("M026-terminal")
            c.click(t.CHECK)
            verify()
            c.capture("M026-access")
            t.login.stop_localqa()
            c.launch()
            t.rotation.tap(t.login.welcome())
            verify()
            c.capture("M026-restart")
        c.click("Deconectare")
        for _ in range(40):
            if not t.login.persistence.preference():
                break
            c.sleep(.25)
        t.login.qa.no_saved_session()
