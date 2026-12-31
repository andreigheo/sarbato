"""M033 — verifică în RAM livrările de resetare din Mailpit local."""
from datetime import datetime, timedelta, timezone
import json
import os
import re
import tempfile
from urllib.parse import urlencode


def _link(membership, address, identifier, subject):
    body = membership.message(address, identifier, subject)
    links = re.findall(r"https?://\S+", body, re.IGNORECASE)
    if len(links) != 1 or not re.fullmatch(
            r"http://127\.0\.0\.1:3000/reset-password\?token=[A-Za-z0-9_-]{43}", links[0]):
        raise ValueError("Link de resetare absent, ambiguu sau incorect.")
    return links[0]


def verify_pair(membership, address, subject, first_id, second_id, *, prepare=False):
    """Validează perechea în ordinea solicitării, fără deschiderea linkurilor."""
    if (not re.fullmatch(r"a[0-9a-f]{6}@qa\.test", address)
            or subject != "Resetează parola Sarbato" or first_id == second_id):
        raise ValueError("Identitate, subiect sau pereche de mesaje M033 incorectă.")
    query = urlencode({"query": "to:" + address, "limit": 4})
    messages = membership.local.mail("search?" + query)["messages"]
    pair = [m for m in messages if m["Subject"] == subject]
    if (len(pair) != 2 or {m["ID"] for m in pair} != {first_id, second_id}
            or any([p["Address"] for p in m["To"]] != [address] for m in pair)):
        raise ValueError("Livrări Mailpit M033 ambigue.")
    try:
        times = {m["ID"]: datetime.fromisoformat(m["Created"].replace("Z", "+00:00")) for m in pair}
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Oră Mailpit invalidă.") from None
    if any(t.tzinfo is None for t in times.values()):
        raise ValueError("Ora Mailpit nu include fusul orar.")
    created = times[second_id].astimezone(timezone.utc)
    if created - times[first_id] < timedelta(seconds=60):
        raise ValueError("Livrările M033 nu sunt separate de cel puțin 60 s.")
    if _link(membership, address, first_id, subject) == _link(membership, address, second_id, subject):
        raise ValueError("Retrimiterea a reutilizat linkul inițial.")
    if not prepare:
        return

    ready = created + timedelta(minutes=30, seconds=2)
    fd, path = tempfile.mkstemp(prefix="sarbato-m033-", suffix=".json", dir="/tmp")
    try:
        with os.fdopen(fd, "w", encoding="ascii") as output:
            os.fchmod(output.fileno(), 0o600)
            json.dump({"email": address, "created": created.isoformat()}, output)
    except BaseException:
        os.unlink(path)
        raise
    print(path, ready.isoformat(), flush=True)
