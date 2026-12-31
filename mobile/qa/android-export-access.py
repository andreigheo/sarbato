#!/usr/bin/env python3
"""M213 · withdraw delegated download access in the picker or before external ZIP output."""
from contextlib import ExitStack, contextmanager
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import select
import signal
import socket
import sys
from time import monotonic, sleep
import traceback
from types import SimpleNamespace
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_resume_inflight import _relay


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


docs = load("android-documents-flow")
team = load("android-studio-revocation")
runner, c, w, qa, require = docs.runner, docs.c, docs.w, docs.qa, docs.require
login, rotation, local = runner.login, runner.rotation, c.local
team.c, team.qa, team.local = c, qa, local
HEIGHT = 1056
DOWNLOAD = "document.download"
FOLDER = "Alte documente"
PRIVATE = "Document privat al organizatorilor"


def hidden(nodes, name, output):
    markers = (name, output, c.TITLE, FOLDER, PRIVATE, "Exportă documente", "Documente selectate",
               "Descarcă arhiva", "Descarci arhiva?", "Fișierul a fost salvat.", "Documente.zip")
    require(nodes and not rotation.fields(nodes) and not any(
        marker in node.get(field, "") for node in nodes for field in ("text", "content-desc", "hint",
                                                                       "state-description")
        for marker in markers), "M213 — titlu privat, selecție sau rezultat de export vizibil după refuz.")


def close_picker():
    for _ in range(4):
        packages = {n.get("package") for n in local.snapshot() if n.get("package")}
        if not packages or not packages <= docs.PICKERS:
            return
        c.back()
        sleep(.4)


def select_downloads(output):
    # Choose the local Downloads root explicitly. Never accept a replacement dialog.
    deadline = monotonic() + 35
    opened = selected = edited = False
    while monotonic() < deadline:
        nodes = docs.picker()
        fields = rotation.fields(nodes)
        if not opened:
            drawer = next((node for node in nodes if node.get("class") == "android.widget.ImageButton"
                           and node.get("bounds", "").startswith("[0,")), None)
            if drawer is not None:
                rotation.tap(drawer)
                opened = True
        elif not selected:
            folder = next((node for node in nodes if node.get("text") in ("Downloads", "Descărcări")
                           and node.get("resource-id") == "android:id/title"), None)
            if folder is not None:
                rotation.tap(folder)
                selected = True
        elif len(fields) == 1 and not edited and fields[0].get("text") in ("Documente.zip", "Documente"):
            rotation.tap(fields[0])
            local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(fields[0].get("text"))))
            local.shell("input", "text", output)
            if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
                c.back()
            edited = True
        elif len(fields) == 1 and edited and fields[0].get("text") == output:
            return
        sleep(.4)
    raise rotation.Failure("M213 — destinația nouă nu a putut fi pregătită.")


def destination_button(output):
    nodes = docs.picker()
    field, = rotation.fields(nodes)
    button, = [node for node in nodes if node.get("class") == "android.widget.Button"
               and node.get("text", "").casefold() in ("save", "salvează")]
    require(field.get("text") == output and button.get("clickable") == "true"
            and docs.archive_uri(output) is None, "M213 — destinație schimbată sau deja ocupată.")
    return button


@contextmanager
def new_destination(output):
    # Only the fresh QA name confirmed in the native picker can be removed.
    button = destination_button(output)
    verified = None

    def check_empty():
        nonlocal verified
        deadline = monotonic() + 6
        uri = docs.archive_uri(output)
        while uri is None and monotonic() < deadline:
            sleep(.25)
            uri = docs.archive_uri(output)
        require(uri is not None and (verified is None or uri == verified),
                "M213 — destinația creată de selector nu poate fi identificată.")
        verified = uri
        require(docs.read_uri(uri) == b"", "M213 — destinația nu este goală.")

    try:
        rotation.tap(button)
        yield check_empty
    finally:
        uri = docs.archive_uri(output)
        if uri is not None:
            require(verified is None or verified == uri, "M213 — destinație înlocuită în afara probei.")
            local.shell("content", "delete", "--uri", uri)
            require(docs.archive_uri(output) is None, "M213 — fișierul ZIP de test nu a fost eliminat.")
            c.note("removed", mime="application/zip")


def denied_return(listener, base, name, output, identity):
    # Each response comes from the actual private API. No document call is expected on this path.
    for route, stage in (("workspaces", "events"), ("me", "account"), (base[1:] + "/bootstrap", "access")):
        require(select.select([listener], [], [], 12)[0], "M213 — verificare absentă la revenirea din selector.")
        nodes = rotation.snapshot()
        hidden(nodes, name, output)
        require(any(node.get("text") == "Se încarcă evenimentele…" for node in nodes)
                and not any("@" in node.get(k, "") for node in nodes for k in ("text", "content-desc", "hint")),
                "M213 — conținut vizibil înainte de recitirea accesului.")
        if stage == "access":
            c.capture("M213-access-waiting", HEIGHT)
        qa.actions.exchange(listener, "GET", route, 200)
        c.note("revalidation", resource=stage, privateHidden=True, status=200)
    nodes = c.screen(team.DENIED)
    hidden(nodes, name, output)
    require(rotation.activity() == identity and {local.EMAIL, "Înapoi la evenimente", "Schimbă contul"}
            <= {n.get("text") for n in nodes}, "M213 — refuzul nu aparține contului de test.")
    # The denial page includes the account email. Record assertions only.
    qa.actions.quiet(listener)
    c.note("export-refused", sameAccount=True, sameActivity=True, privateHidden=True, documentRequests=0)


def signed_download(listener, route):
    # Forward one real request for this run's ID. Never record the temporary
    # download address, headers, request body or response in the QA log.
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        header, payload = qa.actions.qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(header.startswith(f"POST /api/v1/{route} HTTP/".encode("ascii")) and payload == {},
                "M213 — cerere de descărcare diferită.")
        request = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
        with socket.create_connection(rotation.API, timeout=8) as api:
            api.sendall(request[:-2] + b"Connection: close\r\n\r\n" + raw[len(header):])
            response, result = qa.actions.qa.forward_json(api, client)
            require(response.split(b" ", 2)[1] in (b"200", b"201") and result["data"].get("url"),
                    "M213 — autorizarea descărcării a eșuat.")
            c.note("download-issued", status=int(response.split(b" ", 2)[1]))


def late_withdrawal(base, key, output, change, unchanged):
    scope = "?workspaceId=" + str(UUID(base.split("/")[-1]))
    doc = "documents/" + str(UUID(key))
    bootstrap = base[1:] + "/bootstrap"
    c.step("M213 · acces valabil până la verificarea PDF-ului în memoria privată")
    with _relay(c, qa) as listener, docs.local_storage(), new_destination(output) as check_empty:
        for route in ("workspaces", "me", bootstrap, doc + scope, doc + scope, "auth/csrf"):
            qa.actions.exchange(listener, "GET", route, 200)
        signed_download(listener, doc + "/downloads" + scope)
        # Only a successfully copied, digest-checked PDF and a closed temporary ZIP
        # can reach the final list read. Keep its actual response pending.
        require(select.select([listener], [], [], 12)[0], "M213 — ultima verificare nu a început.")
        check_empty()
        change("after-transfer")
        unchanged()
        qa.actions.exchange(listener, "GET", "documents" + scope, 200)
        qa.actions.exchange(listener, "GET", bootstrap, 200)
        rows = w.wait_page("Descărcare", "Nu ai acces la această operație.", "Înapoi acasă")
        require(all(n.get("text") != "Fișierul a fost salvat." for n in rows), "M213 — succes după retragere.")
        qa.actions.quiet(listener)
        check_empty()
        c.note("late-export-denied", checks=2, bytes=0, verifiedBeforeCleanup=True)
    c.click("Înapoi acasă")
    w.home()
    c.click("Schimbă evenimentul")


def export(owner, partner, user, base, membership, messages, name, unchanged, key, late):
    def effective(phase):
        scope = qa.api._request(partner, base + "/bootstrap")
        actor = scope["membership"]
        data = qa.api._request(owner, base + "/members")
        row, = [r for r in data["members"] if r["id"] == membership]
        grants = set(actor["capabilities"])
        require(base == "/workspaces/" + scope["workspace"]["id"] and scope["workspace"]["status"] == "active"
                and actor["id"] == membership and row["userId"] == user and row["email"] == local.EMAIL
                and actor["roleTemplate"] == row["role"] == team.ROLE and row["status"] == "active"
                and set(row["capabilities"]) == grants and "document.read" in grants
                and len(data["members"]) == 2 and not data["invitations"] and qa.inbox(local.EMAIL) == messages,
                "M213 — accesul, rolul sau identitatea coorganizatorului s-a schimbat.")
        c.note("bootstrap", phase=phase, version=row["version"], active=True, read=True, download=DOWNLOAD in grants)
        return row["version"], grants

    version, grants = effective("before")
    require(DOWNLOAD in grants, "M213 — dreptul inițial de descărcare lipsește.")
    docs.open_documents()
    w.wait_page("Documente", name, "Disponibil", "Exportă documente")
    c.click("Exportă documente")
    w.wait_page("Export", FOLDER + " · 1", "Toate datele")
    c.click(FOLDER + " · 1")
    c.click("Alege individual · " + FOLDER)
    nodes = w.wait_page("Export", "Ascunde · " + FOLDER)
    chosen, = [n for n in nodes if n.get("text", "").startswith(name + " · ")]
    require(chosen.get("checked") == "true", "M213 — documentul sintetic nu este selectat.")
    docs.export_selection(1)
    c.capture("M213-access-before", HEIGHT)
    output = "QA" + uuid4().hex[:16] + ".zip"
    require(docs.archive_uri(output) is None, "M213 — destinație deja ocupată.")
    identity = rotation.activity()
    c.click("Descarcă arhiva")
    nodes = c.screen("Descarci arhiva?")
    require(any(c.TITLE in n.get("text", "") and "Documente · 1" in n.get("text", "") for n in nodes),
            "M213 — confirmarea exportului este incompletă.")
    c.dialog_button("Descarcă")
    select_downloads(output)
    destination_button(output)
    expected = version + 1, grants - {DOWNLOAD}

    def change(phase):
        changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                                  csrf=qa.workspace.csrf(owner), body={"version": version,
                                  "capabilityOverrides": [{"capability": DOWNLOAD, "effect": "deny"}]})
        require(changed["id"] == membership and (changed["version"], set(changed["capabilities"])) == expected
                and effective(phase) == expected, "M213 — retragerea nu a afectat exclusiv descărcarea.")

    if late:
        late_withdrawal(base, key, output, change, unchanged)
        unchanged()
    else:
        c.step("M213 · retragerea descărcării în selectorul deschis")
        change("picker")
        unchanged()
        with _relay(c, qa) as listener, new_destination(output) as check_empty:
            denied_return(listener, base, name, output, identity)
            check_empty()
            require(effective("denied") == expected, "M213 — drepturi schimbate după refuz.")
            unchanged()
            qa.actions.quiet(listener)
            hidden(rotation.snapshot(), name, output)
            check_empty()
            c.note("empty-destination", bytes=0, checks=2, verifiedBeforeCleanup=True)
        c.click("Înapoi la evenimente")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()
    require(effective("logout") == expected, "M213 — acces modificat înainte de curățare.")


def exercise(owner, partner, user, initial, late):
    c.step("M213 · conferință privată cu un coorganizator")
    c.sign_in()
    with ExitStack() as cleanup:
        membership = messages = None

        def invite(base):
            nonlocal membership, messages
            before = qa.api._request(owner, base + "/members")
            root, = before["members"]
            require(root["role"] == "couple_owner" and root["userId"] == runner.current_fixture[0]
                    and not before["invitations"], "M213 — echipa inițială nu este izolată.")

            def remove_partner():
                data = qa.api._request(owner, base + "/members")
                for entry in data["invitations"]:
                    if (entry["email"] == local.EMAIL and entry["role"] == team.ROLE and entry["status"] == "pending"
                            and base == "/workspaces/" + entry["workspaceId"]):
                        qa.api._request(owner, base + "/team-invitations/" + str(UUID(entry["id"])),
                                        method="DELETE", csrf=qa.workspace.csrf(owner), expected=204)
                for row in data["members"]:
                    if row["userId"] == user and row["email"] == local.EMAIL and row["role"] == team.ROLE:
                        team.revoke(owner, partner, user, base, str(UUID(row["id"])))
                final = qa.api._request(owner, base + "/members")
                only, = final["members"]
                require(only["id"] == root["id"] and only["role"] == "couple_owner" and not final["invitations"]
                        and not qa.api._request(partner, "/workspaces"), "M213 — curățare a echipei neconfirmată.")
                c.note("team-cleanup", ownerOnly=True)

            cleanup.callback(remove_partner)
            membership, messages = team.invite(owner, partner, user, base, initial)
            return partner

        base, _ = w.prepare(owner, draft_author=invite)
        rights = runner.test_plan(owner, base, "PLUS")
        require({"team.update_role", "team.remove", "document.delete", "document.read"} <= rights,
                "M213 — drepturi insuficiente ale proprietarului.")
        workspace = str(UUID(base.split("/")[-1]))
        scope = "?workspaceId=" + workspace
        name = "QA" + uuid4().hex[:16] + ".pdf"
        pdf = docs.sample_pdf()

        def documents():
            return qa.api._request(owner, "/documents" + scope)["items"]

        def inspect():
            item, = documents()
            key = str(UUID(item["id"]))
            doc = qa.api._request(owner, "/documents/" + key + scope)
            version, = doc["versions"]
            require(doc["workspaceId"] == workspace and doc["id"] == key and doc["createdById"] == user
                    and doc["vendorOrganizationId"] is None and doc["title"] == version["fileNameSnapshot"] == name
                    and doc["documentType"] == "OTHER" and doc["classification"] == "WEDDING_PRIVATE"
                    and not doc["grants"] and not doc["links"] and doc["currentVersionId"] == version["id"]
                    and version["contentType"] == "application/pdf" and version["versionNumber"] == 1
                    and int(version["sizeBytes"]) == len(pdf) and version["contentHash"] == sha256(pdf).hexdigest(),
                    "M213 — documentul nu corespunde singurului PDF sintetic.")
            return key, version["id"], doc["status"]

        def remove_pdf():
            if documents():
                key, _, _ = inspect()
                removed = qa.api._request(owner, "/documents/" + key + scope, method="DELETE",
                                          csrf=qa.workspace.csrf(owner))
                require(removed["id"] == key and removed["status"] == "DELETED" and not documents(),
                        "M213 — PDF sintetic rămas după curățare.")
            c.note("document-cleanup", documents=0)

        require(not documents(), "M213 — există documente anterioare.")
        cleanup.callback(remove_pdf)
        c.step("M213 · încărcarea unui singur PDF privat și așteptarea verificării")
        docs.open_documents()
        c.screen("Nu am găsit documente.")
        with docs.local_storage(), docs.download(name, "application/pdf", pdf):
            c.click("Încarcă document")
            docs.choose_file(name)
            w.wait_page("Document nou", name, "Tip · " + FOLDER)
            require(c.controls("Clasificare privată · organizatori").get("checked") == "true",
                    "M213 — clasificarea privată nu a fost păstrată.")
            c.click("Salvează")
            w.wait_page(name, FOLDER, PRIVATE)
            deadline = monotonic() + 120
            while True:
                saved = inspect()
                if saved[2] == "AVAILABLE":
                    break
                require(saved[2] == "PROCESSING" and monotonic() < deadline, "M213 — PDF indisponibil.")
                sleep(2)

        def unchanged():
            require(inspect() == saved, "M213 — versiune sau document modificat.")
            readable = qa.api._request(partner, "/documents/" + saved[0] + scope)
            require(readable["id"] == saved[0] and readable["currentVersionId"] == saved[1]
                    and readable["status"] == "AVAILABLE", "M213 — citirea a fost retrasă odată cu descărcarea.")

        unchanged()
        export(owner, partner, user, base, membership, messages, name, unchanged, saved[0], late)
        w.assert_empty(owner, base)


def run(late=False):
    w.installed_apk()
    require(not qa.private_env() and qa.actions.rotation is rotation, "M213 — mediu local cu Mailpit necesar.")
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "M213 — instanță privată neidentificată.")
        info = local.mail("info")
        require(info and not any(info.get(k) for k in ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled",
                                                       "ForwardEnabled")), "M213 — livrarea locală nu este confirmată.")
        address = "owner" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16)) as (owner, owner_id, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (partner, user, initial), \
                rotation.reverse(port), ExitStack() as stack:
            require(owner_id != user, "M213 — conturi identice.")
            runner.current_fixture = owner_id, owner, stack
            try:
                exercise(owner, partner, user, initial, late)
            except (Exception, SystemExit, KeyboardInterrupt):
                try:
                    close_picker()
                    c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["after-transfer"]):
        sys.exit("Utilizare — android-export-access.py OUTPUT [after-transfer]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        late = len(sys.argv) == 3
        run(late)
        print("PASS M213 · descărcare retrasă " + ("după transferul privat" if late else "în selector")
              + ", destinație goală, acces curățat.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M213", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
