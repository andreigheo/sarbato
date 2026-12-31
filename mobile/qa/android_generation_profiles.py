"""M015 · opening real plans on different emulator profiles, without application."""
from android_generation_delay import slow_poll
from time import monotonic, sleep
from android_profiles import _layout as ui, profile
from android_event_identity_profiles import BASE, _swipe

HOME = "Înapoi acasă"
GENERATE = "Generează planul"
PROGRESS = "Progresul pregătirii planului"
AI = "Permite serviciului AI să folosească detaliile evenimentului pentru plan"


def tap(button):
    x, y, r, b = ui.bounds(button)
    ui.require(button["clickable"] == button["enabled"] == "true", "Comandă indisponibilă.")
    ui.shell("input", "tap", str((x+r)//2), str((y+b)//2))


def start(c):
    c.screen("Detaliile nunții")
    consent_seen = False
    for _ in range(25):
        nodes = ui.snapshot()
        scroll = ui.find(nodes, "ScrollView")
        rect = ui.bounds(scroll)
        consent = ui.find(nodes, "CheckBox", AI)
        if consent:
            ui.require(consent["checked"] == "false", "Acord implicit.")
            consent_seen = True
        button = ui.find(nodes, "Button", GENERATE)
        if button and ui.reachable(button, rect) and consent_seen:
            tap(button)
            return
        _swipe(scroll)
    raise AssertionError("Acțiunea de generare nu a fost găsită.")


def exercise(c, qa, owner, base, name):
    ui.require(ui.display() == BASE, "Profil inițial diferit.")
    ui.PROFILES["phone"] = ("1224x2700", "442", "1.0", "no", False)
    c.step("M015 · profil " + name)
    try:
        with profile(name):
            size, density, _, _, cutout = ui.PROFILES[name]
            width, height = map(int, size.split("x"))
            with slow_poll(c, qa, base) as (held, release):
                start(c)
                deadline = monotonic() + 25
                while monotonic() < deadline:
                    nodes = ui.snapshot()
                    if any(n["text"] == "Pregătim planul" or n["content-desc"] == PROGRESS or
                           n["content-desc"] == "Sarbato" and not ui.find(nodes, "Button", GENERATE)
                           for n in nodes):
                        if ui.find(nodes, "TextView", "Cu ce începeți?"):
                            raise AssertionError("Tranziția nu a fost capturată.")
                        break
                else:
                    raise AssertionError("Așteptare absentă.")
                ui.require(held.wait(6), "A doua citire lipsește.")
                ui.capture(c.target / f"M015-{name}.png", width, height)
                box = ui.bounds(ui.find(nodes, "ScrollView"))
                home = ui.find(nodes, "Button", HOME)
                bar = ui.find(nodes, "ProgressBar", PROGRESS)
                c.note("profile", viewport=box, home=ui.bounds(home) if home else None,
                       progress=ui.bounds(bar) if bar else None)
                ui.require(not cutout or box[1] > 0, "Decupaj ignorat.")
                if name in ("compact", "landscape"):
                    for i in range(5):
                        if home and ui.reachable(home, box):
                            break
                        _swipe(ui.find(nodes, "ScrollView"))
                        nodes = ui.snapshot()
                        home = ui.find(nodes, "Button", HOME)
                        bar = ui.find(nodes, "ProgressBar", PROGRESS)
                        ui.capture(c.target / f"M015-{name}-{i+1}.png", width, height)
                    ui.require(home and ui.reachable(home, box), "Buton inaccesibil prin derulare.")
                    c.note("scrolled", home=ui.bounds(home), progress=ui.bounds(bar) if bar else None)
                if name in ("phone", "tall"):
                    ui.require(home and bar and ui.reachable(home, box), "Progres sau întoarcere inaccesibilă.")
                    x, y, r, b = ui.bounds(home)
                    ui.require(min(r-x, b-y) >= round(48 * int(density)/160), "Comandă sub 48 dp.")
                    tap(home)
                    sleep(.5)
                    release.set()
                    sleep(3)
                    deadline = monotonic()+15
                    while True:
                        labels = {n["text"] for n in ui.snapshot()}
                        if "PLANUL TĂU" in labels or "Cu ce începeți?" in labels or monotonic() >= deadline:
                            break
                    ui.capture(c.target / f"M015-home-{name}.png", width, height)
                    c.note("home", returned="PLANUL TĂU" in labels, old=c.TITLE in labels,
                           current="Ana & Mihai" in labels, proposal="Cu ce începeți?" in labels)
                    ui.require("PLANUL TĂU" in labels and "Cu ce începeți?" not in labels and
                               "Ana & Mihai" in labels, "Întoarcere întreruptă sau titlu vechi.")
                else:
                    c.back()
                    sleep(.5)
                    release.set()
    finally:
        event, = qa.api._request(owner, "/workspaces")
        if base == "/workspaces/" + event["id"] and event["title"] == "Ana & Mihai":
            c.TITLE = event["title"]
    ui.require(ui.display() == BASE, "Profil nerestaurat.")
    deadline = monotonic()+85
    while monotonic() < deadline:
        items = qa.api._request(owner, base + "/plan-proposals")["items"]
        if len(items) == 1 and items[0]["status"] == "ready_for_review":
            break
        sleep(1)
    else:
        raise AssertionError("Lipsește propunerea unică.")
    ui.require(not qa.api._request(owner, base + "/tasks")["items"], "Aplicare prematură.")
    c.note("profile-result", proposals=1, applied=False)
    c.failure_logout()
    c.login.qa.no_saved_session()
