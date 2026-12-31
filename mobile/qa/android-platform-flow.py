#!/usr/bin/env python3
"""M259–261, functional only. Start with android-isolated-db.sh --platform-readonly OUTPUT."""
from contextlib import contextmanager
from http.cookiejar import CookieJar
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import HTTPHandler, HTTPCookieProcessor, OpenerDirector
from uuid import UUID

sys.dont_write_bytecode = True
HEIGHT = 1056
READ = {"platform.dashboard.read", "platform.user.read", "platform.workspace.read"}
ENTRY = "Administrarea platformei"
USERS, SPACES = "Utilizatori", "Spații"
SEARCH, CLEAR = "Caută în rezultate", "Șterge căutarea"
HISTORY, REFRESH = "Istoricul operațiunilor", "Reîmprospătează"
NONE = "Nu există înregistrări pentru selecția curentă."
ENV = "Mediu · test"
NAME = "Test Mobil"
completed = []
stage = "isolation"


def bootstrap():
    global w, c, qa, local, rotation, login, require
    if len(sys.argv) != 2 or sys.stdin.isatty() or os.getenv("ADB_TRACE") or os.getenv("DATABASE_OWNER_URL"):
        raise ValueError()
    # Read the one-time test identity before importing helpers that bind
    # their email defaults. No identity file, external mailbox or credentials in argv.
    import confirmed_ui as ui
    email, password = json.loads(sys.stdin.buffer.read(128))
    if not re.fullmatch(r"a[0-9a-f]{6}@qa\.test", email) or not re.fullmatch(r"Test9[0-9a-f]{16}", password):
        raise ValueError()
    ui.ADDRESS = ui.local.EMAIL = email
    ui.local.PASSWORD = password
    spec = spec_from_file_location("platform_qa", Path(__file__).with_name("android-workspace-tour.py"))
    w = module_from_spec(spec)
    spec.loader.exec_module(w)
    c, qa, local, rotation, login, require = w.tour, w.qa, w.local, w.rotation, w.login, w.require
    # Fail before any launcher, ADB or API operation if an isolated component
    # is missing. private_api additionally validates the DB identity via Nest.
    require(len(qa.private_env()) == 5 and os.environ.get("NODE_ENV") == "test"
            and os.environ.get("DATABASE_PURPOSE") == "integration"
            and os.environ.get("DATABASE_URL") == os.environ["SARBATO_QA_DATABASE_URL"]
            and re.fullmatch(r"postgresql://weddingos_app:[a-f0-9]{64}@127\.0\.0\.1:[1-9]\d{4}/"
                             r"sarbato_android_integration_[a-f0-9]{16}\?schema=public", os.environ["DATABASE_URL"])
            and str(UUID(os.environ["SARBATO_QA_DATABASE_INSTANCE"])) == os.environ["SARBATO_QA_DATABASE_INSTANCE"],
            "Mediu temporar neconfirmat.")


@contextmanager
def account():
    jar = CookieJar()
    owner = OpenerDirector()
    owner.add_handler(HTTPHandler())
    owner.add_handler(HTTPCookieProcessor(jar))
    try:
        auth = qa.api._request(owner, "/auth/sessions", method="POST",
                               body=dict(email=local.EMAIL, password=local.PASSWORD, remember=False))
        require(auth["authenticated"] is True and len(jar) == 1, "Autentificare de test neconfirmată.")
        me = qa.api._request(owner, "/me")
        require(me["user"]["email"] == local.EMAIL and me["user"]["emailVerified"] is True
                and me["contexts"] == dict(workspaces=False, vendorOrganizations=False, platform=True)
                and set(me["globalCapabilities"]) == READ, "Profil inițial diferit.")
        mfa = qa.api._request(owner, "/me/mfa")
        require(mfa["required"] is False and not mfa["enrolled"] and not mfa["pendingEnrollmentId"],
                "Autentificare suplimentară necesară. Proba se oprește.")
        require(not qa.api._request(owner, "/workspaces"), "Spații preexistente.")
        # Ordinary organizer setup before entering the platform area.
        base, _ = w.prepare(owner, dated=True)
        yield owner, str(UUID(me["user"]["id"])), str(UUID(base.split("/")[-1]))
    finally:
        if jar:
            qa.api._request(owner, "/auth/session", method="DELETE", csrf=qa.workspace.csrf(owner), expected=204)
            jar.clear()


def readback(owner, user, workspace):
    def get(route):
        return qa.api._request(owner, "/platform/" + route)

    me = qa.api._request(owner, "/me")
    require(me["user"]["id"] == user and me["contexts"]["platform"] and me["contexts"]["workspaces"]
            and set(me["globalCapabilities"]) == READ, "Alt context de citire.")
    dashboard = get("dashboard")
    counts = dashboard["counts"]
    require(dashboard["environment"] == "test" and counts["users"] == counts["workspaces"] == 1
            and counts["vendors"] == 0, "Mediu sau număr de înregistrări neașteptat.")
    person, = get("users")["items"]
    space, = get("workspaces")["items"]
    require(person["id"] == user and person["email"] == local.EMAIL and person["status"] == "ACTIVE"
            and person["profile"] == dict(firstName="Test", lastName="Mobil") and person["emailVerified"]
            and space["id"] == workspace and space["status"] == "ACTIVE" and space["title"] == c.TITLE
            and person["membershipCount"] == space["membershipCount"] == 1, "Liste neașteptate.")
    profile = get("users/" + user)
    event = get("workspaces/" + workspace)
    member, = profile["memberships"]
    role, = event["memberships"]
    require(profile["id"] == user and member["workspaceId"] == event["id"] == workspace
            and role["id"] == member["id"] and role["userId"] == user and member["status"] == role["status"] == "ACTIVE"
            and event["currency"] == "RON", "Apartenența sau moneda diferă.")
    details = event["eventProfile"]
    if details is None:
        require(space["weddingDate"] is None, "Data diferă între listă și detaliu.")
        print("Profil neexpus în contextul de administrare.")
    else:
        require(details["eventDate"][:10] == space["weddingDate"][:10]
                and details["organizerName"] == "EchipaTest"
                and details["eventType"] == "conference", "Datele conferinței diferă.")
    for area in ("users", "workspaces"):
        history = get("operation-history/" + area)
        require(history["userId"] == user and history["environment"] == "test" and history["canAudit"] is False
                and history["permissions"] == [] and history["items"] == [], "Operație internă neașteptată.")
    sessions = profile["sessions"]
    require(len(sessions) == 2 and all(s["active"] for s in sessions), "Sesiuni de test diferite.")
    # Compare data in memory only. lastSeenAt changes during normal interaction.
    return person, space, event, {s["id"] for s in sessions}


def secure():
    # Keep only window headers and flags in memory, scoped to the focused activity.
    windows = local.shell("dumpsys window windows | grep -E 'Window #[0-9]+ Window|[[:space:]]fl='")
    blocks = re.split(rb"(?m)^\s*Window #\d+ Window\{", windows)[1:]
    focus = local.shell("dumpsys window | grep 'mCurrentFocus=Window{'")
    key = re.search(rb"mCurrentFocus=Window\{([^}\n]+)", focus)
    require(key and local.PKG.encode() in key[1] and b"EntryActivity" in key[1], "Altă fereastră activă.")
    block, = [b for b in blocks if b.startswith(key[1] + b"}")]
    flags = re.search(rb"\bfl=([^\n}]*)", block)
    require(flags, "Atribute indisponibile.")
    mask = re.match(rb"0x([0-9a-fA-F]+)", flags[1])
    require(re.search(rb"\bSECURE\b", flags[1]) or (mask and int(mask[1], 16) & 0x2000),
            "Fereastra de administrare nu are FLAG_SECURE.")


def page(title, *markers):
    nodes = w.wait_page(title, *markers)
    secure()
    forbidden = {"Suspendă", "Reactivează", "Verifică decizia", "Motivul deciziei", "Decizie",
                 "Verificare suplimentară necesară", "Confirmă", "Parolă"}
    require(not any(n.get("text") in forbidden or n.get("password") == "true"
                    or local.EMAIL in (n.get("text", "") + n.get("content-desc", "")) for n in nodes),
            "Acțiune sau câmp indisponibil pentru profilul de citire.")
    return nodes


def dashboard():
    nodes = page("Administrare", "Acces intern", USERS, SPACES)
    blocked = {"Organizații", "Moderare", "Catalog", "Suport", "Incidente", "Alerte",
               "Funcții progresive", "Versiuni", "Retenție", "Copii de siguranță", "Restaurări"}
    require(not any(n.get("text") in blocked for n in nodes)
            and sum(n.get("text") == "1" for n in nodes) == 2, "Secțiuni sau totaluri neașteptate.")
    c.inspect_controls((ENV, REFRESH), nodes)


def listing(title, label, query=""):
    markers = ("Rezultate · 1", label, SEARCH, HISTORY, "Activ")
    nodes = page(title, *markers)
    field, = rotation.fields(nodes)
    require(field.get("text", "") == query and any(n.get("text") == CLEAR for n in nodes) == bool(query),
            "Filtru schimbat la revenire.")
    return nodes


def history(title, control):
    c.click(control)
    page("Istoric · " + title, ENV, NONE, REFRESH)
    c.back()


def search(title, label, query):
    c.click(title)
    listing(title, label)
    history(title, HISTORY)
    listing(title, label)
    c.fill(SEARCH, "LipsaQA")
    c.click("Caută")
    nodes = page(title, NONE, CLEAR)
    require(not any(n.get("text") == label for n in nodes), "Rezultat străin filtrului.")
    c.click(CLEAR)
    listing(title, label)
    c.fill(SEARCH, query)
    c.click("Caută")
    nodes = listing(title, label, query)
    c.rotation.tap(c.inspect_controls((label,), nodes)[label])


def account_detail(workspace):
    nodes = page(USERS, NAME, "Vezi istoricul", "Email confirmat", "Spații de lucru · 1")
    c.inspect_controls(("Sesiuni active · 2 din 2",), nodes)
    # Never include the transient ID or any UI/API payload in the report.
    link = "Spațiu · " + workspace[:8]
    card, = [node for node in rotation.snapshot() if node.get("text") == link]
    return card


def workspace_detail(event):
    nodes = page(SPACES, c.TITLE, "Echipă")
    if event["eventProfile"] is None:
        require(not any(n.get("text") in {"Organizator", "Tipul evenimentului", "EchipaTest", "Conferință"}
                        for n in nodes), "Profil afișat fără date autorizate.")
    else:
        c.inspect_controls(("Organizator", event["eventProfile"]["organizerName"],
                            "Tipul evenimentului", "Conferință"), nodes)
    c.inspect_controls(("Membri activi · 1 din 1", "Fus orar · " + event["timezone"],
                        "Monedă · RON", "Vezi istoricul"), nodes)


def logout():
    c.screen(ENTRY)
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def exercise(owner, user, workspace):
    global stage
    stage = "M259"
    c.sign_in("Unde vrei să intri?")
    before = readback(owner, user, workspace)
    event = before[2]
    c.click(ENTRY)
    dashboard()
    c.click(REFRESH)
    dashboard()
    completed.append("M259")
    stage = "M260"
    search(USERS, NAME, "mobil")
    card = account_detail(workspace)
    rotation.tap(card)
    workspace_detail(event)
    c.back()
    account_detail(workspace)
    history(USERS, "Vezi istoricul")
    account_detail(workspace)
    c.back()
    listing(USERS, NAME, "mobil")
    c.back()
    dashboard()
    completed.append("M260")
    stage = "M261"
    search(SPACES, c.TITLE, "forum")
    workspace_detail(event)
    c.back()
    listing(SPACES, c.TITLE, "forum")
    c.click(REFRESH)
    listing(SPACES, c.TITLE, "forum")
    c.click(CLEAR)
    listing(SPACES, c.TITLE)
    c.click(c.TITLE)
    workspace_detail(event)
    history(SPACES, "Vezi istoricul")
    workspace_detail(event)
    c.back()
    listing(SPACES, c.TITLE)
    c.back()
    dashboard()
    require(readback(owner, user, workspace) == before, "Modificări după consultare.")
    completed.append("M261")
    stage = "logout"
    c.back()
    logout()


def run():
    global stage
    bootstrap()
    w.installed_apk()
    with qa.private_api(journey=True):
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API temporară neidentificată.")
        rotation.preflight(HEIGHT, logout_only=True)
        login.qa.no_saved_session()
        stage = "setup"
        with account() as (owner, user, workspace), rotation.reverse(port):
            try:
                exercise(owner, user, workspace)
            except (Exception, SystemExit):
                try:
                    login.qa.no_saved_session()
                except Exception:
                    login.stop_localqa()
                    c.launch()
                    rotation.tap(login.welcome())
                    logout()
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    target = Path(sys.argv[1])
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = dict(visual="UNVERIFIED_FLAG_SECURE", captures=0, completed=completed)
    try:
        run()
        report.update(functional="PASS", controls="read-only", adminActions=0)
        print("PASS M259–261 funcțional, fără capturi sau verdict vizual.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        report.update(functional="FAIL", stage=stage, error=type(exc).__name__, lines=frames)
        print("FAIL administrare", stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (target / "audit.json").write_text(json.dumps(report, indent=2))
