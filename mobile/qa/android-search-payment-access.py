#!/usr/bin/env python3
"""M055 · android-search-payment-access.py OUTPUT · localQa 500×1055, Mailpit local."""
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_resume_inflight import _relay
from android_search_relay import search_paths

spec = spec_from_file_location("revoke", Path(__file__).with_name("android-search-task-revoke.py"))
revoke = module_from_spec(spec)
spec.loader.exec_module(revoke)
access, fixture = revoke.access, revoke.fixture
c, w, qa, require = access.c, access.w, access.qa, access.require
local, login, rotation, team = access.local, access.login, access.rotation, access.team
edit = access.load("android-budget-edit-flow")
edit.qa = qa  # The same private API and session as the two-account fixture.
TERM, TASK, GUEST = access.TERM, access.TASK, access.GUEST
READ, TITLE, AMOUNT = "payment.read", "Avans " + TERM, "320,00 RON"


def seed_schedule(owner, base, cleanup):
    group, line = edit.seed(owner, base, with_payment=False)

    def remove(path, key, identifier, label):
        source = "/budget" if path.startswith("/budget/") else path
        rows = qa.api._request(owner, base + source)[key]
        row, = [v for v in rows if v["id"] == identifier]
        require(base == "/workspaces/" + row["workspaceId"] and row["name"] == label
                and row["version"] > 0 and not row.get("paidMinor"), "M055 — altă resursă la curățare.")
        headers = {"X-CSRF-Token": qa.workspace.csrf(owner), "If-Match": f'"{row["version"]}"'}
        request = Request(qa.api._BASE + base + path + "/" + str(UUID(identifier)), method="DELETE", headers=headers)
        with owner.open(request, timeout=12) as response:
            deleted = json.load(response)["data"]
            require(response.status == 200 and deleted["id"] == identifier and deleted["deleted"],
                    "M055 — curățare financiară neconfirmată.")
        c.note("resource-cleanup", kind=path)

    cleanup.callback(remove, "/budget/categories", "categories", group, edit.CATEGORY)
    cleanup.callback(remove, "/budget/items", "items", line, edit.LINE)
    due = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(timespec="seconds").replace("+00:00", "Z")
    payload = dict(name=TITLE, budgetItemId=line, amountMinor=32000, currency="RON", dueAt=due, sequence=1)
    headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
               "Idempotency-Key": str(uuid4())}
    request = Request(qa.api._BASE + base + "/payment-schedules", method="POST",
                      data=json.dumps(payload).encode(), headers=headers)
    with owner.open(request, timeout=16) as response:
        schedule = json.load(response)["data"]
        require(response.status == 201 and base == "/workspaces/" + schedule["workspaceId"]
                and schedule["budgetItemId"] == line, "M055 — altă poziție sau alt eveniment.")
    identifier = str(UUID(schedule["id"]))
    cleanup.callback(remove, "/payment-schedules", "items", identifier, TITLE)
    return identifier


def search_rows(nodes, visible):
    access.hidden(nodes, "@", "://", "token=", "Reîncearcă căutarea", "Nu am putut verifica documentele")
    field, = rotation.fields(nodes)
    require(field.get("text") == TERM and field.get("enabled") == "true", "M055 — termen pierdut.")
    revoke.row(nodes, TASK)
    revoke.row(nodes, GUEST)
    if visible:
        row = revoke.row(nodes, TITLE)
        require([v.get("text") for v in row.iter("node") if v.get("text")] == [TITLE, "De plată", AMOUNT]
                and any(v.get("content-desc") == "Rest de plată · " + AMOUNT for v in row.iter("node")),
                "M055 — stare sau sold inițial incorect.")
        return row
    hidden_payment(nodes)


def hidden_payment(nodes):
    access.hidden(nodes, "Avans", "PLĂȚI", "De plată", "Rest de plată", "RON", "320,00", edit.LINE,
                  "Scadență", "Înregistrează o plată", "Poziția nu mai este disponibilă")


def exercise(owner, owner_id, partner, user, initial):
    c.step("M055 · conferință privată, tranșă fără plăți, sarcină și participant")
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
                    "M055 — conturi diferite de cele sintetice.")
            cleanup.callback(lambda: fixture.cleanup_failed_invite(
                owner, partner, base, root, local.EMAIL, user, membership))
            membership, messages = team.invite(owner, partner, user, base, initial)
            return partner

        base, grants = w.prepare(owner, draft_author=invite)
        required = {READ, "budget.read", access.SEARCH, "task.read", access.GUEST_READ}
        require(required | {"team.update_role", "team.remove", "task.write", "task.delete", "guest.write",
                            "guest.archive", "budget.write", "payment.write"} <= grants,
                "M055 — drepturi insuficiente pentru pregătire și curățare.")

        def effective():
            data = qa.api._request(owner, base + "/members")
            member, = [m for m in data["members"] if m["id"] == membership]
            rights = fixture.grants(partner, base, membership)
            require(len(data["members"]) == 2 and not data["invitations"] and member["userId"] == user
                    and member["email"] == local.EMAIL and member["role"] == team.ROLE and member["status"] == "active"
                    and set(member["capabilities"]) == rights and qa.inbox(local.EMAIL) == messages,
                    "M055 — echipă, mesaje sau permisiuni neașteptate.")
            return member["version"], rights

        version, before = effective()
        require(required <= before, "M055 — acces inițial insuficient.")
        task, guest, group = access.seed(owner, base, cleanup)
        schedule = seed_schedule(owner, base, cleanup)

        def readback():
            return [qa.api._request(owner, base + path) for path in (
                "/budget", "/payment-schedules", "/payments", "/tasks/" + task, "/guests/" + guest, "/households/" + group)]

        original = readback()
        entry, = original[1]["items"]
        require(entry["id"] == schedule and entry["name"] == TITLE and entry["status"] == "UPCOMING"
                and entry["paidMinor"] == 0 and entry["amountMinor"] == 32000 and entry["currency"] == "RON"
                and original[0]["plan"]["currency"] == "RON" and not original[2]["items"],
                "M055 — registrul inițial nu corespunde tranșei.")

        def matches(account, visible):
            items = qa.api._request(account, base + access.QUERY)["items"]
            expected = {("task", task, TASK), ("guest", guest, GUEST)}
            if visible:
                expected.add(("payment_schedule", schedule, TITLE))
            require(len(items) == len(expected) and {(i["type"], i["id"], i["title"]) for i in items} == expected,
                    "M055 — rezultate diferite de drepturile efective.")

        matches(owner, True)
        matches(partner, True)
        c.sign_in(expected="Evenimentele mele")
        w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
        c.click(c.TITLE)
        w.home()
        w.enter_more()
        c.click(access.FIELD)
        w.wait_page("Căutare", "Caută")
        c.fill(access.FIELD, TERM)
        route = base[1:]
        markers = ("Căutare", "SARCINI", TASK, "PARTICIPANȚI", GUEST)
        with _relay(c, qa) as listener:
            try:
                c.click("Caută")
                for path in (*search_paths(base, TERM, before), route + "/bootstrap", route + "/payment-schedules",
                             route + "/bootstrap"):
                    qa.actions.exchange(listener, "GET", path, 200)
                search_rows(w.wait_page(*markers, "PLĂȚI", TITLE, AMOUNT), True)
                identity = rotation.activity()
                qa.actions.quiet(listener)
                c.capture("M055-payment-visible", fixture.HEIGHT)
                c.step("M055 · retragerea exclusivă a accesului la plăți în prim-plan")
                require(effective() == (version, before), "M055 — echipă modificată înainte de probă.")
                changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                                          csrf=qa.workspace.csrf(owner), body={"version": version,
                                          "capabilityOverrides": [{"capability": READ, "effect": "deny"}]})
                expected = version + 1, before - {READ}
                require(changed["id"] == membership and changed["userId"] == user
                        and (changed["version"], set(changed["capabilities"])) == expected and effective() == expected,
                        "M055 — alte drepturi modificate.")
                # Only this independent web session probes the service denials.
                for path in ("/payment-schedules", "/payments"):
                    access.forbidden(partner, base + path)
                matches(partner, False)
                matches(owner, True)
                c.note("service-access", schedules=403, payments=403, budget=True, planning=True)

                c.step("M055 · apăsarea tranșei vechi fără citiri de buget sau plăți")
                row = search_rows(rotation.snapshot(), True)
                require(rotation.activity() == identity, "M055 — activitatea a fost recreată.")
                qa.actions.quiet(listener)
                rotation.tap(row)
                # The relay rejects every other request before forwarding it to the real API.
                for path in (route + "/bootstrap", *search_paths(base, TERM, expected[1])):
                    require(select.select([listener], [], [], 12)[0], "M055 — revalidare incompletă.")
                    loading = rotation.snapshot()
                    hidden_payment(loading)
                    access.hidden(loading, TASK, GUEST, "PARTICIPANȚI", "SARCINI")
                    require(rotation.activity() == identity and any(n.get("text") == "Se verifică…" for n in loading),
                            "M055 — ecran de verificare absent.")
                    qa.actions.exchange(listener, "GET", path, 200)
                nodes = w.wait_page(*markers)
                search_rows(nodes, False)
                require(rotation.activity() == identity, "M055 — altă activitate după refuz.")
                qa.actions.quiet(listener)
                c.capture("M055-payment-denied", fixture.HEIGHT)
                c.note("android-denied", sameActivity=True, retainedTerm=True, remainingRows=2, staleBalance=False,
                       bootstrap=1, searches=1, documents=int("document.read" in before),
                       budgetReads=0, scheduleReads=0, paymentReads=0, writes=0)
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
        require(effective() == expected and readback() == original, "M055 — resurse sau acces modificate.")
        matches(partner, False)
        w.assert_empty(owner, base)
        c.note("verified-before-cleanup", logout=True, resourcesUnchanged=True)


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
        print("PASS M055 · tranșă retrasă, fără citiri financiare la apăsare.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
