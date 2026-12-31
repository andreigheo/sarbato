#!/usr/bin/env python3
"""Read-only workspace navigation, plus a reversible theme change on a new local QA account."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from datetime import datetime, timezone, timedelta
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID, uuid4
import hashlib
import json
import os
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("conference", Path(__file__).with_name("android-conference.py"))
tour = module_from_spec(spec)
spec.loader.exec_module(tour)
qa, login, local, rotation, require = tour.qa, tour.login, tour.local, tour.rotation, tour.require
click, back, step = tour.click, tour.back, tour.step
SESSION = "SesiuneDemo"
THEMES = {"light": "Deschisă", "dark": "Închisă", "system": "După sistem"}
results = {}


def installed_apk():
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS, "Profil localQa incorect.")
    apk = Path("mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk")
    package = local.shell("pm", "path", local.PKG).strip().removeprefix(b"package:")
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    require(package.endswith(b"/base.apk") and local.shell("sha256sum", package.decode()).split()[0] == digest.encode(),
            "APK instalat diferit.")
    tour.note("apk", sha256=digest)
    print("Tur localQa SHA-256", digest, flush=True)


def prepare(owner, dated=False, *, draft_author=None):
    step("creare spațiu privat prin API")
    def write(path, data, method="POST", version=None, *, author=owner):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(author)}
        if version is not None:
            headers["If-Match"] = str(version)
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        request = Request(qa.api._BASE + path, method=method, headers=headers, data=json.dumps(data).encode())
        with author.open(request, timeout=16) as response:
            tour.note("fixture-write", method=method, status=response.status)
            require(response.status in (200, 201), "Crearea datelor locale a eșuat.")
            return json.load(response)["data"]

    row = write("/workspaces", {"title": tour.TITLE, "eventType": "conference"})
    # Keep a non-sensitive recovery marker outside the captured evidence.
    # A terminated process may leave a relay before its first screenshot.
    output = getattr(tour, "target", None)
    if isinstance(output, Path) and re.fullmatch(r"/tmp/sarbato-registration-[A-Za-z0-9]{6}/[a-z0-9-]+", str(output)) and \
            re.fullmatch(r"Forum[0-9a-f]{8}", tour.TITLE) and row.get("title") == tour.TITLE:
        marker = output.parent / (output.name + ".event")
        if not marker.exists():
            with marker.open("x", encoding="utf-8") as file:
                file.write(tour.TITLE + "\n")
    require(row["title"] == tour.TITLE and row["role"] == "couple_owner" and row["status"] == "active"
            and row["eventType"] == "conference", "Eveniment neașteptat.")
    base = "/workspaces/" + str(UUID(row["id"]))
    route = base + "/onboarding"
    # Drafts are private to the first author. Keep the event owner for grant checks.
    author = draft_author(base) if draft_author else owner
    draft = qa.api._request(author, route)
    data = {name: {"confirmed": True} for name in (
        "couple", "dateEvents", "location", "guests", "budget", "style", "existingProgress", "planningPreferences")}
    data["couple"].update(title=tour.TITLE, eventType="conference", organizerName="EchipaTest")
    data["dateEvents"].update(civil=False, religious=False, reception=False, flexibleDate=not dated, extraEvents=[SESSION],
                              date=(datetime.now(timezone.utc).date()+timedelta(days=7)).isoformat() if dated else "")
    data["location"].update(city="Brasov", country="Romania")
    data["budget"].update(currency="RON")
    saved = write(route, data, "PATCH", draft["version"], author=author)
    completion = write(route + "/complete", {}, version=saved["version"], author=author)
    require(completion["completed"] and completion["planGeneration"] == "not_started"
            and qa.api._request(author, route)["status"] == "ready", "Configurare incompletă.")
    events = qa.api._request(owner, "/workspaces")
    require(len(events) == 1 and events[0]["id"] == row["id"], "Alt eveniment în cont.")
    return base, set(events[0]["capabilities"])


def wait_page(title, *markers, prefix=None):
    """Distinguish a loaded page from a same-name card in its parent."""
    tour.note("wait", page=tour.control_name(title))
    deadline = monotonic() + 26
    while monotonic() < deadline:
        nodes = [n for n in local.snapshot() if n.get("package") == local.PKG]
        texts = [n.get("text", "").strip() for n in nodes]
        if not nodes or "Se verifică…" in texts:
            sleep(.4)
            continue
        require(not {"Am înțeles", "Acces restricționat", "Încearcă din nou",
                     "Nu am putut încărca sumarul evenimentului."}.intersection(texts), "Eroare de încărcare.")
        headings = [n.get("text", "").strip() for n in nodes if n.get("class") == "android.widget.TextView"
                    and n.get("text", "").strip()]
        # M085 places the event and date above its own heading. The tab alone
        # isn't evidence that the budget has loaded.
        budget = (title == "Buget" and len(headings) >= 3 and headings[0] == tour.TITLE
                  and headings[2] == title and any(value in texts for value in
                  ("Buget total", "Acest eveniment nu are încă un buget.")))
        if headings and (headings[0] == title or budget) and all(value in texts for value in markers) and (
                prefix is None or any(text.startswith(prefix) for text in texts)):
            tour.note("loaded", page=tour.control_name(title), nodes=len(nodes))
            return nodes
        sleep(.3)
    raise rotation.Failure("Pagina nu s-a încărcat.")


def home():
    wait_page(tour.TITLE, "PLANUL TĂU")


def more(title=None, *markers):
    nodes = wait_page("Mai mult", "ORGANIZARE", *markers)
    require(tour.event_menu(nodes), "M094 — meniul evenimentului nu este selectat.")
    tour.notification_button(nodes)
    headings = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView" and n.get("text")]
    expected = tour.TITLE if title is None else title
    require(len(headings) >= 2 and (headings[1] == expected or headings[1].startswith(expected + " · ")),
            "M094 — alt eveniment în antet.")
    return nodes


def enter_more(title=None, *markers):
    click("Mai mult")
    return more(title, *markers)


def back_from_billing():
    back()
    wait_page("Setări și cont", "Profil", "Preferințe", "Abonament", tour.TITLE)
    back()
    more()


def restore():
    login.stop_localqa()
    tour.launch()
    rotation.tap(login.welcome())
    events = wait_page("Evenimentele mele", tour.TITLE)
    selected = tour.visible_control(events, tour.TITLE)
    if selected is not None:
        rotation.tap(selected)
    else:
        click(tour.TITLE)
    home()


def assert_empty(owner, base):
    require(qa.api._request(owner, base + "/invitation-site") is None
            and qa.api._request(owner, base + "/rsvp-form") is None
            and not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"],
            "Turul a creat date pentru invitații.")
    if "copilot.read" in qa.api._request(owner, "/workspaces")[0]["capabilities"]:
        require(not qa.api._request(owner, base + "/copilot/conversations")["items"],
                "Turul a creat o conversație.")


def account(owner):
    def settings():
        wait_page("Setări și cont", "Profil", "Preferințe")

    def preferences():
        click("Preferințe")
        return wait_page("Preferințe", "Tema contului", "Fus orar", "Salvează")

    settings()
    click("Profil")
    profile = wait_page("Profil", "Prenume", "Nume", "Salvează profilul")
    require([n.get("text") for n in rotation.fields(profile)] == ["Test", "Mobil"], "Profil neașteptat.")
    back()
    settings()
    current = qa.api._request(owner, "/me/preferences")
    original, zone = current["theme"], current["timezone"]
    require(original in THEMES, "Tema curentă nu este cunoscută.")
    for theme in ("dark" if original != "dark" else "light", original):
        step("preferințe · " + theme)
        nodes = preferences()
        selector, = [n for n in nodes if n.get("class") == "android.widget.Spinner"]
        rotation.tap(selector)
        choice = THEMES[theme]
        # The dropdown is the foreground accessibility window. Match the desired
        # row only if all three option names are visible on this localQa app.
        deadline = monotonic() + 10
        while monotonic() < deadline:
            options = [n for n in local.snapshot() if n.get("package") == local.PKG and
                       n.get("text") in THEMES.values()]
            if set(THEMES.values()) == {n.get("text") for n in options}:
                option, = [n for n in options if n.get("text") == choice]
                rotation.tap(option)
                break
        else:
            raise rotation.Failure("Selectorul de temă nu este complet.")
        wait_page("Preferințe", choice, "Salvează")
        click("Salvează")
        settings()
        read = qa.api._request(owner, "/me/preferences")
        require(read["theme"] == theme and read["timezone"] == zone, "Preferințele nu au persistat.")
        nodes = preferences()
        require(choice in [n.get("text") for n in nodes], "Tema selectată nu a revenit din API.")
        tour.capture("theme-" + theme)
        back()
        settings()
    back()
    more()


def logistics(grants):
    wait_page("Logistică", tour.TITLE, "Planul meselor")
    tour.capture("logistics")
    for capability, title, marker in (("menu.read", "Meniuri", "Selecții · "),
                                      ("transport.read", "Transport", "Cereri · "),
                                      ("accommodation.read", "Cazare", "Cereri · ")):
        if capability in grants:
            click(title)
            wait_page(title, tour.TITLE, prefix=marker)
            tour.capture({"Meniuri":"M075", "Transport":"M076", "Cazare":"M077"}[title])
            back()
            wait_page("Logistică", tour.TITLE, "Planul meselor")
    back()
    more()


def exercise(owner, grants):
    require({"planning.read", "timeline.read", "calendar.read", "invitation.read",
             "budget.read", "workspace.update", "seating.read"} <= grants, "Acces de organizator incomplet.")

    def check(name, run, start_more):
        step(name)
        try:
            run()
            results[name] = "PASS"
            print("PASS", name, flush=True)
        except Exception as exc:
            results[name] = "FAIL"
            error_note(exc)
            print("FAIL", name, type(exc).__name__, flush=True)
            restore()
            if start_more:
                enter_more()

    def budget():
        click("Buget")
        nodes = wait_page("Buget", tour.TITLE)
        require(any(n.get("text") in ("Buget total", "Acest eveniment nu are încă un buget.") for n in nodes),
                "Buget fără stare.")
        tour.capture("budget")
        back()
        home()

    def calendar():
        click("Calendar")
        nodes = wait_page("Calendar", "Azi")
        require({"Săptămâna anterioară", "Săptămâna următoare"} <=
                {n.get("content-desc") for n in nodes if n.get("clickable") == "true"},
                "Navigarea între săptămâni nu este accesibilă.")
        tour.capture("calendar")
        click("Programul zilei")
        wait_page("Programul zilei", prefix=tour.TITLE + " · ")
        tour.capture("M054")
        back()
        wait_page("Calendar", "Azi")
        back()
        wait_page("Plan", tour.TITLE)
        back()
        home()

    check("budget", budget, False)
    check("calendar", calendar, False)
    enter_more()
    tour.capture("more")

    def visit(name, label, title, markers, route="more", prefix=None):
        click(label)
        if name == "account":
            return account(owner)
        if name == "logistics":
            return logistics(grants)
        wait_page(title, *markers, prefix=prefix)
        if name == "search":
            tour.fill("Caută în eveniment", "AbsentTest")
            click("Caută")
            wait_page("Căutare", "Nu am găsit rezultate. Încearcă alt termen.")
        if name == "notifications":
            tour.capture("M056")
            click("Necitite")
            wait_page("Notificări", tour.TITLE, "Toate")
            click("Toate")
            wait_page("Notificări", tour.TITLE, "Necitite")
        if name not in ("team", "history", "notifications"):
            tour.capture(name)
        if name == "billing":
            return back_from_billing()
        back()
        if route == "studio":
            wait_page("Biblioteca de modele", "Caută un model")
            back()
        if route != "more":
            home()
            enter_more()
        else:
            more()

    routes = [
        ("search", "planning.read", "Caută în eveniment", "Căutare", ["Caută"]),
        ("notifications", None, "Notificări", "Notificări", [tour.TITLE]),
        ("studio", "invitation.read", "Studio de invitații", "Biblioteca de modele", ["Aplică filtrele"], "home"),
        ("distribution", "invitation.read", "Destinatari și răspunsuri", "Distribuire", ["Invitație nepublicată"], "studio"),
        ("logistics", None, "Logistică", "Logistică", []),
        ("vendors", None, "Furnizori", "Furnizori", ["Caută furnizori"]),
        ("operations", None, "Instrumente și coordonare", "Organizare", ["Calculator"]),
        ("documents", "document.read", "Documente", "Documente", ["Nu am găsit documente."]),
        ("contracts", "contract.read", "Contracte", "Contracte", ["Caută"]),
        ("assistant", "copilot.read", "Asistent", "Asistent", ["Nu ai încă nicio conversație."]),
        ("team", "team.read", "Echipă", "Echipă", ["Membri"]),
        ("history", "workspace.read", "Activitate", "Activitate", [tour.TITLE]),
        ("setup", "workspace.update", "Configurarea evenimentului", "Configurare salvată", [SESSION], "home"),
        ("account", None, "Setări și cont", "Setări și cont", []),
        ("billing", "workspace.billing.read", "Abonamentul evenimentului", "Abonamentul evenimentului",
         [tour.TITLE], "more", "Pachetul actual · "),
    ]
    for name, capability, *args in routes:
        if capability and capability not in grants:
            results[name] = "NO_CAPABILITY"
            continue
        check(name, lambda: visit(name, *args), True)

    step("revenire la lista de evenimente și logout")
    click("Schimbă evenimentul")
    wait_page("Evenimentele mele", tour.TITLE)
    step("G22 · organizator fără acces intern")
    profile = qa.api._request(owner, "/me")
    require(profile["contexts"]["platform"] is False, "Contul de test are rol intern.")
    click("Spațiile mele")
    nodes = tour.screen("Unde vrei să intri?")
    require(any(n.get("text") == "Evenimentele mele" for n in nodes)
            and not any(n.get("text") == "Administrarea platformei" for n in nodes),
            "Meniul arată un context nepermis.")
    tour.capture("organizer-contexts")
    with owner.open(Request(qa.api._BASE + "/platform/dashboard"), timeout=12) as response:
        require(response.status == 403, "Cod neașteptat la refuzul accesului intern.")
    results["platform-denied"] = "PASS"
    print("PASS G22 · context absent și refuz 403", flush=True)
    click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def error_note(exc):
    lines = [frame.lineno for frame in traceback.extract_tb(exc.__traceback__) if frame.filename == __file__]
    tour.note("failure", error=type(exc).__name__, lines=lines)


def run():
    installed_apk()
    with qa.private_api(journey=True):
        rotation.preflight()
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages), rotation.reverse(port):
            try:
                step("autentificare locală")
                tour.sign_in()
                base, grants = prepare(owner)
                restore()
                exercise(owner, grants)
                assert_empty(owner, base)
                require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
                require("FAIL" not in results.values(), "Există module neverificate.")
            except (Exception, SystemExit):
                try:
                    tour.failure_logout()
                except (Exception, SystemExit):
                    tour.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()
    print("PASS tur spațiu localQa", sum(v == "PASS" for v in results.values()), "module", flush=True)


if __name__ == "__main__":
    tour.target = Path(sys.argv[1])
    tour.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
    except (Exception, SystemExit) as exc:
        error_note(exc)
        print("FAIL tur localQa ·", tour.stage, type(exc).__name__, flush=True)
        sys.exit(1)
    finally:
        with (tour.target / "tour.json").open("x", encoding="utf-8") as file:
            json.dump({"modules": results, "events": tour.diagnostics}, file, ensure_ascii=False, indent=2)
