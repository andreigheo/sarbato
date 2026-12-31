#!/usr/bin/env python3
"""Conference on the localQa AVD with a private NestJS and independent API readback."""
from importlib.util import module_from_spec, spec_from_file_location
from datetime import date
from pathlib import Path
from time import monotonic, sleep
from uuid import UUID
import hashlib
import json
import os
import re
import secrets
import signal
import struct
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("conference_membership", Path(__file__).with_name("android-login-membership.py"))
qa = module_from_spec(spec)
spec.loader.exec_module(qa)
login, local, rotation, intents, require = qa.login, qa.local, qa.rotation, qa.intents, qa.require
TITLE = "Forum" + secrets.token_hex(4)
TASK = "PregatireScena"
GROUP = "EchipaTehnica"
PERSON = "Ioana Pop"
stage = "precondiții"
started = monotonic()
diagnostics = []


def note(event, **details):
    diagnostics.append(dict(elapsed=round(monotonic() - started, 2), stage=stage, event=event, **details))


def control_name(label):
    # Labels in this script are constants or one of four generated fixture values.
    if label in (TITLE, TASK, PERSON, GROUP):
        return "fixture"
    return label


def diagnostic_failure(exc):
    lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
    note("failure", error=type(exc).__name__, lines=lines)
    print("FAIL conferință ·", stage, type(exc).__name__, "→".join(map(str, lines)), flush=True)
    if target.is_dir() and not (target / "diagnostic.json").exists():
        with (target / "diagnostic.json").open("x", encoding="utf-8") as file:
            json.dump(diagnostics, file, ensure_ascii=False, indent=2)
        print("Diagnostic fără date de cont · conference/diagnostic.json", flush=True)


def step(name):
    global stage
    stage = name
    note("step")
    print("Conferință · " + name, flush=True)


def capture(name, height=1055):
    require(height in (1050,1052,1054,1055,1056,1057,1058,1281), "Înălțime incorectă.")
    image = local.adb("exec-out", "screencap", "-p")
    require(image.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", image[16:24]) == (500, height),
            "Captura Android nu corespunde profilului.")
    with (target / (name + ".png")).open("xb") as file:
        file.write(image)


def screen(label, kind="TextView"):
    note("screen", control=control_name(label))
    try:
        _, nodes = intents.wait_for(local, kind, label, timeout=24)
    except intents.Failure:
        known = ("PLANUL TĂU","Persoane","Participanți","Cine participă?","Adaugă primul participant",
                 "Grupuri","Confirmări","Se verifică…","Am înțeles","Acces restricționat","Evenimentele mele",
                 "Pe cine inviți?", "Sarcină", "Participă", "Plan", "Invitația mea")
        nodes = [n for n in local.snapshot() if n.get("package") == local.PKG]
        note("missing-screen", markers=[v for v in known if any(
            n.get("text", "").casefold() == v.casefold() for n in nodes)], nodes=len(nodes),
            types=[n.get("class","").split(".")[-1] for n in nodes[:60]])
        raise
    require(not any("Nu am putut" in n.get("text", "") for n in nodes), "Rezultat incert.")
    return nodes


def visible_control(nodes, label, editor=False):
    """Read an existing viewport. Never reuse nodes after an input action."""
    for i, node in enumerate(nodes):
        if node.get("text", "").strip() != label:
            continue
        if editor:
            following = next((v for v in nodes[i + 1:] if v.get("class") in
                              ("android.widget.EditText", "android.widget.TextView")), None)
            if following is None or following.get("class") != "android.widget.EditText":
                continue
            node = following
        if node.get("enabled") != "true":
            continue
        x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
        # A clipped TextView may be a clickable card's title. Require a safe
        # center even for a short label or a partially visible IME editor.
        if bottom - y >= (44 if editor else 20) and 45 <= (y + bottom) // 2 <= rotation._verified_height - 55:
            return node
        # A compact title may belong to a full-size clickable row. Verify the
        # actual ancestor rather than treating a small label as a touch target.
        if (not editor and node.get("class") == "android.widget.TextView"
                and node.get("clickable") == "false" and 15 <= bottom - y < 20):
            for parent in reversed(nodes[:i]):
                if parent.get("clickable") != "true" or node not in parent.iter("node"):
                    continue
                left, top, end, lower = map(int, re.findall(r"-?\d+", parent.get("bounds")))
                if (parent.get("enabled") == "true" and end - left >= 60 and lower - top >= 60
                        and 0 <= left <= x < right <= end <= 500
                        and 0 <= top <= y < bottom <= lower <= rotation._verified_height
                        and 45 <= (y + bottom) // 2 <= rotation._verified_height - 55):
                    note("row-title", bounds=[x, y, right, bottom], row=[left, top, end, lower])
                    return node
                break
    return None


def _label_visible(nodes, label):
    matches = [node for node in nodes if node.get("package") == local.PKG
               and node.get("class") == "android.widget.TextView"
               and node.get("text") == label and node.get("enabled") == "true"]
    require(len(matches) <= 1, "Etichetă duplicată.")
    if not matches:
        return False
    x, y, right, bottom = map(int, re.findall(r"-?\d+", matches[0].get("bounds")))
    if 0 < x < right < 500 and 45 <= y < bottom <= rotation._verified_height - 55 and bottom - y >= 15:
        note("static-text", bounds=[x, y, right, bottom])
        return True
    return False


def inspect_text(*labels):
    """Verify static text on one screen. Actions still use the touch checks."""
    nodes = screen(labels[0])
    for label in labels:
        require(_label_visible(nodes, label), "Detaliu absent sau tăiat pe ecran.")


def inspect_controls(labels, nodes=None):
    """Batch read-only assertions. Fall back to the full scroll check for off-screen rows."""
    if nodes is None:
        nodes = [n for n in local.snapshot() if n.get("package") == local.PKG]
    require(not any(n.get("text") == "Am înțeles" for n in nodes), "Aplicația a afișat o eroare.")
    found = {}
    for label in labels:
        node = visible_control(nodes, label)
        if node is None:
            found[label] = controls(label)
            nodes = []  # The fallback may have scrolled.
        else:
            note("visible", grouped=True)
            found[label] = node
    return found


MORE_TOOLS = frozenset(("Logistică", "Studio de invitații", "Destinatari și răspunsuri",
                        "Instrumente și coordonare", "Documente", "Contracte", "Asistent",
                        "Configurarea evenimentului", "Schimbă evenimentul"))
MORE_SETTINGS = {"Setări și cont": None, "Abonamentul evenimentului": "Abonament",
                 "Deconectare": "Deconectare"}


def event_menu(nodes):
    """Distinguish M094 from Home, other event pages and the supplier's own menu."""
    headings = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView" and n.get("text")]
    active = [n.get("text") for n in nodes if n.get("class") == "android.widget.Button"
              and n.get("selected") == "true"]
    return (headings[:1] == ["Mai mult"] and "ORGANIZARE" in headings and active == ["Mai mult"]
            and any(n.get("content-desc") == "Setările contului" for n in nodes))


def notification_button(nodes):
    bell, = [n for n in nodes if n.get("class") == "android.widget.ImageButton"
             and n.get("content-desc") == "Notificări"]
    require(bell.get("enabled") == bell.get("clickable") == "true", "Notificări inaccesibile.")
    return bell


def menu_target(label, nodes):
    if label == "Notificări":
        return notification_button(nodes)
    if label in MORE_TOOLS:
        rotation.tap(controls("Unelte"))
        screen("Unelte")
        return controls(label)
    destination = MORE_SETTINGS[label]
    settings = controls("Setări")
    if destination is None:
        return settings
    rotation.tap(settings)
    screen("Setări și cont")
    return controls(destination)


def controls(label, editor=False, *, navigate=False):
    return _locate(label, editor, navigate, static=False)


def read_label(label):
    """Scroll to a complete static caption. Never return a node for tapping."""
    _locate(label, False, False, static=True)


def _locate(label, editor, navigate, *, static):
    note("label" if static else "editor" if editor else "control", control=control_name(label))
    deadline = monotonic() + 42
    previous = None
    direction = 1
    while monotonic() < deadline:
        nodes = [n for n in local.snapshot() if n.get("package") == local.PKG]
        if not nodes or any(n.get("text") == "Se verifică…" for n in nodes):
            sleep(.4)
            continue
        note("viewport", nodes=len(nodes), editors=len(rotation.fields(nodes)),
             buttons=sum(n.get("class") == "android.widget.Button" for n in nodes))
        require(not any(n.get("text") == "Am înțeles" for n in nodes), "Aplicația a afișat o eroare.")
        if navigate and event_menu(nodes):
            return menu_target(label, nodes)
        if static:
            if _label_visible(nodes, label):
                return
            node = None
        else:
            node = visible_control(nodes, label, editor)
        if node is not None:
            note("visible", bounds=list(map(int, re.findall(r"-?\d+", node.get("bounds")))))
            return node
        signature = tuple((n.get("text"), n.get("bounds")) for n in nodes)
        if signature == previous:
            if direction < 0:
                break
            direction = -1
        previous = signature
        # The right margin is inside the ScrollView, outside the number fields,
        # spinners, multiline editors and their potentially scrollable children.
        start, end = ("800", "480") if direction > 0 else ("480", "800")
        note("scroll", direction=direction)
        local.shell("input", "swipe", "482", start, "482", end, "650")
        sleep(.45)
    raise rotation.Failure("Control absent")


def dialog_button(label):
    # Native Android dialogs capitalize their actions on some themes.
    node, _ = intents.wait_for(local, "Button", label, timeout=16)
    require(node.get("clickable") == "true" and node.get("resource-id") in
            {"android:id/button1", "android:id/button2"}, "Nu este o acțiune de dialog.")
    rotation.tap(node)


def click(label):
    routed = label in MORE_TOOLS or label in MORE_SETTINGS or label == "Notificări"
    rotation.tap(controls(label, navigate=routed))


def fill(label, value, *, placeholder=None):
    field = controls(label, editor=True)
    if placeholder is not None:
        note("placeholder", matched=field.get("text") == placeholder, empty=not field.get("text"))
    require(not field.get("text") or field.get("text") == field.get("hint") or
            (placeholder is not None and field.get("text") == placeholder) or
            (label == "Nume grup" and field.get("text") == "Opțional pentru o persoană"),
            "Câmpul trebuie să fie gol · " + label)
    left, top, right, bottom = map(int, re.findall(r"-?\d+", field.get("bounds", "")))
    require(field.get("clickable") == "true" and 0 <= left < right <= 500 and
            0 <= top < bottom <= rotation._verified_height, "Câmp în afara profilului Android verificat.")
    local.type_at((left + right) // 2, (top + bottom) // 2, value)
    require(any(n.get("text") == value for n in rotation.fields(rotation.snapshot())),
            "Editare nereținută · " + label)
    if placeholder is not None:
        require(controls(label, editor=True).get("text") == value, "Altă valoare în locul sugestiei.")


def back():
    local.shell("input", "keyevent", "KEYCODE_BACK")


def launch():
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Pornire localQa eșuată.")


def sign_in(expected=None):
    launch()
    rotation.tap(login.welcome())
    login.enter_email()
    _, password, _ = qa.actions.form(True)
    local.type_at(*intents.center(password), local.PASSWORD)
    sleep(1.6)
    nodes, password, _ = qa.actions.form(True)
    require(password.get("text") in {mask * len(local.PASSWORD) for mask in "•●*"}, "Parola nu este mascată.")
    rotation.tap(qa.actions.button(nodes, qa.actions.LOGIN))
    screen(expected or login.EMPTY)


def setup(*, dated=False):
    day = None
    def entry(title, name):
        nodes = screen(title)
        if dated:
            if b"mInputShown=false" not in local.shell("dumpsys", "input_method"):
                ime = qa.recheck.load("android-confirmed-pending").ime
                first = ime.ime_top()
                sleep(.25)
                require(first == ime.ime_top() and not 0 < first < 1025,
                        "Tastatura acoperă formularul.")
            capture(name)
        return nodes
    step("alegere conferință")
    click("Creează un eveniment")
    nodes = screen("Ce organizezi?")
    selected = [n.get("text") for n in nodes if n.get("class") == "android.widget.RadioButton"
                and n.get("checked") == "true"]
    require(selected == ["Nuntă"], "Selecția inițială nu este Nuntă.")
    capture("M009")
    click("Conferință")
    require(controls("Conferință").get("checked") == "true", "Tipul nu este selectat.")
    capture("01-conference")
    click("Continuă")
    step("identitate și data de azi" if dated else "identitate și dată flexibilă")
    nodes = entry("Numele și data", "M010-entry")
    require(not any(n.get("text") in {"Primul partener", "Al doilea partener"} for n in nodes),
            "Formular de nuntă la conferință.")
    fill("Organizator", "AsociatiaTest")
    fill("Titlul evenimentului", TITLE)
    unknown = controls("Încă nu știm data")
    if (unknown.get("checked") == "true") == dated:
        rotation.tap(unknown)
    if dated:
        day = date.fromisoformat(local.shell("date", "+%Y-%m-%d").decode().strip())
        click("Alege data")
        dialog_button("OK")
        months = "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split()
        screen(f"{day.day} {months[day.month - 1]} {day.year}", "Button")
    if dated:
        entry("Numele și data", "02-identity")
    else:
        capture("02-identity")
    click("Continuă")
    step("loc, buget și preferințe")
    entry("Locul și participanții", "M011-entry")
    fill("Oraș", "Brasov")
    if dated:
        entry("Locul și participanții", "03-location")
    else:
        capture("03-location")
    click("Continuă")
    screen("Bugetul și stilul")
    capture("04-budget")
    click("Continuă")
    screen("Ce ați rezolvat?")
    capture("05-preferences")
    click("Verifică detaliile")
    step("sesiune principală fără generare de plan")
    screen("Detaliile evenimentului")
    capture("06-summary-top")
    require(controls("Sesiune principală", editor=True).get("text") == TITLE, "Sesiune principală incorectă.")
    if dated:
        controls("Finalizează configurarea")
    capture("06-summary")
    click("Finalizează configurarea")
    screen("PLANUL TĂU")
    require(not any(n.get("text") == "Publică invitația digitală" for n in rotation.snapshot()),
            "Conferința fără invitații a primit sugestia de publicare.")
    capture("07-home")
    return day.isoformat() if day else None


def task_and_person():
    step("creare și finalizare sarcină")
    click("Adaugă o sarcină")
    screen("Sarcină nouă")
    fill("Titlu", TASK)
    click("Creează sarcina")
    screen("Sarcină")
    screen(TASK)
    capture("08-task")
    click("Marchează ca finalizată")
    controls("Redeschide sarcina")
    capture("09-completed")
    back()
    screen("PLANUL TĂU")
    step("participant fără adresă sau invitație")
    click("Participanți")
    nodes = screen("Cine participă?")
    capture("empty-participants")
    primary = controls("Adaugă primul participant")
    require(primary.get("class") == "android.widget.Button", "Acțiune de creare greșită.")
    rotation.tap(primary)
    screen("Adaugă participanți")
    fill("Nume grup", GROUP)
    fill("Prenume · 1", "Ioana")
    fill("Nume · 1", "Pop")
    click("Adaugă în listă")
    screen(GROUP)
    screen(PERSON)
    capture("10-person")


def readback(owner):
    step("recitire independentă NestJS")
    def read(path):
        note("api", resource=path.rsplit("/", 1)[-1])
        return qa.api._request(owner, path)
    events = read("/workspaces")
    require(len(events) == 1 and events[0]["eventType"] == "conference" and events[0]["title"] == TITLE
            and not events[0].get("eventDate"), "Eveniment greșit, duplicat sau dată inventată.")
    base = "/workspaces/" + str(UUID(events[0]["id"]))
    setup_data = read(base + "/onboarding")
    dates = setup_data["dateEvents"]
    require(setup_data["status"] == "ready" and setup_data["location"]["city"] == "Brasov"
            and setup_data["couple"]["eventType"] == "conference" and dates.get("flexibleDate")
            and dates["extraEvents"] == [TITLE]
            and all(dates.get(k) is False for k in ("civil", "religious", "reception")),
            "Configurarea sau sesiunea conferinței nu a persistat.")
    tasks = read(base + "/tasks")["items"]
    require(len(tasks) == 1 and tasks[0]["title"] == TASK and tasks[0]["status"] == "completed",
            "Sarcina finalizată nu este unică.")
    people = read(base + "/guests")
    require(people["summary"]["totalGuests"] == 1 and people["summary"]["totalHouseholds"] == 1
            and people["items"][0]["firstName"] == "Ioana" and people["items"][0]["lastName"] == "Pop",
            "Participant diferit sau duplicat.")
    require(read(base + "/invitation-site") is None and read(base + "/rsvp-form") is None
            and not read(base + "/invitation-recipients")["items"]
            and not read(base + "/campaigns")["items"], "S-au creat date pentru invitații sau campanii.")


def restart():
    step("repornire la rece, recitire sarcini și participanți")
    login.stop_localqa()
    launch()
    rotation.tap(login.welcome())
    screen("Evenimentele mele")
    click(TITLE)
    screen("PLANUL TĂU")
    click("Sarcini")
    screen("Finalizate", "Button")
    click("Finalizate")
    screen(TASK)
    capture("11-restored-task")
    back()
    screen("Plan")
    back()
    screen("PLANUL TĂU")
    click("Participanți")
    nodes = screen("Persoane", "Button")
    capture("directory")
    require(any(n.get("class") == "android.widget.Button" and n.get("clickable") == "true" and
                n.get("enabled") == "true" and n.get("content-desc") == "Adaugă persoană sau grup"
                for n in nodes), "Lipsește butonul accesibil pentru adăugare.")
    controls(PERSON)
    capture("12-restored-person")
    back()
    screen("PLANUL TĂU")
    click("Schimbă evenimentul")
    screen("Evenimentele mele")
    click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def failure_logout():
    # The login screen had no prior session. Reopen this run's private account and
    # use only the ordinary logout action. Never clear preferences or app data.
    try:
        login.qa.no_saved_session()
        return
    except Exception:
        pass
    launch()
    rotation.tap(login.welcome())
    nodes = screen("Evenimentele mele")
    require(any(n.get("text") in (TITLE, login.EMPTY) for n in nodes), "Identitate neconfirmată la curățare.")
    click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS, "Profil localQa incorect.")
    apk = Path("mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk")
    package = local.shell("pm", "path", local.PKG).strip().removeprefix(b"package:")
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    require(package.endswith(b"/base.apk") and local.shell("sha256sum", package.decode()).split()[0] == digest.encode(),
            "APK instalat diferit.")
    print("Conferință localQa SHA-256", digest, flush=True)
    target.mkdir(parents=True, exist_ok=False)
    with qa.private_api(journey=True):
        rotation.preflight()
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța NestJS privată nu a fost identificată.")
        step("cont sintetic și verificare prin Mailpit")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages), rotation.reverse(port):
            try:
                sign_in()
                setup()
                task_and_person()
                readback(owner)
                restart()
                readback(owner)
                require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            except (Exception, SystemExit) as exc:
                note("interrupted", error=type(exc).__name__)
                try:
                    failure_logout()
                except (Exception, SystemExit):
                    print("Curățarea localQa după întrerupere nu a fost confirmată.", flush=True)
                raise
            finally:
                login.stop_localqa()
    print("PASS conferință fără invitații — configurare, participant, sarcină, relansare, recitire și deconectare.")


if __name__ == "__main__":
    target = Path(sys.argv[1])
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
    except (Exception, SystemExit) as exc:
        # Never write an arbitrary failure screenshot or the exception text.
        diagnostic_failure(exc)
        sys.exit(1)
