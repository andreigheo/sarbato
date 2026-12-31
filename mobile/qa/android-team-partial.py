#!/usr/bin/env python3
"""M204. Two public tasks, one real version conflict after Android opens its confirmation."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import sys
import traceback
from types import SimpleNamespace
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("team_loss", Path(__file__).with_name("android-team-loss.py"))
t = module_from_spec(spec)
spec.loader.exec_module(t)
m, c, qa, login, local, rotation, require = t.m, t.c, t.qa, t.login, t.local, t.rotation, t.require
TITLES = ("Pregatire sala", "Verificare sunet")
REVISED = "Program revizuit"
RECIPIENT = "Test Mobil (tu)"


def path(base, row):
    return base + "/tasks/" + str(UUID(row["id"]))


def write_fixture(owner, base, payload, previous=None):
    headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
    if previous is None:
        route, method, status = base + "/tasks", "POST", 201
        headers["Idempotency-Key"] = str(uuid4())
    else:
        route, method, status = path(base, previous), "PATCH", 200
        headers["If-Match"] = str(previous["version"])
        require(qa.api._request(owner, route) == previous, "Versiune schimbată înainte de conflict.")
    request = Request(qa.api._BASE + route, method=method, data=json.dumps(payload).encode(), headers=headers)
    with owner.open(request, timeout=16) as response:
        require(response.status == status, "Pregătirea sarcinii nu a fost confirmată.")
        row = json.load(response)["data"]
    require(qa.api._request(owner, path(base, row)) == row and row["status"] == "not_started"
            and row["isPrivate"] is False and all(row[k] == value for k, value in payload.items()),
            "Sarcina recitită este diferită.")
    if previous is not None:
        require(row == dict(previous, title=REVISED, version=previous["version"] + 1, updatedAt=row["updatedAt"]),
                "Redenumirea a modificat alte date.")
    return row


def select_in_display_order(tasks):
    nodes = c.screen("Sarcini active vizibile · 2")
    require({c.TITLE, m.COLLEAGUE, "Retragi accesul?"} <= {n.get("text") for n in nodes},
            "Alt panou de revocare.")
    m.self_transfer()
    boxes = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    boxes.sort(key=lambda n: int(re.findall(r"-?\d+", n.get("bounds"))[1]))
    labels = [box.get("text") for box in boxes]
    require(len(labels) == 2 and set(labels) == set(tasks), "Sarcini diferite în panou.")
    edge = 0
    for box, label in zip(boxes, labels):
        edge = m.target(box, label, edge)
        rotation.tap(m.checked(label, False))
    for label in labels:
        m.checked(label, True)
    m.capture("M204-partial-selected")
    m.press("Preiau sarcinile bifate")
    confirm_visible()
    m.capture("M204-partial-confirm")
    c.note("panel-order", order=[TITLES.index(label) for label in labels])
    return tuple(tasks[label] for label in labels)


def confirm_visible():
    nodes = c.screen("Reatribui sarcinile?")
    require(any("2 sarcini → " + RECIPIENT in n.get("text", "") for n in nodes)
            and any(n.get("resource-id") == "android:id/button1" and n.get("text", "").casefold() == "reatribuie"
                    and n.get("enabled") == "true" for n in nodes), "Altă confirmare de reatribuire.")


def forward_assignment(listener, route, first, recipient):
    # Validate exactly one Android PATCH before forwarding. Never log headers, bodies or identifiers.
    client, _ = listener.accept()
    with client:
        client.settimeout(12)
        raw = bytearray()
        header, data = qa.actions.qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(header.startswith(f"PATCH /api/v1{route} HTTP/".encode()) and
                re.findall(rb"(?im)^if-match:[ \t]*\"(\d+)\"\r?$", header) == [str(first["version"]).encode()]
                and data == {"assigneeMembershipId": recipient}, "Cerere de reatribuire neașteptată.")
        close = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
        with socket.create_connection(rotation.API, timeout=12) as api:
            api.sendall(close[:-2] + b"Connection: close\r\n\r\n" + raw[len(header):])
            response, result = qa.actions.qa.forward_json(api, client)
        require(response.split(b" ", 2)[1] == b"200", "Transferul primei sarcini nu a reușit.")
        saved = result["data"]
        require(saved == dict(first, assigneeMembershipId=recipient, assigneeName="Test Mobil",
                              updatedAt=saved["updatedAt"], version=first["version"] + 1),
                "Prima sarcină are alte modificări.")
        return saved


def conflict(owner, base, first, second, recipient):
    # Only the second row, as ordered in the sheet, changes while confirmation is open.
    revised = write_fixture(owner, base, {"title": REVISED}, previous=second)
    require(qa.api._request(owner, path(base, first)) == first, "Prima sarcină a fost mutată înainte de acord.")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        c.sleep(7)  # Let the previous direct Nest keep-alive expire.
        confirm_visible()
        qa.actions.quiet(listener)
        c.dialog_button("Reatribuie")

        def read(route, name):
            qa.actions.exchange(listener, "GET", route.lstrip("/"), 200)
            c.note("android-read", resource=name, status=200)

        read(path(base, first), "first-before")
        read(base + "/members", "team")
        read("/auth/csrf", "csrf")
        saved = forward_assignment(listener, path(base, first), first, recipient)
        c.note("android-patch", resource="first", status=200, version=saved["version"])
        read(path(base, first), "first-after")
        read(path(base, second), "second")
        qa.actions.quiet(listener)
        nodes = c.screen("Reatribuire incompletă")
        require(any("Modificări confirmate · 1 din 2" in n.get("text", "") for n in nodes),
                "Rezumat incorect după conflict.")
        m.capture("M204-partial-conflict")
        qa.actions.quiet(listener)
        c.note("android-transfer", firstPatch=200, firstReadback=200, secondRead=200, secondPatch=0,
               confirmed=1, selected=2, revocations=0)
    return saved, revised


def remaining():
    nodes = c.screen("Sarcini active vizibile · 1")
    require({c.TITLE, m.COLLEAGUE} <= {n.get("text") for n in nodes}
            and [n.get("text") for n in nodes if n.get("class") == "android.widget.CheckBox"] == [REVISED]
            and not any(n.get("text") in TITLES for n in nodes), "Panoul păstrează sarcini vechi.")
    m.checked(REVISED, False)
    m.self_transfer()


def exercise(owner, owner_id, viewer, port):
    colleague, viewer_id, _ = viewer
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    root = qa.api._request(owner, base + "/bootstrap")["membership"]
    require({"team.invite", "team.remove", "task.read", "task.write", "task.assign"} <= set(root["capabilities"])
            and owner_id != viewer_id and not qa.api._request(owner, base + "/tasks")["items"],
            "Drepturi sau eveniment inițial diferite.")
    member, _ = t.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require("task.read" in member["capabilities"] and not {"task.write", "team.remove"}.intersection(
        member["capabilities"]), "Colegul nu este vizualizator.")

    def memberships():
        data = qa.api._request(owner, base + "/members")
        require(len(data["members"]) == 2 and not data["invitations"], "Echipa s-a schimbat.")
        versions = []
        for client, user, email, role, original in (
                (owner, owner_id, local.EMAIL, "couple_owner", root),
                (colleague, viewer_id, m.COLLEAGUE, "viewer", member)):
            active = qa.api._request(client, base + "/bootstrap")["membership"]
            require(active["id"] == original["id"] and set(active["capabilities"]) == set(original["capabilities"]),
                    "Drepturile efective s-au schimbat.")
            versions.append(t.check_member(data, user, email, role, active))
        return versions

    before = memberships()
    tasks = {title: write_fixture(owner, base, dict(title=title, assigneeMembershipId=member["id"]))
             for title in TITLES}
    require(len({task["id"] for task in tasks.values()}) == 2, "Sarcini duplicate.")
    with rotation.reverse(port):
        c.sign_in("Evenimentele mele")
        m.open_team()
        m.open_member()
        m.press("Revocă accesul")
        first, second = select_in_display_order(tasks)
    c.step("M204 · conflict la a doua sarcină în ordinea panoului")
    saved, revised = conflict(owner, base, first, second, root["id"])

    def verify():
        require(memberships() == before, "Versiunea proprietarului sau a colegului s-a schimbat.")
        keys = ("id", "title", "assigneeMembershipId", "version", "status", "isPrivate")
        for client in (owner, colleague):
            page = qa.api._request(client, base + "/tasks")
            require(len(page["items"]) == 2 and not page.get("nextCursor"), "Lista sarcinilor diferă.")
            for expected in (saved, revised):
                row, = [item for item in page["items"] if item["id"] == expected["id"]]
                detail = qa.api._request(client, path(base, expected))
                require(all(row[k] == detail[k] == expected[k] for k in keys)
                        and (client is not owner or detail == expected), "Date diferite după conflict.")
        c.note("readback", ownerActive=True, viewerActive=True, membershipVersions=before,
               firstVersions=[first["version"], saved["version"]], secondVersions=[second["version"], revised["version"]],
               firstOwner=True, secondViewer=True, viewerTaskDetails=2)

    verify()
    with rotation.reverse(port):
        c.dialog_button("Verifică")
        remaining()
        m.capture("M204-partial-reloaded")
        m.press("Renunță")
        c.screen("Drepturi în echipă")
        c.back()
        c.screen("Membri")
        c.back()
        c.screen("Mai mult")
        c.click("Schimbă evenimentul")
        c.screen("Evenimentele mele")
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        verify()


def run():
    require(m.HEIGHT == 1057 and not os.getenv("ADB_TRACE") and not qa.private_env()
            and local.PKG == "ro.sarbato.mobile.localqa" and local.SERIAL == "emulator-5580"
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS and qa.actions.rotation is rotation,
            "Profil localQa incorect.")
    m.team.load("android-workspace-tour").installed_apk()
    with qa.private_api(journey=True):
        rotation.preflight(m.HEIGHT)
        login.qa.no_saved_session()
        require(float(local.shell("settings", "get", "system", "font_scale")) == 1.0,
                "Proba folosește scara normală de text.")
        host, port = rotation.API
        info = local.mail("info")
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1"
                and isinstance(info, dict) and info and not any(info.get(k) for k in
                ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled", "ForwardEnabled")),
                "API privată sau Mailpit local neconfirmate.")
        c.step("M204 · conferință sintetică, doi membri și două sarcini")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, owner_id, _), qa.new_account(
                m.COLLEAGUE, "Test9" + secrets.token_hex(16)) as viewer:
            try:
                exercise(owner, owner_id, viewer, port)
            except (Exception, SystemExit, KeyboardInterrupt):
                try:
                    with rotation.reverse(port):
                        c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-partial.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M204 · prima sarcină transferată, a doua redenumită, accesul ambilor membri păstrat.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
