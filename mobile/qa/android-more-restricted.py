#!/usr/bin/env python3
"""M094 · vizualizator la conferință, fără buget, urmat de retragerea apartenenței."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import signal
import socket
import sys
import traceback
from urllib.request import Request
from uuid import uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("restricted_menu", Path(__file__).with_name("android-more-menu.py"))
menu = module_from_spec(spec)
spec.loader.exec_module(menu)
c, w, qa, require = menu.c, menu.w, menu.qa, menu.require
login, rotation, local = c.login, c.rotation, c.local
c.TITLE = "Forumul echipei"
# Această instanță privată a probei de navigare așteaptă exact filele permise conferinței.
menu.TABS = ("Acasă", "Plan", "Participanți", "Mai mult")
ROWS = ("Notificări", "Setările contului", "După eveniment", "Activitate", "Unelte", "Setări")
DENY = ("planning.read", "budget.read", "expense.read", "payment.read", "online_payment.read",
        "invitation.read", "wedding_day.read", "booking.read", "marketplace.read", "offer.read",
        "rfq.read", "contract.read", "document.read", "copilot.read")
KEEP = {"workspace.read", "timeline.read", "guest.read", "task.read", "calendar.read"}
HISTORY = "/activity?limit=50"
BUDGET = "Fond pentru conferință"


def forbidden(viewer, base, *paths):
    for path in paths:
        with viewer.open(Request(qa.api._BASE + base + path), timeout=12) as response:
            payload = json.load(response)
            require(response.status == 403 and payload.get("code") == "FORBIDDEN" and "data" not in payload,
                    "Un modul interzis a răspuns cu date.")
    menu.record("forbidden", status=403, routes=paths)


def prepare(owner, viewer, user, initial):
    c.step("M094 · conferință și invitație acceptată prin Mailpit")
    event, membership, messages = qa.prepare(owner, viewer, initial, c.TITLE)
    base = "/workspaces/" + event
    request = Request(qa.api._BASE + base + "/budget", method="PUT",
                      data=json.dumps(dict(name=BUDGET, targetTotalMinor=734500, contingencyPercent=0,
                                           status="ACTIVE")).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status in (200, 201), "Bugetul privat nu a fost creat.")
    ledger = qa.api._request(owner, base + "/budget")
    require(ledger["summary"]["targetTotalMinor"] == 734500 and
            qa.api._request(viewer, base + "/budget")["summary"]["targetTotalMinor"] == 734500,
            "Accesul inițial la buget nu este confirmat.")
    member, = [m for m in qa.api._request(owner, base + "/members")["members"] if m["userId"] == user]
    before = set(member["capabilities"])
    require(member["id"] == membership and member["email"] == local.EMAIL and member["role"] == "viewer"
            and member["status"] == "active" and KEEP | {"budget.read", "planning.read", "invitation.read"} <= before,
            "Membrul sintetic sau rolul inițial diferă.")
    c.step("M094 · restrângerea drepturilor și recitire în ambele conturi")
    changed = qa.api._request(owner, base + "/members/" + membership, method="PATCH", csrf=qa.workspace.csrf(owner),
                              body=dict(version=member["version"], capabilityOverrides=[
                                  dict(capability=cap, effect="deny") for cap in DENY if cap in before]))
    listing, = qa.api._request(viewer, "/workspaces")
    bootstrap = qa.api._request(viewer, base + "/bootstrap")
    scoped = bootstrap["membership"]
    reread, = [m for m in qa.api._request(owner, base + "/members")["members"] if m["userId"] == user]
    identity = (listing["id"] == bootstrap["workspace"]["id"] == event
                and listing["status"] == bootstrap["workspace"]["status"] == "active"
                and listing["eventType"] == bootstrap["workspace"]["eventType"] == "conference"
                and listing["role"] == scoped["roleTemplate"] == "viewer"
                and scoped["id"] == membership and all(
                    m["id"] == membership and m["userId"] == user and m["email"] == local.EMAIL
                    and m["role"] == "viewer" and m["status"] == "active"
                    and m["version"] == member["version"] + 1 for m in (changed, reread)))
    grants, listed = set(scoped["capabilities"]), set(listing["capabilities"])
    expected = before.difference(DENY)
    listing_matches = listed == grants
    # În jurnal apar doar indicatori și nume din lista locală de restricții.
    menu.record("capability-check", identity=identity, patch=set(changed["capabilities"]) == expected,
                owner=set(reread["capabilities"]) == expected, bootstrap=grants == expected,
                listingMatchesBootstrap=listing_matches, listingMatchesInitial=listed == before,
                listingExtra=len(listed - grants), listingMissing=len(grants - listed),
                listingDenied=sorted(listed.intersection(DENY)))
    require(identity, "Identitatea, contextul sau versiunea apartenenței diferă.")
    require(grants == set(changed["capabilities"]) == set(reread["capabilities"]) == expected
            and KEEP <= grants and not grants.intersection({"team.read", "task.write", "guest.write", "guest.import",
                                                            "workspace.update", "workspace.billing.read"}),
            "Permisiunile efective ale conferinței diferă.")
    # Singura abatere amânată este lista generală rămasă exact la drepturile inițiale.
    require(listing_matches or listed == before, "Lista conține o altă combinație de drepturi.")
    if not listing_matches:
        print("AVERTISMENT M094 · /workspaces păstrează drepturile inițiale. "
              "PATCH, recitirea proprietarului și /bootstrap confirmă restrângerea.", flush=True)
    forbidden(viewer, base, "/budget", "/dashboard", "/members")
    require(not qa.api._request(viewer, base + "/guests")["items"]
            and not qa.api._request(viewer, base + "/timeline")["phases"], "Conferința nu este goală.")
    qa.api._request(viewer, base + HISTORY)
    menu.record("grants", role="viewer", removed=sorted(before.difference(grants)), retained=sorted(KEEP))
    return event, membership, messages, ledger, listing_matches


def absent(nodes, *labels):
    require(nodes and not any(n.get(key, "").strip() in labels for n in nodes
                              for key in ("text", "content-desc", "hint")), "Comandă interzisă încă prezentă.")
    require(not any(marker in n.get(key, "") for n in nodes for key in ("text", "content-desc", "hint")
                    for marker in (BUDGET, "7.345", "7345")), "Datele bugetului apar fără drept de citire.")


def page(nodes, active, filename):
    absent(nodes, "Buget", "Buget total", "Adaugă sarcină", "Adaugă o sarcină", "Adaugă persoană sau grup",
           "Adaugă primul participant", "Caută în eveniment", "Echipă", "Inspirație", "Ziua evenimentului",
           "Furnizori", "Invitație")
    viewport, tabs = menu.navigation(nodes, active, menu.BASE)
    if filename:
        menu.capture(nodes, filename, menu.BASE)
    return viewport, tabs


def restricted_menu(filename=None):
    nodes = w.more()
    viewport, tabs = page(nodes, menu.MORE, filename)
    actions = [n for n in nodes if n.get("clickable") == "true" and n not in tabs.values()]
    names = tuple(n.get("content-desc") or n.get("text") for n in actions)
    require(names == ROWS, "Rândurile din Mai mult nu corespund drepturilor restrânse.")
    boxes = {name: menu.measure(node, viewport, menu.BASE) for name, node in zip(ROWS, actions)}
    menu.record("restricted-menu", rows=boxes)
    return dict(zip(ROWS, actions)), boxes


def visit():
    c.step("M094 · verificarea celor patru file rămase")
    c.sign_in(expected=menu.events.LIST)
    w.wait_page(menu.events.LIST, c.TITLE, "Vizualizator")
    c.click(c.TITLE)
    nodes = w.wait_page(c.TITLE, "ORGANIZARE")
    _, tabs = page(nodes, menu.HOME, "M049-restricted.png")
    menu.tap(tabs["Plan"])
    nodes = w.wait_page("Plan", c.TITLE, "Etape", "Sarcini", "Calendar")
    _, tabs = page(nodes, "Plan", "M050-restricted.png")
    menu.tap(tabs["Participanți"])
    nodes = w.wait_page(c.TITLE, "Participanți", "Cine participă?", "Lista este goală. Ai acces doar la vizualizare.")
    _, tabs = page(nodes, "Participanți", "M094-participants.png")
    menu.tap(tabs[menu.MORE])
    controls, initial = restricted_menu("M094-restricted.png")
    c.step("M094 · instrumente permise și istoricul cu acces valabil")
    menu.tap(controls["Unelte"])
    nodes = w.wait_page("Unelte", "Logistică", "Instrumente și coordonare", "Schimbă evenimentul", "Deconectare")
    absent(nodes, "Studio de invitații", "Destinatari și răspunsuri", "Documente", "Contracte", "Asistent",
           "Configurarea evenimentului", "Abonamentul evenimentului")
    menu.capture(nodes, "M094-restricted-tools.png", menu.BASE)
    c.back()
    controls, returned = restricted_menu()
    require(returned == initial, "Poziții schimbate după Unelte.")
    menu.tap(controls["Activitate"])
    nodes = w.wait_page("Activitate", c.TITLE)
    absent(nodes, "Deschide invitația", "Deschide contractul", "Deschide documentul")
    c.back()
    _, returned = restricted_menu()
    require(returned == initial, "Poziții schimbate după Activitate.")


def hidden(nodes):
    absent(nodes, *menu.TABS, *menu.ROWS, "Caută în eveniment", "ORGANIZARE", "SPAȚIUL MEU",
           "Detalii activitate", "Filtrează activitatea", "Etapele planului", "Sarcini")
    require(not rotation.fields(nodes) and not any(c.TITLE in n.get(key, "") for n in nodes
            for key in ("text", "content-desc", "hint")), "Identitatea conferinței este încă prezentă.")


def denied():
    nodes = c.screen("Acces restricționat")
    hidden(nodes)
    commands = [n.get("content-desc") or n.get("text") for n in nodes
                if n.get("package") == local.PKG and n.get("clickable") == "true"]
    require(commands == ["Înapoi", "Schimbă contul", "Înapoi la evenimente"]
            and any(n.get("text") == local.EMAIL for n in nodes), "Alte acțiuni sau altă identitate după refuz.")
    # Ecranul de refuz conține adresa contului. Păstrăm doar verificarea comenzilor.
    menu.record("denied", controls=commands, hidden=True)


def exercise(owner, viewer, user, initial, port):
    with rotation.reverse(port):
        event, membership, messages, ledger, listing_matches = prepare(owner, viewer, user, initial)
        base = "/workspaces/" + event
        visit()
        c.step("M094 · retragerea accesului cu meniul deschis")
        qa.remove_viewer(owner, event, membership, user)
        require(not qa.api._request(viewer, "/workspaces"), "Eveniment încă prezent după retragere.")
        forbidden(viewer, base, "/bootstrap", HISTORY, "/timeline", "/guests", "/budget", "/dashboard")

    # Refolosim proba HTTP de autentificare, cu o singură citire prin sesiunea Android.
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        c.sleep(7)  # Se închide conexiunea reutilizabilă cu instanța privată.
        c.step("M094 · Activitate refuzată în aplicație")
        qa.actions.quiet(listener)
        menu.tap(c.controls("Activitate"))
        qa.actions.exchange(listener, "GET", (base + HISTORY).lstrip("/"), 403)
        denied()
        qa.actions.quiet(listener)
        menu.record("android-read", resource="activity", status=403)

    with rotation.reverse(port):
        c.step("M094 · revenire, listă goală, repornire și deconectare")
        c.back()
        hidden(c.screen(login.EMPTY))
        login.stop_localqa()
        c.launch()
        rotation.tap(login.welcome())
        hidden(c.screen(login.EMPTY))
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        require(qa.api._request(owner, base + "/budget") == ledger and not qa.api._request(viewer, "/workspaces")
                and qa.inbox(local.EMAIL) == messages, "Buget schimbat, acces reapărut sau mesaj suplimentar.")
        menu.record("android-verified", restart=True, logout=True, ledgerUnchanged=True, tabs=len(menu.TABS))
        if not listing_matches:
            c.step("M094 · Android verificat, drepturi diferite în lista generală și în eveniment")
        require(listing_matches, "Lista generală păstrează drepturile inițiale după restrângere.")
        menu.record("verified", listingMatchesBootstrap=True)


def run():
    w.installed_apk()
    require(not qa.private_env() and qa.actions.rotation is rotation, "Profilul necesită Mailpit local.")
    with qa.private_api(journey=True):
        rotation.preflight(1055)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1"
                and menu.ui.display() == menu.BASE and not menu._access.bound(), "Mediu de probă incorect.")
        address = "owner" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16)) as (owner, owner_id, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (viewer, user, initial):
            require(owner_id != user, "Aceeași identitate în ambele roluri.")
            try:
                exercise(owner, viewer, user, initial, port)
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
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-more-restricted.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M094 · conferință cu acces limitat, patru file, istoric refuzat după retragere și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        menu.record("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M094 restricted", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
