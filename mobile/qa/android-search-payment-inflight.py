#!/usr/bin/env python3
"""M055 · android-search-payment-inflight.py OUTPUT · localQa 500×1055, Mailpit local."""
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import sys
from time import monotonic
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_resume_inflight import _relay
from android_search_relay import search_paths

spec = spec_from_file_location("payments", Path(__file__).with_name("android-search-payment-access.py"))
payments = module_from_spec(spec)
spec.loader.exec_module(payments)
access, fixture = payments.access, payments.fixture
c, w, qa, require = payments.c, payments.w, payments.qa, payments.require
local, login, rotation, team = payments.local, payments.login, payments.rotation, payments.team
TERM, TASK, GUEST = payments.TERM, payments.TASK, payments.GUEST


def loading(identity):
    nodes = rotation.snapshot()
    payments.hidden_payment(nodes)
    access.hidden(nodes, TASK, GUEST, "PARTICIPANȚI", "SARCINI", "@", "://", "token=")
    require(rotation.activity() == identity and any(n.get("text") == "Se verifică…" for n in nodes),
            "M055 — rezultatele au apărut înainte de verificarea drepturilor.")


def checked_read(listener, path, inspect):
    """Keep the original GET response in memory until the independent check completes."""
    client, peer = listener.accept()
    with client:
        started = monotonic()
        reply = bytearray()

        class Held:
            def __init__(self):
                self.makefile = client.makefile
                self.settimeout = client.settimeout
                self.sendall = reply.extend

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

        qa.actions.exchange(SimpleNamespace(accept=lambda: (Held(), peer)), "GET", path, 200)
        inspect(json.loads(reply.partition(b"\r\n\r\n")[2])["data"])
        elapsed = monotonic() - started
        require(elapsed < 11 and not select.select([client, listener], [], [], 0)[0],
                "M055 — răspuns întârziat, conexiune închisă sau cerere paralelă.")
        client.sendall(reply)
        return round(elapsed * 1000)


def exercise(owner, owner_id, partner, user, initial):
    c.step("M055 · conferință privată cu o tranșă, o sarcină și un participant")
    with ExitStack() as cleanup:
        membership = messages = None

        def invite(base):
            nonlocal membership, messages
            data = qa.api._request(owner, base + "/members")
            root, = data["members"]
            account = qa.api._request(partner, "/me")["user"]
            require(not data["invitations"] and root["userId"] == owner_id != user
                    and root["role"] == "couple_owner" and root["status"] == "active"
                    and account["id"] == user and root["email"] != local.EMAIL == account["email"],
                    "M055 — identitate sau echipă diferită.")
            cleanup.callback(lambda: fixture.cleanup_failed_invite(
                owner, partner, base, root, local.EMAIL, user, membership))
            membership, messages = team.invite(owner, partner, user, base, initial)
            return partner

        base, grants = w.prepare(owner, draft_author=invite)
        before = fixture.grants(partner, base, membership)
        after = before - {"budget.read"}
        required = {"budget.read", "payment.read", access.SEARCH, "task.read", access.GUEST_READ}
        require(required <= before and required | {"team.update_role", "team.remove", "task.write", "task.delete",
                "guest.write", "guest.archive", "budget.write", "payment.write"} <= grants,
                "M055 — acces inițial insuficient.")
        task, guest, group = access.seed(owner, base, cleanup)
        schedule = payments.seed_schedule(owner, base, cleanup)

        def readback():
            return [qa.api._request(owner, base + path) for path in (
                "/budget", "/payment-schedules", "/payments", "/tasks/" + task, "/guests/" + guest, "/households/" + group)]

        original = readback()
        entry, = original[1]["items"]
        require(entry["id"] == schedule and entry["name"] == payments.TITLE and entry["status"] == "UPCOMING"
                and entry["amountMinor"] == 32000 and entry["paidMinor"] == 0 and entry["currency"] == "RON"
                and not original[2]["items"], "M055 — tranșă inițială diferită.")

        def matches(data):
            # /search authorizes payment_schedule by payment.read alone. Android
            # needs budget.read as well, even when the second response still has the title.
            rows = data["items"]
            require(len(rows) == 3 and {(r["type"], r["id"], r["title"]) for r in rows} == {
                ("task", task, TASK), ("guest", guest, GUEST), ("payment_schedule", schedule, payments.TITLE)},
                "M055 — cele trei rezultate așteptate nu au fost returnate de serviciu.")

        def rights(data, expected):
            require(base == "/workspaces/" + data["workspace"]["id"] and data["membership"]["id"] == membership
                    and set(data["membership"]["capabilities"]) == expected,
                    "M055 — Android a primit alt eveniment, alt membru sau alte drepturi.")

        def revoke_with_response_pending(data):
            require(data == original[1], "M055 — răspunsul în așteptare nu conține tranșa verificată.")
            c.note("schedule-held", schedules=1, status=200)
            fixture.restrict_budget(owner, partner, user, base, membership, before)
            loading(identity)
            c.note("changed-before-release", budget=False, payments=True)

        matches(qa.api._request(partner, base + access.QUERY))
        c.sign_in(expected="Evenimentele mele")
        w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
        c.click(c.TITLE)
        w.home()
        w.enter_more()
        c.click(access.FIELD)
        w.wait_page("Căutare", "Caută")
        c.fill(access.FIELD, TERM)
        identity = rotation.activity()
        bootstrap = base[1:] + "/bootstrap"
        search, *documents = search_paths(base, TERM, before)
        c.step("M055 · retragerea citirii bugetului înainte de livrarea tranșei")
        with _relay(c, qa) as listener:
            try:
                c.click("Caută")
                checked_read(listener, search, matches)
                for path in documents:
                    qa.actions.exchange(listener, "GET", path, 200)
                checked_read(listener, bootstrap, lambda data: rights(data, before))
                elapsed = checked_read(listener, base[1:] + "/payment-schedules", revoke_with_response_pending)
                c.note("schedule-released", elapsedMs=elapsed)

                c.step("M055 · recitirea accesului și a căutării fără afișarea tranșei")
                for path in (bootstrap, *search_paths(base, TERM, after)):
                    require(select.select([listener], [], [], 12)[0], "M055 — revalidare incompletă.")
                    loading(identity)
                    if path == bootstrap:
                        checked_read(listener, path, lambda data: rights(data, after))
                    elif path == search:
                        checked_read(listener, path, matches)
                    else:
                        qa.actions.exchange(listener, "GET", path, 200)
                nodes = w.wait_page("Căutare", "SARCINI", TASK, "PARTICIPANȚI", GUEST)
                payments.search_rows(nodes, False)
                qa.actions.quiet(listener)
                require(rotation.activity() == identity, "M055 — altă activitate după recitire.")
                payments.search_rows(rotation.snapshot(), False)
                c.capture("M055-inflight-budget-denied", fixture.HEIGHT)
                c.note("filtered", sameActivity=True, retainedTerm=True, serviceRows=3, visibleRows=2,
                       staleTitle=False, staleBalance=False, bootstrap=2, searches=2, documents=2 * len(documents),
                       scheduleReads=1, budgetReads=0, paymentReads=0, writes=0)
                c.back()
                w.more()
                qa.actions.quiet(listener)
            except (Exception, SystemExit, KeyboardInterrupt):
                login.stop_localqa()
                raise
        c.click("Schimbă evenimentul")
        w.wait_page("Evenimentele mele", c.TITLE)
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        require(fixture.grants(partner, base, membership) == after and qa.inbox(local.EMAIL) == messages
                and readback() == original and qa.api._request(partner, base + "/payment-schedules") == original[1],
                "M055 — drepturile, mesajele sau înregistrările s-au schimbat.")
        w.assert_empty(owner, base)
        c.note("verified-before-cleanup", logout=True, resourcesUnchanged=True, partnerScheduleRead=200)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(not qa.private_env() and qa.actions.rotation is rotation and fixture.HEIGHT == 1055
                and local.SERIAL == "emulator-5580" and local.PKG == "ro.sarbato.mobile.localqa",
                "M055 — profil local incorect.")
        info = local.mail("info")
        require(isinstance(info, dict) and info and not any(info.get(k) for k in
                ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled", "ForwardEnabled")),
                "M055 — livrare exclusiv în Mailpit neconfirmată.")
        fixture.exercise = exercise
        fixture.run()
        print("PASS M055 · acces la buget retras în timpul căutării, tranșa și soldul ascunse.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
