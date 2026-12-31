#!/usr/bin/env python3
"""M034, două linkuri din reset-resend-prepare, primul revocat și al doilea expirat."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import signal
import stat
import sys
from urllib.parse import urlencode

sys.dont_write_bytecode = True
from android_reset_delivery import verify_pair

spec = spec_from_file_location("reset", Path(__file__).with_name("android-password-reset-api.py"))
reset = module_from_spec(spec)
spec.loader.exec_module(reset)
actions, require, membership = reset.actions, reset.require, reset.membership
stage = "citirea orei de livrare"


def prepared(path):
    require(re.fullmatch(r"/tmp/sarbato-m033-[a-z0-9_]{8}\.json", path), "Cale incorectă.")
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "r", encoding="ascii") as source:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o600
                and info.st_uid == os.getuid() and info.st_nlink == 1 and 0 < info.st_size <= 256,
                "Fișier de test neconfirmat.")
        data = json.loads(source.read(257))
    require(set(data) == {"email", "created"} and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", data["email"]),
            "Identitate nesintetică.")
    created = datetime.fromisoformat(data["created"])
    require(created.tzinfo == timezone.utc and datetime.now(timezone.utc) >= created + timedelta(
        minutes=30, seconds=2), "Expirarea reală nu a avut loc.")
    return data["email"], created, info


def run(path):
    global stage
    address, created, original = prepared(path)
    stage = "perechea Mailpit de la M033"
    with reset.private_relay() as listener:
        previous = membership.inbox(address)
        query = urlencode({"query": "to:" + address, "limit": 4})
        items = reset.local.mail("search?" + query)["messages"]
        pair = sorted((datetime.fromisoformat(m["Created"].replace("Z", "+00:00")), m["ID"])
                      for m in items if m["Subject"] == actions.RESET)
        require(len(items) == 3 and len(pair) == 2 and pair[1][0] == created, "Mesaje neașteptate.")
        verify_pair(membership, address, actions.RESET, pair[0][1], pair[1][1])
        for (_, identifier), status, title in zip(pair, (400, 410), (reset.INVALID, "Linkul a expirat")):
            stage = f"link M033 → M034, refuz {status}"
            link = reset.reset_link(address, identifier)
            button, secret = reset.fill_reset(listener, reset.open_reset(listener, link))
            reset.submit_reset(listener, link, button, secret, status=status)
            del secret, link
            stage = f"recuperare după {status}"
            again, nodes = reset.intents.wait_for(reset.local, "Button", reset.AGAIN)
            require(not reset.rotation.fields(nodes) and any(n.get("text") == title for n in nodes)
                    and all(n.get("text") != reset.SUCCESS for n in nodes), "Rezultat M034 incorect.")
            reset.rotation.tap(again)
            actions.reset_form("")
            actions.quiet(listener)
            require(membership.inbox(address) == previous, "Livrare suplimentară la refuz.")
            reset.qa.no_saved_session()
            print(f"PASS M034 — {status}, mesaj corect, M032 gol fără trimitere automată sau sesiune.", flush=True)
    require(os.path.samestat(original, os.stat(path, follow_symlinks=False)), "Fișier temporar schimbat.")
    os.unlink(path)
    print("PASS M034 — primul link revocat la retrimitere, al doilea expirat după 30 min în NestJS.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-password-reset-expired.py FIȘIER")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(sys.argv[1])
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M034 — {stage} ({type(error).__name__})")
