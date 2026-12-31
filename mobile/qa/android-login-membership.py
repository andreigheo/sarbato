#!/usr/bin/env python3
"""M018 localQa. Select a removed membership using a private NestJS listener."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.cookiejar import CookieJar
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import subprocess
import sys
from time import sleep
from urllib.parse import quote, urlencode
from urllib.request import HTTPHandler, HTTPCookieProcessor, OpenerDirector, Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
import registration_readback as api

spec = spec_from_file_location("recheck", Path(__file__).with_name("android-login-revalidate.py"))
recheck = module_from_spec(spec)
spec.loader.exec_module(recheck)
workspace, login, actions = recheck.workspace, recheck.login, recheck.actions
local, rotation, intents, require = login.local, login.rotation, login.intents, login.require
p = login.persistence
LOST = "Evenimentul nu mai este disponibil."


def database_env():
    return {k: os.environ[k] for k in ("SARBATO_QA_DATABASE_URL", "SARBATO_QA_DATABASE_INSTANCE") if k in os.environ}


def private_env():
    return {**database_env(), **{k: os.environ[k] for k in
            ("SARBATO_QA_STORAGE_PORT", "SARBATO_QA_STORAGE_USER", "SARBATO_QA_STORAGE_KEY") if k in os.environ}}


@contextmanager
def private_api(*, journey=False):
    lifetime = "conference-full" if journey == "conference-full" else "1" if journey else "0"
    # Keep the port reserved until all Android, QA and cleanup requests are done.
    # Only the child can report readiness on the inherited control socket.
    script = Path(__file__).resolve().with_suffix(".cjs")
    host = "127.0.0.1"
    with socket.socket() as reserved:
        reserved.bind((host, 0))
        address = reserved.getsockname()
        port = address[1]
        require(port != 4000, "Portul instanței private coincide cu cel comun.")
        control, child = socket.socketpair()
        with control:
            with child:
                service = subprocess.Popen(
                    ["node", str(script), str(reserved.fileno()), str(child.fileno()), str(port)],
                    pass_fds=(reserved.fileno(), child.fileno()), cwd=script.parents[2],
                    env={**private_env(), "PATH": os.environ["PATH"], "SARBATO_QA_JOURNEY": lifetime, "OTEL_TRACING_ENABLED": "false",
                         "OTEL_SDK_DISABLED": "true", "AWS_EC2_METADATA_DISABLED": "true"},
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
            previous = rotation.API, api._BASE
            try:
                # Cold module loading on the shared machine can outlast 35 s.
                # This timeout is for startup only, never for a client request.
                control.settimeout(90)
                with control.makefile("rb") as stream:
                    line = stream.readline(256)
                require(line.endswith(b"\n") and service.poll() is None
                        and json.loads(line) == {"pid": service.pid, "host": host, "port": port}
                        and reserved.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN) == 1,
                        "Instanța NestJS privată nu a confirmat procesul și portul local.")
                rotation.API = address
                api._BASE = f"http://{host}:{port}/api/v1"
                yield
                require(service.poll() is None, "Instanța privată s-a oprit în timpul probei.")
            finally:
                rotation.API, api._BASE = previous
                control.close()  # EOF asks the child to await app.close().
                try:
                    service.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    service.kill()
                    service.wait()
                    raise rotation.Failure("Instanța privată a necesitat oprire forțată.") from None
            require(service.returncode == 0, "Închiderea instanței NestJS a eșuat.")


def inbox(email):
    results = local.mail("search?" + urlencode({"query": "to:" + email}))
    return {m["ID"]: m["Subject"] for m in results["messages"]
            if [person["Address"] for person in m["To"]] == [email]}


def message(email, identifier, subject):
    mail = local.mail("message/" + quote(identifier, safe=""))
    require(mail["ID"] == identifier and mail["Subject"] == subject
            and [person["Address"] for person in mail["To"]] == [email],
            "Mesaj Mailpit neconfirmat pentru contul nou.")
    return mail["Text"]


@contextmanager
def new_account(email, password, intent="EVENT_ORGANIZER"):
    require(intent in api._INTENTS, "Intenție de înregistrare neacceptată.")
    jar = CookieJar()
    opener = OpenerDirector()
    opener.add_handler(HTTPHandler())
    opener.add_handler(HTTPCookieProcessor(jar))
    try:
        if private_env():
            require(len(private_env()) == 5 and intent == "EVENT_ORGANIZER" and email == local.EMAIL,
                    "Mediu izolat incomplet sau cont neacceptat.")
            result = subprocess.run(["node", str(Path(__file__).with_name("android-isolated-account.cjs"))],
                                    env={"PATH": os.environ["PATH"], **database_env()}, timeout=20,
                                    input=json.dumps([email, password]).encode(),
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            require(result.returncode == 0, "Contul inițial din baza temporară nu a putut fi creat.")
            identity = {"userId": str(UUID(result.stdout.decode()))}
            messages = None
        else:
            require(not inbox(email), "Adresa sintetică are deja mesaje.")
            identity = api._request(opener, "/auth/registrations", method="POST", expected=201, body={
                "firstName": "Test", "lastName": "Mobil", "email": email, "password": password,
                "registrationIntent": intent, "acceptedTermsVersion": "2026-07-18",
                "marketingConsent": False,
            })
            require(identity["emailVerificationRequired"] is True and not jar, "Înregistrare neconfirmată.")
            for _ in range(50):
                messages = inbox(email)
                if messages:
                    break
                sleep(.5)
            require(len(messages) == 1, "Se aștepta un singur email de confirmare.")
            identifier, subject = next(iter(messages.items()))
            require("Confirmă adresa de email" in subject, "Subiect de confirmare incorect.")
            codes = re.findall(r"Codul tău este ([0-9]{6})\b", message(email, identifier, subject))
            require(len(codes) == 1, "Cod de confirmare absent sau ambiguu.")
            verified = api._request(opener, "/auth/email-verifications", method="POST",
                                    body={"email": email, "code": codes.pop()})
            require(verified["verified"] is True and not jar, "Confirmarea a eșuat sau a creat o sesiune.")
        auth = api._request(opener, "/auth/sessions", method="POST",
                            body={"email": email, "password": password, "remember": False})
        require(auth["authenticated"] is True and len(jar) == 1, "Sesiune QA de pregătire absentă.")
        api._check_account(opener, email, intent)
        user_id = str(UUID(identity["userId"]))
        require(api._request(opener, "/me")["user"]["id"] == user_id, "Cont diferit de cel nou.")
        yield opener, user_id, messages
    finally:
        try:
            if jar:
                api._request(opener, "/auth/session", method="DELETE", csrf=workspace.csrf(opener), expected=204)
                api._request(opener, "/me", expected=401)
        finally:
            jar.clear()


def prepare(owner, viewer, initial, title):
    request = Request(api._BASE + "/workspaces", method="POST",
                      data=json.dumps({"title": title, "eventType": "conference"}).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": workspace.csrf(owner)})
    with owner.open(request, timeout=12) as response:
        require(response.status == 201, "Crearea conferinței QA a eșuat.")
        event = json.load(response)["data"]
    event_id = str(UUID(event["id"]))
    require(event["title"] == title and event["role"] == "couple_owner"
            and event["status"] == "active" and event["eventType"] == "conference",
            "Conferința QA nu corespunde.")
    path = "/workspaces/" + event_id
    invitation = api._request(owner, path + "/team-invitations", method="POST", expected=201,
                              csrf=workspace.csrf(owner), body={"email": local.EMAIL, "roleTemplate": "viewer"})
    require(invitation["workspaceId"] == event_id and invitation["email"] == local.EMAIL
            and invitation["role"] == "viewer" and invitation["status"] == "pending",
            "Invitația de colaborator nu corespunde.")
    subject = "Invitație în " + title
    current = actions.wait_delivery(initial, subject)
    identifier = (current.keys() - initial.keys()).pop()
    body = message(local.EMAIL, identifier, subject)
    # Never open the web URL. Accept only the new local team invitation.
    tokens = re.findall(r"(?<!\S)http://127\.0\.0\.1:3000/invitation\?token=([A-Za-z0-9_-]{43})(?=\s|$)", body)
    require(len(tokens) == 1, "Linkul local de colaborare lipsește sau este ambiguu.")
    accepted = api._request(viewer, "/team-invitations/" + tokens.pop() + "/accept",
                            method="POST", csrf=workspace.csrf(viewer), expected=201)
    membership = str(UUID(accepted["membershipId"]))
    require(accepted["workspaceId"] == event_id, "Alt spațiu la acceptarea colaborării.")
    return event_id, membership, current


def remove_viewer(owner, event_id, membership, viewer_id):
    path = "/workspaces/" + event_id + "/members"
    members = api._request(owner, path)["members"]
    require(len(members) == 2 and any(
        m["id"] == membership and m["userId"] == viewer_id and m["email"] == local.EMAIL
        and m["role"] == "viewer" and m["status"] == "active" for m in members
    ), "Nu se poate identifica sigur apartenența nouă.")
    api._request(owner, path + "/" + membership, method="DELETE", csrf=workspace.csrf(owner), expected=204)
    remaining = api._request(owner, path)["members"]
    require(len(remaining) == 1 and remaining[0]["role"] == "couple_owner"
            and remaining[0]["userId"] != viewer_id, "Eliminarea nu a păstrat doar proprietarul.")


def bootstrap(session, event_id, membership, *, removed):
    # Independent API check on the Android session. No system proxy or redirects.
    with closing(HTTPConnection(*rotation.API, timeout=8)) as client:
        client.request("GET", "/api/v1/workspaces/" + event_id + "/bootstrap",
                       headers={"Cookie": session.cookie, "Accept": "application/json"})
        response = client.getresponse()
        result = json.load(response)
        if removed:
            require(response.status == 403 and result.get("code") == "FORBIDDEN" and "data" not in result,
                    "Accesul retras nu a primit HTTP 403 FORBIDDEN.")
        else:
            require(response.status == 200 and result["data"]["workspace"]["id"] == event_id
                    and result["data"]["membership"]["id"] == membership
                    and result["data"]["membership"]["roleTemplate"] == "viewer",
                    "Accesul inițial al colaboratorului nu s-a confirmat.")


class MembershipSession(p.Session):
    """Keep only the two actual Android GET responses in RAM during each revalidation."""
    responses = None
    toast = None
    removed = False

    def observe(self, client):
        observed = super().observe(client)
        if self.responses is None:
            return observed
        raw = bytearray()
        self.responses.append(raw)
        forward = observed.sendall

        def send(data):
            if self.removed and len(self.responses) == 2 and not raw:
                # The relay has finished its last UI dump. Listen before releasing /me.
                # Only a fixed match indicator can leave the emulator.
                command = ("timeout -k 1 5 uiautomator events 2>/dev/null | "
                           "grep -F 'TYPE_NOTIFICATION_STATE_CHANGED' | "
                           f"grep -F '{local.PKG}' | grep -Fq '{LOST}' && echo OK")
                self.toast = subprocess.Popen(["adb", "-s", local.SERIAL, "exec-out", command],
                                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                sleep(1.5)
            raw.extend(data)
            forward(data)

        observed.sendall = send
        return observed

    def check_reads(self, title, event_id, viewer_id):
        self.responses = []
        try:
            recheck.reads(self, title)
            events, me = [json.loads(raw.split(b"\r\n\r\n", 1)[1])["data"] for raw in self.responses]
            require(me["user"]["id"] == viewer_id and me["user"]["email"] == local.EMAIL
                    and me["contexts"]["workspaces"] is (not self.removed),
                    "Identitate sau context greșit în răspunsul Android /me.")
            if self.removed:
                require(events == [], "Spațiul eliminat a rămas în GET /workspaces.")
                require(self.toast and self.toast.communicate(timeout=9)[0].strip() == b"OK",
                        "Mesajul despre pierderea accesului nu a fost observat.")
            else:
                require(len(events) == 1 and events[0]["id"] == event_id and events[0]["title"] == title
                        and events[0]["role"] == "viewer" and "workspace.read" in events[0]["capabilities"],
                        "Lista Android inițială nu conține exclusiv evenimentul QA autorizat.")
        finally:
            self.responses = None
            if self.toast is not None and self.toast.poll() is None:
                self.toast.kill()
                self.toast.wait()


def exercise(session, owner, title, event_id, membership, viewer_id):
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Pornirea localQa a eșuat.")
    rotation.tap(login.welcome())
    login.enter_email()
    activity = rotation.activity()
    actions.login(session, local.PASSWORD, remember=True, status=200)
    session.check_reads(title, event_id, viewer_id)
    workspace.event_list(title)
    bootstrap(session, event_id, membership, removed=False)
    remove_viewer(owner, event_id, membership, viewer_id)
    bootstrap(session, event_id, membership, removed=True)
    item, _ = workspace.event_list(title)
    actions.quiet(session)
    require(session.saved and p.preference() == session.saved, "Sesiunea nu a fost memorată.")
    session.removed = True
    rotation.tap(item)
    session.check_reads(title, event_id, viewer_id)
    warning = rotation.await_screen("Acces restricționat")
    recheck.no_event_data(warning, title)
    require(any(n.get("text") == local.EMAIL for n in warning) and p.preference() == session.saved,
            "Cont schimbat după retragere.")
    rotation.tap(actions.button(warning, "Înapoi la evenimente"))
    recheck.reads(session, title)
    nodes = rotation.await_screen(login.EMPTY)
    require(rotation.activity() == activity and p.preference() == session.saved
            and any(n.get("text") == workspace.LIST for n in nodes)
            and not any(text in n.get(key, "") for n in nodes for key in ("text", "content-desc")
                        for text in (title, "Vizualizator", *workspace.SUMMARY)),
            "Date anterioare vizibile sau sesiune schimbată după selecție.")
    require(login.read_identity(session) == viewer_id, "Cont diferit la recitirea independentă.")
    actions.quiet(session)
    rotation.tap(actions.button(nodes, "Deconectare"))
    actions.exchange(session, "GET", "auth/csrf", 200)
    actions.exchange(session, "DELETE", "auth/session", 204)
    session.revoked = True
    login.welcome()
    login.qa.no_saved_session()
    require(not p.preference(), "Sesiune rămasă în preferințe.")
    login.read_identity(session, logged_out=True)
    actions.quiet(session)


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and local.EMAIL == login.ADDRESS == actions.ADDRESS
            and actions.rotation is p.rotation is rotation and workspace.api is api
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL), "Configurație localQa incorectă.")
    with private_api():
        run_membership()
    print("PASS M018 — viewer, eliminare 204, bootstrap 200 apoi 403, selecție și recitire "
          "/workspaces gol și /me 200, mesaj de acces pierdut, aceeași sesiune, logout 204/401, "
          "instanță NestJS privată oprită.")


def run_membership():
    rotation.preflight()
    login.qa.no_saved_session()
    require(not p.preference() and not actions.deliveries(), "Sesiune sau mesaje preexistente.")
    title = "QA M018 " + secrets.token_hex(8)
    email = "owner" + secrets.token_hex(12) + "@qa.test"
    with new_account(email, "Test9" + secrets.token_hex(16)) as (owner, owner_id, owner_mail):
        with new_account(local.EMAIL, local.PASSWORD) as (viewer, viewer_id, initial):
            require(owner_id != viewer_id, "Conturile QA nu sunt distincte.")
            event_id, membership, expected = prepare(owner, viewer, initial, title)
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(15)
            session = MembershipSession(listener)
            try:
                exercise(session, owner, title, event_id, membership, viewer_id)
            except BaseException:
                if session.cookie:
                    try:
                        login.stop_localqa()
                    finally:
                        p.cleanup(session, None)
                raise
            finally:
                session.cookie = session.saved = None
        require(actions.deliveries() == expected and inbox(email) == owner_mail, "Email QA suplimentar.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-login-membership.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        # registration_readback may include the invitation route in a failed assertion.
        sys.exit(f"FAIL M018 — {type(error).__name__}")
