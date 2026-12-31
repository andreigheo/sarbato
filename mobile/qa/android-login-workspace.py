#!/usr/bin/env python3
"""M018 localQa — conferință fără dată pe un cont nou, sumar nativ și logout."""
from http.cookiejar import CookieJar
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import signal
import sys
from urllib.request import HTTPHandler, HTTPCookieProcessor, OpenerDirector, Request
from uuid import uuid4

sys.dont_write_bytecode = True
import registration_readback as api

spec = spec_from_file_location("login", Path(__file__).with_name("android-login-actions.py"))
login = module_from_spec(spec)
spec.loader.exec_module(login)
actions, persistence, require = login.actions, login.persistence, login.require
local, rotation, intents = login.local, login.rotation, login.intents
LIST = "Evenimentele mele"
SUMMARY = ("Conferință", "Proprietar", "Data nu e stabilită")


def csrf(opener):
    token = api._request(opener, "/auth/csrf")["token"]
    require(isinstance(token, str) and token, "Lipsește tokenul CSRF de pregătire.")
    return token


def create_conference():
    # Separate, non-persistent QA session. No proxy, redirects or device cookies.
    require(api._BASE == "http://127.0.0.1:4000/api/v1" and rotation.API == ("127.0.0.1", 4000)
            and local.EMAIL == login.ADDRESS and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD), "Date QA locale neconfirmate.")
    jar = CookieJar()
    opener = OpenerDirector()
    opener.add_handler(HTTPHandler())
    opener.add_handler(HTTPCookieProcessor(jar))
    title = "QA M018 " + secrets.token_hex(4)
    try:
        auth = api._request(opener, "/auth/sessions", method="POST",
                            body={"email": local.EMAIL, "password": local.PASSWORD, "remember": False})
        require(auth["authenticated"] is True and len(jar) == 1, "Sesiune de pregătire neconfirmată.")
        me = api._request(opener, "/me")
        require(me["user"]["email"] == login.ADDRESS and me["user"]["emailVerified"] is True
                and me["preferences"]["registrationIntent"] == "EVENT_ORGANIZER"
                and me["globalCapabilities"] == []
                and all(me["contexts"][key] is False for key in ("workspaces", "vendorOrganizations", "platform"))
                and api._request(opener, "/workspaces") == [], "Contul confirmat nu este un organizator nou.")

        request = Request(api._BASE + "/workspaces", method="POST",
                          data=json.dumps({"title": title, "eventType": "conference"}).encode("utf-8"),
                          headers={"Content-Type": "application/json", "Accept": "application/json",
                                   "X-CSRF-Token": csrf(opener), "Idempotency-Key": str(uuid4()),
                                   "X-Correlation-ID": str(uuid4())})
        with opener.open(request, timeout=12) as response:
            require(response.status == 201, "Crearea conferinței nu a primit HTTP 201.")
            event = json.load(response)["data"]
        require(event["id"] and event["title"] == title and event["eventType"] == "conference"
                and event["role"] == "couple_owner" and event["status"] == "active"
                and event["eventDate"] is None, "Conferința creată nu corespunde cererii QA.")
    finally:
        try:
            if len(jar):
                api._request(opener, "/auth/session", method="DELETE", csrf=csrf(opener), expected=204)
                api._request(opener, "/me", expected=401)
        finally:
            jar.clear()
    return title


def event_list(title):
    _, nodes = intents.wait_for(local, "TextView", LIST, timeout=20)
    items = [n for n in nodes if n.get("text") == title]
    require(len(items) == 1 and items[0].get("enabled") == "true",
            "Titlul exact al conferinței lipsește sau este ambiguu.")
    return items[0], actions.button(nodes, "Deconectare")


def exercise(session):
    title = create_conference()
    actions.quiet(session)
    process = login.cold_login(session)
    login.enter_email()
    actions.login(session, local.PASSWORD, remember=True, status=200)
    # Both reads must originate from Android on the same authenticated session.
    actions.account_reads(session, session.cookie)
    item, _ = event_list(title)
    require(rotation.activity()[0] == process and session.saved and persistence.preference() == session.saved,
            "Proces sau sesiune schimbată după citirea evenimentelor.")
    actions.quiet(session)
    # A native ListView handles the tap even when its text child is not clickable.
    rotation.tap(item)
    actions.account_reads(session, session.cookie)
    back, nodes = intents.wait_for(local, "Button", "Înapoi")
    texts = [n.get("text", "") for n in nodes if n.get("class") == "android.widget.TextView"]
    lines = [line.strip() for text in texts for line in text.splitlines()]
    require(texts.count(title) == 1 and LIST not in texts and all(lines.count(s) == 1 for s in SUMMARY)
            and "null" not in lines, "Sumarul nu conține titlul, tipul, rolul și data pe rânduri distincte.")
    actions.quiet(session)
    rotation.tap(back)
    _, logout = event_list(title)
    actions.quiet(session)
    print("PASS M018 — conferință QA 201, login 200, GET /workspaces apoi GET /me 200, "
          "titlu exact, Conferință, Proprietar, Data nu e stabilită și Înapoi.", flush=True)

    rotation.tap(logout)
    actions.exchange(session, "GET", "auth/csrf", 200)
    actions.exchange(session, "DELETE", "auth/session", 204)
    session.revoked = True
    login.welcome()
    login.qa.no_saved_session()
    require(not persistence.preference(), "Sesiune rămasă în preferințe după logout.")
    login.read_identity(session, logged_out=True)
    actions.quiet(session)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 mobile/qa/android-login-workspace.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    # Private module instance. Reuse M008 registration, Mailpit checks, proxy and failure cleanup.
    login.exercise = exercise
    try:
        login.run()
    except (rotation.Failure, intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M018 — {type(error).__name__}")
