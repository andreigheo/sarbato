#!/usr/bin/env python3
"""Private guest pass. Inspect Android accessibility and window metadata only, never pixels."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
import json
import os
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("guest", Path(__file__).with_name("android-guest-flow.py"))
g = module_from_spec(spec)
spec.loader.exec_module(g)
w, c, qa, login, require = g.workspace, g.c, g.qa, g.login, g.require
local = c.local
HEIGHT = 1055
TARGET = local.PKG + "/ro.sarbato.mobile.InviteActivity"
LIVE = "Anunțuri și acces"
OPEN = "Codul meu de acces"
TITLE = "Acces la eveniment"
IMAGE = "Codul QR al grupului pentru acces"
HIDE = "Ascunde codul"
ACTIVE = "Cod activ · Acces de grup"
COUNT = "Persoane înregistrate la intrare · 0"
metrics = []
pass_id = None


def activity(resumed, expected=None):
    # Return only the ActivityRecord and task identifiers for the local guest.
    pattern = rb"ActivityRecord\{(\w+)\s+u\d+\s+" + re.escape(TARGET.encode()) + rb"\s+t(\d+)\b"
    deadline = monotonic() + 10
    while monotonic() < deadline:
        lines = local.shell("dumpsys activity activities | grep -F '" + TARGET + "' || true")
        front = set(re.findall(rb"(?:topResumedActivity|mResumedActivity|ResumedActivity)\s*[:=]\s*" + pattern, lines))
        stack = re.findall(rb"(?m)^[ \t]*(?:\*[ \t]+)?Hist\s*#\d+:\s*" + pattern, lines)
        if len(stack) == 1 and (expected is None or stack[0] == expected) and front == ({stack[0]} if resumed else set()):
            return stack[0]
        sleep(.25)
    raise c.rotation.Failure("Activitatea invitatului nu a ajuns în starea cerută.")


def focused_window():
    raw = local.shell("dumpsys window | grep 'mCurrentFocus=Window{'")
    key = re.search(rb"mCurrentFocus=Window\{([a-f0-9]+)\s+u[0-9]+ ([^}\n]+)", raw)
    require(key and (local.PKG.encode() in key[2] or TITLE.encode() in key[2]), "Altă aplicație în prim-plan.")
    return key[1]


def window_open():
    # A full-screen dialog can inherit its activity title. Track the exact
    # focused WindowState ID obtained while the labelled image is on screen.
    if pass_id is None:
        return False
    windows = local.shell("dumpsys window windows | grep -E 'Window #[0-9]+ Window|[[:space:]]fl='")
    blocks = re.split(rb"(?m)^\s*Window #\d+ Window\{", windows)[1:]
    require(blocks, "Nu se pot verifica ferestrele Android.")
    panels = [block for block in blocks if block.startswith(pass_id + b" ")]
    if not panels:
        return False
    flags = re.search(rb"\bfl=([^\n}]*)", panels[0])
    require(len(panels) == 1 and flags, "Fereastră de acces ambiguă.")
    mask = re.match(rb"0x([0-9a-fA-F]+)", flags[1])
    require(re.search(rb"\bSECURE\b", flags[1]) or (mask and int(mask[1], 16) & 0x2000),
            "Fereastra de acces nu are FLAG_SECURE.")
    return True


def bounds(node):
    x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds", "")))
    require(0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT, "Element în afara ecranului.")
    return x, y, right, bottom


def live():
    nodes = w.wait_page(LIVE, COUNT, OPEN, "Nu sunt anunțuri disponibile.")
    deadline = monotonic() + 4
    while window_open():
        require(monotonic() < deadline, "Fereastra de acces nu s-a închis.")
        sleep(.2)
    require(not any(n.get("text") in (TITLE, ACTIVE, HIDE)
            or n.get("content-desc") == IMAGE for n in nodes), "Codul a rămas vizibil.")


def modal(trigger=OPEN):
    global pass_id
    host = focused_window()
    if trigger == OPEN:
        c.click(trigger)
    else:
        c.dialog_button(trigger)
    deadline = monotonic() + 30
    while monotonic() < deadline:
        # UIAutomator emits node roles and geometry only. Do not fetch a QR,
        # inspect a bitmap, serialize the hierarchy or keep any UI text in the report.
        nodes = c.rotation.snapshot()
        if any(node.get("content-desc") == IMAGE for node in nodes):
            break
        if any(n.get("text") in ("Redeschide invitația", "Verifică din nou", "Am înțeles") for n in nodes):
            metrics.append(dict(unavailable=True))
            raise c.rotation.Failure("Permisul este indisponibil.")
        sleep(.35)
    else:
        raise c.rotation.Failure("Dialogul de acces nu a apărut.")
    pass_id = focused_window()
    require(pass_id != host, "Dialogul nu este distinct de activitate.")
    require(window_open(), "Fereastră protejată absentă.")
    labels = [node.get("text") for node in nodes if node.get("class") == "android.widget.TextView"]
    require(all(labels.count(value) == 1 for value in (TITLE, g.GROUP, w.SESSION, ACTIVE,
                "Arată codul doar personalului de la intrare.", "Se ascunde automat în cel mult un minut."))
            and sum(bool(re.fullmatch(r"Expiră la .+ · \d{2}:\d{2} .+", label or "")) for label in labels) == 1,
            "Informații de accesibilitate incomplete.")
    picture, = [node for node in nodes if node.get("content-desc") == IMAGE]
    require(picture.get("class") == "android.widget.ImageView" and not picture.get("text")
            and picture.get("clickable") == "false" and picture.get("long-clickable") == "false"
            and not any(n.get("class") == "android.widget.EditText" for n in nodes),
            "Rolul imaginii sau comenzile disponibile nu corespund.")
    x, y, right, bottom = bounds(picture)
    require(right - x >= 300 and bottom - y >= 300, "Zona codului este prea mică.")
    button = c.controls(HIDE)
    require(button.get("class") == "android.widget.Button" and button.get("clickable") == "true"
            and button.get("focusable") == "true" and button.get("enabled") == "true", "Ascundere inaccesibilă.")
    left, top, end, lower = bounds(button)
    # 48 dp at the launcher's 200 dpi.
    require(min(end - left, lower - top) >= 60, "Țintă de ascundere prea mică.")
    metrics.append(dict(secure=True, labelled_image=True, status_and_expiry=True, focusable_hide=True,
                        image_size=[right - x, bottom - y], hide_size=[end - left, lower - top]))
    return button


def home_and_resume(identity):
    start = monotonic()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    activity(False, identity)
    while window_open():
        require(monotonic() - start < 8, "Dialogul este încă prezent în fundal.")
        sleep(.2)
    require(monotonic() - start < 12, "Nu se poate atribui ascunderea trecerii în fundal.")
    metrics.append(dict(hidden_on_home=True, observed_ms=round((monotonic() - start) * 1000)))
    # Resume the same excluded task. Relaunching the link would mask a lifecycle bug.
    local.shell("am", "task", "focus", identity[1].decode("ascii"))
    activity(True, identity)
    live()
    metrics.append(dict(same_task=True, hidden_after_resume=True))


def exercise(owner, user):
    c.step("permis de grup pe singurul moment vizibil al conferinței")
    # Select the dated event in the shared fixture only. Display stays at 500 × 1055.
    try:
        g.HEIGHT = 1056
        base, household, members, recipient, version, link = g.fixture(owner)
    finally:
        g.HEIGHT = HEIGHT
    try:
        def get(route):
            return qa.api._request(owner, base + route)

        def audit():
            site = get("/invitation-site")
            group, = get("/rsvp-dashboard")["items"]
            person, = get("/invitation-recipients")["items"]
            require(site["accessPolicy"] == "token_only" and site["published"]["id"] == version
                    and group["householdId"] == household and group["submission"] is None
                    and {row["guestId"] for row in group["members"]} == set(members)
                    and person["id"] == recipient and person["rsvpCompletedAt"] is None
                    and not get("/campaigns")["items"] and not get("/check-in/sessions")["items"],
                    "Efecte neașteptate asupra invitației sau prezenței.")

        require(get("/bootstrap")["subscription"]["plan"] == "FREE", "Planul inițial nu este gratuit.")
        event, = get("/rsvp-dashboard")["events"]
        require(event["title"] == w.SESSION and event["startAt"], "Moment datat lipsă.")
        audit()
        # The only guest URL goes through localQa's in-memory FIFO. The app alone
        # calls /guest/bootstrap and the credential endpoints. No owner login in Android.
        g.share.private_share(link, allow_resume=True)
        del link
        c.screen("Pentru " + g.GROUP)
        c.click("Ghidul zilei")
        w.wait_page("Ghidul zilei", g.GROUP + " · 2 persoane")
        c.click(LIVE)
        live()
        identity = activity(True)
        def wifi():
            return local.shell("settings", "get", "global", "wifi_on").strip()
        require(local.SERIAL == "emulator-5580" and wifi() == b"0" and
                local.shell("settings", "get", "global", "mobile_data").strip() == b"0",
                "Proba începe cu rețelele oprite pe emulatorul dedicat.")
        c.step("fără rețea implicită, codul rămâne ascuns")
        c.click(OPEN)
        nodes = c.screen(TITLE)
        require(any(n.get("resource-id") == "android:id/button1" and
                    n.get("text", "").casefold() == "verifică din nou" for n in nodes), "Reîncercare lipsă.")
        require(not window_open() and not any(n.get("content-desc") == IMAGE for n in nodes),
                "Permis vizibil fără rețea.")
        metrics.append(dict(offline_hidden=True))
        try:
            local.shell("svc", "wifi", "enable")
            deadline = monotonic() + 24
            while not re.search(rb"Active default network: [0-9]+", local.shell(
                    "dumpsys connectivity | grep 'Active default network:' || true")):
                require(monotonic() < deadline, "Rețeaua emulatorului nu s-a conectat.")
                sleep(.5)
            c.step("reîncercare, roluri, dimensiuni și ascundere explicită")
            c.rotation.tap(modal("Verifică din nou"))
            live()
            metrics.append(dict(hidden_by_button=True))
            c.step("HOME și revenire în aceeași activitate fără redeschiderea codului")
            modal()
            home_and_resume(identity)
            c.step("ascundere la pierderea conexiunii")
            modal()
        finally:
            local.shell("svc", "wifi", "disable")
            deadline = monotonic() + 10
            while wifi() != b"0":
                require(monotonic() < deadline, "Wi-Fi nu a revenit la starea inițială.")
                sleep(.25)
        live()
        metrics.append(dict(hidden_on_disconnect=True, wifi_restored=True))
        c.click("Actualizează")
        live()
        audit()
        login.qa.no_saved_session()
        metrics.append(dict(plan="FREE", sessions=0, replies=0, campaigns=0))
    finally:
        login.stop_localqa()
        g.expire_fixture(user, base, household, recipient)


def run():
    require(not os.getenv("ADB_TRACE") and g.share.PKG == local.PKG and g.share.local.SERIAL == local.SERIAL,
            "Configurație localQa neașteptată.")
    w.installed_apk()
    with qa.private_api(journey=True):
        c.rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = c.rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, user_id, messages), c.rotation.reverse(port):
            exercise(owner, user_id)
            require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS permis invitat, accesibilitate și ascundere după HOME, fără capturi.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        print("FAIL permis invitat", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(metrics, indent=2))
