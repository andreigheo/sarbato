"""M026 · observe the actual preview quota on the isolated private API."""
from http.client import HTTPConnection
from contextlib import closing
from time import monotonic
import re
import json


def check(t, owner, owner_id, viewer, viewer_id, initial):
    host, port = t.rotation.API
    c, require = t.c, t.require
    require(host == "127.0.0.1" and port > 1024 and port != 4000
            and t.qa.api._BASE == f"http://{host}:{port}/api/v1", "API privată lipsă.")
    with t.rotation.reverse(port):
        c.step("M026 · limita de consultare a unei invitații private")
        c.sign_in()
        workspace = t.team.studio.create_workspace(owner, event_date="2027-09-12")
        base = "/workspaces/" + workspace
        link = t.team.invitation(owner, initial, workspace)
        token = link.partition("?token=")[2]
        require(re.fullmatch(r"[A-Za-z0-9_-]{43}", token), "Link incorect.")
        pending = t.audit(owner, owner_id, viewer, viewer_id, base, True)
        t.team.share.private_share(link)
        c.screen(t.HEADING)
        with closing(HTTPConnection(host, port, timeout=10)) as conn:
            for index in range(121):
                conn.request("GET", "/api/v1/team-invitations/" + token)
                with conn.getresponse() as response:
                    payload = json.loads(response.read())
                    if response.status == 429:
                        retry = int(response.getheader("Retry-After", "0"))
                        require(index == 120 and payload["code"] == "RATE_LIMITED" and 0 < retry <= 60,
                                "Limită diferită de cea locală.")
                        start = monotonic()
                        c.note("preview-limit", count=index, retry=retry, status=429)
                        break
                    require(response.status == 200 and payload["data"]["workspaceId"] == workspace
                            and payload["data"]["status"] == "pending"
                            and response.getheader("X-RateLimit-Limit") == "120"
                            and int(response.getheader("X-RateLimit-Remaining")) == 119-index,
                            "Consultare sau cotă neașteptată.")
            else:
                raise RuntimeError("Fără limită observată.")
        c.click("Verifică invitația")
        for _ in range(6):
            nodes = t.safe_nodes(token)
            clocks = [n for n in nodes if re.fullmatch(r"Reîncearcă în [0-9]+ s", n.get("text", ""))]
            if clocks:
                break
        clock, = clocks
        seconds = int(clock.get("text").split()[-2])
        require(clock.get("enabled") == "false" and 0 < seconds <= retry+1
                and any(n.get("text") == "Ai făcut prea multe încercări. Revino mai târziu." for n in nodes)
                and not any(n.get("text") in (c.TITLE, "Acceptă invitația", "Refuză") for n in nodes),
                "Contor sau acces în pauză incorect.")
        c.note("disabled", seconds=seconds)
        c.capture("M026-limit")
        c.sleep(max(0, seconds-5))
        c.controls("Recitește invitația")
        elapsed = monotonic()-start
        require(retry-2 <= elapsed <= retry+10, "Pauza de recitire diferă de termen.")
        c.note("enabled", elapsedSeconds=round(elapsed, 2))
        c.click("Recitește invitația")
        c.controls(c.TITLE)
        t.safe_nodes(token)
        c.capture("M026-after-limit")
        c.back()
        t.empty_account(token)
        require(t.audit(owner, owner_id, viewer, viewer_id, base, True) == pending,
                "Recitirea a schimbat invitația.")
        c.click("Deconectare")
        for _ in range(40):
            if not t.login.persistence.preference():
                break
            c.sleep(.25)
        t.login.qa.no_saved_session()
