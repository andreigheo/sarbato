"""M003 localQa. Call verify_new_account after confirming the synthetic account."""
from http.cookiejar import CookieJar
import json
import re
from urllib.request import HTTPHandler, HTTPCookieProcessor, OpenerDirector, Request
from uuid import uuid4


_BASE = "http://127.0.0.1:4000/api/v1"
_INTENTS = ("EVENT_ORGANIZER", "SERVICE_PROVIDER", "INVITED_MEMBER")


def _require(ok, check):
    if not ok:
        raise SystemExit(f"FAIL M003 — {check}")


def _request(opener, path, *, method="GET", body=None, csrf=None, expected=200):
    headers = {"Accept": "application/json", "X-Correlation-ID": str(uuid4())}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if csrf is not None:
        headers["X-CSRF-Token"] = csrf
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = Request(_BASE + path, data=data, headers=headers, method=method)
    with opener.open(req, timeout=8) as response:
        _require(response.status == expected, f"{method} {path}, HTTP {response.status}, așteptat {expected}")
        if expected == 204:
            return
        result = json.load(response)
        if expected == 401:
            _require(result.get("code") == "UNAUTHENTICATED", "Cod neașteptat după deconectare.")
            return
        return result["data"]


def _check_account(opener, email, intent):
    me = _request(opener, "/me")
    _require(me["user"]["email"] == email and me["user"]["emailVerified"] is True,
             "Identitatea sau confirmarea adresei diferă.")
    _require(me["preferences"]["registrationIntent"] == intent, "Intenție diferită în /me.")
    _require(me["globalCapabilities"] == [], "Drepturi globale neașteptate.")
    for key in ("workspaces", "vendorOrganizations", "platform"):
        _require(me["contexts"][key] is False, f"Context activ neașteptat — {key}")

    preferences = _request(opener, "/me/preferences")
    _require(preferences["registrationIntent"] == intent, "Intenție diferită în /me/preferences.")
    _require(preferences["lastActiveWorkspaceId"] is None, "Există un ultim spațiu activ.")
    notifications = _request(opener, "/me/notification-preferences")
    _require(notifications["marketingEmail"] is False, "Marketing prin email activ.")
    _require(_request(opener, "/workspaces") == [], "Lista spațiilor nu este goală.")
    _require(_request(opener, "/vendor-organizations")["items"] == [],
             "Lista organizațiilor nu este goală.")


def verify_new_account(email, password, intent="EVENT_ORGANIZER"):
    """Return True on success or exit with a sanitized QA failure. Never register a user."""
    _require(type(email) is str and re.fullmatch(r"mobile[0-9a-f]{10}@example\.test", email)
             and type(password) is str and re.fullmatch(r"Test9[0-9a-f]{16}", password)
             and type(intent) is str and intent in _INTENTS,
             "Sunt permise doar date sintetice android-local.py și intenții M003.")

    # Only direct HTTP and in-memory cookies. No system proxy, redirect handler,
    # automatic HTTP error processing, credential store or global opener.
    jar = CookieJar()
    opener = OpenerDirector()
    opener.add_handler(HTTPHandler())
    opener.add_handler(HTTPCookieProcessor(jar))
    stage = "autentificare"
    try:
        try:
            session = _request(opener, "/auth/sessions", method="POST",
                               body={"email": email, "password": password, "remember": False})
            _require(session["authenticated"] is True and len(jar) > 0,
                     "Sesiune locală neconfirmată.")
            stage = "recitirea contului"
            _check_account(opener, email, intent)
        finally:
            # Also revoke a session issued just before a malformed or failed read.
            if len(jar):
                previous = stage
                stage = "deconectare CSRF"
                token = _request(opener, "/auth/csrf")["token"]
                _require(isinstance(token, str) and token, "Lipsește tokenul CSRF.")
                _request(opener, "/auth/session", method="DELETE", csrf=token, expected=204)
                stage = "verificarea răspunsului 401"
                _request(opener, "/me", expected=401)
                stage = previous
    except (Exception, KeyboardInterrupt):
        raise SystemExit(f"FAIL M003 — {stage}.") from None
    finally:
        jar.clear()
    print(f"PASS M003 — {intent}, email confirmat, fără acces inițial, marketingEmail=false, logout 204/401.",
          flush=True)
    return True
