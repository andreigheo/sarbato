#!/usr/bin/env python3
"""M010 · concurență reală la prima salvare, fără repetarea creării."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import socket
import sys
import traceback
from types import SimpleNamespace
from urllib.request import Request
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("workspace", Path(__file__).with_name("android-workspace-tour.py"))
w = module_from_spec(spec)
spec.loader.exec_module(w)
c, qa, login, local, rotation, require = w.tour, w.qa, w.login, w.local, w.rotation, w.require
FORM, CONFLICT = "Numele și data", "Datele s-au schimbat"
LOCAL = ("AnaTest", "MihaiTest", c.TITLE)
REMOTE = ("MariaTest", "DanTest", "Nunta de toamna")
DATE, DAY = "2027-09-12", "12 septembrie 2027"
SECTIONS = ("location", "guests", "budget", "style", "existingProgress", "planningPreferences")


def write(listener, method, path, status, before):
    """Transmite octeții originali numai după verificarea cererii și pregătirea celeilalte sesiuni."""
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        header, payload = qa.actions.qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(header.startswith(f"{method} /api/v1/{path} HTTP/".encode("ascii"))
                and re.findall(rb"(?im)^host:[ \t]*([^\r\n]+)", header) == [b"127.0.0.1:4000"]
                and b"\r\ncookie:" in header.lower() and b"\r\nx-csrf-token:" in header.lower()
                and b"\r\ntransfer-encoding:" not in header.lower(), "Cerere localQa neașteptată.")
        if method == "POST":
            require(re.search(rb'(?im)^idempotency-key:\s*[0-9a-f-]{36}\r?$', header), "Fără cheie de creare.")
        else:
            require(method == "PATCH" and re.search(rb'(?im)^if-match:\s*"1"\r?$', header),
                    "Android nu trimite versiunea inițială.")
        before(payload)
        with socket.create_connection(rotation.API, timeout=3) as api:
            api.settimeout(10)
            head = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
            api.sendall(head[:-2] + b"Connection: close\r\n\r\n" + raw[len(header):])
            response, result = qa.actions.qa.forward_json(api, client)
        require(response.split(b" ", 2)[1] == str(status).encode(), "Răspuns NestJS neașteptat.")
        c.note("android-write", method=method, status=status)
        return result


def verify_creation(payload):
    require(payload == dict(eventType="wedding", partnerOneName=LOCAL[0], partnerTwoName=LOCAL[1],
                            title=LOCAL[2]), "Creare cu date sau tip diferit.")


def concurrent_save(owner, base, payload):
    require(set(payload) == {"currentStep", "couple", "dateEvents"} and payload["currentStep"] == 3
            and payload["couple"] == dict(confirmed=True, eventType="wedding", title=LOCAL[2],
                                          partnerOne=LOCAL[0], partnerTwo=LOCAL[1])
            and payload["dateEvents"]["date"] == "" and payload["dateEvents"]["flexibleDate"] is True,
            "Datele trimise de Android nu corespund formularului.")
    route = base + "/onboarding"
    first = qa.api._request(owner, route)
    require(first["version"] == 1 and first["status"] == "draft" and first["currentStep"] == 1
            and base == "/workspaces/" + first["workspaceId"] and not first["couple"] and not first["dateEvents"],
            "Schița de test nu este nouă.")
    # Lăsăm pasul întâi neconfirmat pentru a putea inspecta chiar M010 după deschidere.
    changed = dict(currentStep=1, couple=dict(confirmed=False, title=REMOTE[2], eventType="wedding",
                                             partnerOne=REMOTE[0], partnerTwo=REMOTE[1]),
                   dateEvents=dict(confirmed=False, date=DATE, flexibleDate=False, extraEvents=[]))
    request = Request(qa.api._BASE + route, method="PATCH", data=json.dumps(changed).encode(),
                      headers={"Content-Type": "application/json", "If-Match": '"1"',
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=8) as response:
        require(response.status == 200, "Modificarea din a doua sesiune a eșuat.")
        saved = json.load(response)["data"]
    require(saved["version"] == 2 and all(saved[k] == v for k, v in changed.items())
            and all(saved[k] == first[k] for k in ("id", "workspaceId", "status", *SECTIONS)),
            "Versiune sau conținut concurent incorect.")
    c.note("second-session", version=2, status=200)
    return saved


def compare(name):
    nodes = c.screen(CONFLICT)
    message = next(n.get("text") for n in nodes if n.get("resource-id") == "android:id/message")
    require(f"Pe server\n{REMOTE[2]} · {DATE}" in message
            and f"Ai introdus\n{LOCAL[2]} · Dată nestabilită" in message
            and "Deschizi versiunea salvată? Anulează pentru a revedea datele introduse." in message
            and "Ele nu vor înlocui versiunea salvată." in message,
            "Lipsesc versiunile sau alegerea explicită.")
    c.capture(name)


def check_form(remote, name, *, locked=False):
    nodes = c.screen(FORM)
    fields = rotation.fields(nodes)
    labels = {n.get("text") for n in nodes}
    require(tuple(n.get("text") for n in fields) == (REMOTE if remote else LOCAL)
            and {"Nuntă", "Pasul 1 din 4", DAY if remote else "Data nu e stabilită"} <= labels,
            "Datele afișate aparțin altei versiuni.")
    flexible, = [n for n in nodes if n.get("text") == "Încă nu știm data"]
    require(flexible.get("checked") == str(not remote).lower(), "Data nu corespunde versiunii.")
    require(all(n.get("enabled") == str(not locked).lower() for n in [*fields, flexible]),
            "Starea de editare nu corespunde etapei de salvare.")
    c.capture(name)
    c.note("identity", source="server" if remote else "android",
           editable=all(n.get("enabled") == "true" for n in fields))


def exercise(owner, port):
    with rotation.reverse(port):
        require(not qa.api._request(owner, "/workspaces"), "Cont inițial cu evenimente.")
        c.sign_in()
        c.step("M010 · nuntă nouă cu dată nestabilită")
        c.click("Creează un eveniment")
        c.screen("Ce organizezi?")
        c.click("Continuă")
        c.screen(FORM)
        for label, value in zip(("Primul partener", "Al doilea partener", "Titlul nunții"), LOCAL):
            c.fill(label, value)
        c.click("Încă nu știm data")
        c.controls("Pasul 1 din 4")
        check_form(False, "M010-before")

    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(14)
        c.sleep(7)  # Se închide conexiunea anterioară directă către NestJS.

        def reads(*paths):
            for path in paths:
                qa.actions.exchange(listener, "GET", path, 200)

        c.step("M010 · un singur spațiu, conflict la prima salvare")
        c.click("Continuă")
        reads("auth/csrf")
        created = write(listener, "POST", "workspaces", 201, verify_creation)["data"]
        event_id = str(UUID(created["id"]))
        base = "/workspaces/" + event_id
        route = base + "/onboarding"
        event, = qa.api._request(owner, "/workspaces")
        require(event["id"] == event_id and event["title"] == created["title"] == c.TITLE
                and event["eventType"] == "wedding" and event["role"] == "couple_owner"
                and event["status"] == "active" and not event["eventDate"]
                and "workspace.update" in event["capabilities"], "Alt spațiu sau alt proprietar.")
        if re.fullmatch(r"/tmp/sarbato-registration-[A-Za-z0-9]{6}/identity-conflict", str(c.target)):
            with c.target.with_suffix(".event").open("x", encoding="utf-8") as marker:
                marker.write(c.TITLE + "\n")
        bootstrap, draft = base[1:] + "/bootstrap", route[1:]
        reads(bootstrap, draft, "auth/csrf")
        saved = None

        def intervene(payload):
            nonlocal saved
            saved = concurrent_save(owner, base, payload)

        rejected = write(listener, "PATCH", draft, 412, intervene)
        require(rejected.get("code") == "VERSION_CONFLICT" and "data" not in rejected,
                "Refuz diferit de conflictul de versiune.")
        reads(draft)
        compare("M010-conflict")

        def audit():
            require(qa.api._request(owner, "/workspaces") == [event]
                    and qa.api._request(owner, route) == saved,
                    "Creare suplimentară sau suprascriere a versiunii concurente.")
            c.note("verified", workspaces=1, draftVersion=2, unchanged=True)

        c.step("M010 · anulare și reluare fără rescriere")
        c.dialog_button("Anulează")
        check_form(False, "M010-cancelled", locked=True)
        qa.actions.quiet(listener)
        audit()
        c.click("Reia salvarea")
        reads(bootstrap, draft, draft)
        compare("M010-retry")
        audit()
        c.step("M010 · deschiderea versiunii salvate")
        c.dialog_button("Deschide")
        reads("workspaces", "me", bootstrap, draft)
        check_form(True, "M010-server")
        qa.actions.quiet(listener)
        audit()

    with rotation.reverse(port):
        c.step("M010 · recitire după repornire")
        login.stop_localqa()
        c.launch()
        rotation.tap(login.welcome())
        w.wait_page("Evenimentele mele", c.TITLE)
        c.click(c.TITLE)
        c.click(FORM)
        check_form(True, "M010-restarted")
        audit()
        w.assert_empty(owner, base)
        c.failure_logout()
        login.qa.no_saved_session()
        c.note("finished", androidCreates=1, androidPatches=1, conflict=412, restart=True, logout=True)


def run():
    w.installed_apk()
    require(not qa.private_env() and qa.actions.rotation is rotation
            and re.fullmatch(r"Forum[0-9a-f]{8}", c.TITLE), "Profil localQa diferit.")
    with qa.private_api(journey=True):
        rotation.preflight(1055)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța privată nu a fost identificată.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, initial):
            try:
                exercise(owner, port)
                require(qa.inbox(local.EMAIL) == initial, "Mesaj suplimentar în Mailpit.")
            except (Exception, SystemExit):
                try:
                    with rotation.reverse(port):
                        c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M010 · conflict 412, anulare, reluare, versiunea salvată și un singur eveniment.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M010", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
