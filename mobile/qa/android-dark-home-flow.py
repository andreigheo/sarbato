#!/usr/bin/env python3
"""M231 on a light AVD. Only the new private conference owner's theme changes."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from time import monotonic, sleep
from uuid import uuid4

from PIL import Image

sys.dont_write_bytecode = True
spec = spec_from_file_location("dark_settings", Path(__file__).with_name("android-settings-flow.py"))
settings = module_from_spec(spec)
spec.loader.exec_module(settings)
runner, c, w, qa, require = settings.runner, settings.c, settings.w, settings.qa, settings.require
HEIGHT = 1054
PREFS = "/me/preferences"
SITE = "/invitation-site"


def seed(owner, base):
    w.assert_empty(owner, base)
    hero = dict(id="hero", type="hero", visible=True, title="Copertă",
                content=dict(names=c.TITLE, subtitle="Programul zilei"))
    payload = dict(slug="qa-dark-" + uuid4().hex, accessPolicy="TOKEN_ONLY", defaultLanguage="ro",
                   availableLanguages=["ro"], document=dict(sections=[hero]),
                   settings=dict(template="bujor", experience=dict(enabled=True, opening="matched", style="envelope")))
    initial = qa.api._request(owner, base + SITE + "/draft", method="PUT",
                              body=payload, csrf=qa.workspace.csrf(owner))
    require(initial["workspaceId"] == base.split("/")[-1] and initial["accessPolicy"] == "token_only"
            and initial["status"] == "draft" and initial["published"] is None
            and initial["draft"]["settings"]["template"] == "bujor" and initial["draft"]["versionNumber"] == 1
            and initial["draft"]["document"] == payload["document"], "Schița Bujor nu corespunde.")
    require(qa.api._request(owner, base + "/dashboard")["nextBestAction"]["type"] == "invitation.publish",
            "Sumarul nu propune continuarea schiței.")
    return initial


def bounds(node):
    x, y, r, b = map(int, re.findall(r"-?\d+", node.get("bounds")))
    require(0 <= x < r <= 500 and 0 <= y < b <= HEIGHT, "Element în afara ecranului.")
    return x, y, r, b


def touch(node):
    x, y, r, b = bounds(node)
    require(min(r-x, b-y) >= 60 and node.get("enabled") == node.get("clickable") == "true",
            "Control inactiv sau mai mic de 48 dp la 200 dpi.")
    return node


def luminance(rgb):
    def linear(channel):
        v = channel / 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return sum(weight * linear(value) for weight, value in zip((.2126, .7152, .0722), rgb))


def contrast(image, node, dark, minimum=4.5):
    # Estimate solid text against the predominant background, ignoring antialiased edge pixels.
    region = image.crop(bounds(node))
    colors = region.getcolors(region.width * region.height)
    background = luminance(max(colors)[1])
    require(background < .15 if dark else background > .60, "Fundalul nu corespunde temei.")
    ratio = max((max(ink, background) + .05) / (min(ink, background) + .05)
                for count, color in colors if count >= 30 for ink in (luminance(color),))
    require(ratio >= minimum, "Contrast insuficient.")
    return round(ratio, 2)


def screen(label, dark, active="Acasă"):
    require(c.local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"], "Tema sistemului s-a schimbat.")
    home = active == "Acasă"
    nodes = (w.wait_page(c.TITLE, "Invitația ta", "Continuă editarea", "PLANUL TĂU") if home
             else w.wait_page("Plan", c.TITLE, "Etape", "Sarcini", "Calendar"))

    def element(text, kind="TextView"):
        match, = [n for n in nodes if n.get("text") == text and n.get("class") == "android.widget." + kind]
        return match

    tabs = {name: touch(element(name, "Button")) for name in ("Acasă", "Plan", "Participanți", "Buget", "Mai mult")}
    require([key for key, tab in tabs.items() if tab.get("selected") == "true"] == [active],
            "Selecția din navigare nu corespunde paginii.")
    if home:
        touch(element("Continuă editarea", "Button"))
    c.capture(label, HEIGHT)
    with Image.open(c.target / (label + ".png")) as source:
        image = source.convert("RGB")
    histogram = image.crop((8, 80, 492, HEIGHT-80)).convert("L").histogram()
    proportion = sum(histogram[:100] if dark else histogram[156:]) / sum(histogram)
    require(proportion >= .60, "Tema nu acoperă suprafața principală.")
    c.note("appearance", page=label, dark=dark, area=round(proportion, 3),
           title=contrast(image, element(c.TITLE if home else "Plan"), dark),
           tab=contrast(image, tabs[active], dark, 3),
           card=contrast(image, element("Invitația ta"), dark) if home else None)
    return tabs


def account():
    w.enter_more()
    c.click("Setări și cont")
    settings.settings()


def change(owner, before, after):
    account()
    c.click("Preferințe")

    def selection(theme):
        nodes = w.wait_page("Preferințe", "Tema contului", "Fus orar", "Salvează", w.THEMES[theme])
        example, = [n for n in nodes if n.get("content-desc") == "Alege tema închisă"]
        require(example.get("selected") == str(theme == "dark").lower(), "Selecție vizuală și selector diferite.")
        return nodes, touch(example)

    nodes, preview = selection(before)
    if after == "dark":
        c.rotation.tap(preview)
    else:
        spinner, = [n for n in nodes if n.get("class") == "android.widget.Spinner"]
        c.rotation.tap(spinner)
        deadline = monotonic() + 10
        while monotonic() < deadline:
            options = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG
                       and n.get("text") in w.THEMES.values()]
            if {n.get("text") for n in options} == set(w.THEMES.values()):
                row, = [n for n in options if n.get("text") == w.THEMES[after]]
                c.rotation.tap(row)
                break
            sleep(.25)
        else:
            raise c.rotation.Failure("Selector incomplet.")
    selection(after)
    before_save = qa.api._request(owner, PREFS)
    require(before_save["theme"] == before, "Tema a fost salvată înainte de confirmare.")
    c.click("Salvează")
    settings.settings()
    require(qa.api._request(owner, PREFS) == dict(before_save, theme=after), "Preferințe neașteptate.")
    c.click(c.TITLE)


def exercise(owner):
    c.step("M231 · conferință privată cu schiță Bujor")
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require({"invitation.read", "invitation.write", "planning.read", "timeline.read"} <= grants, "Acces incomplet.")
    initial = seed(owner, base)
    w.restore()
    original = qa.api._request(owner, PREFS)
    previous = original["theme"]
    require(previous in ("light", "system"), "Contul nou nu are o temă inițială luminoasă.")
    screen("M231-before", False)
    try:
        c.step("M231 · alegere în aplicație și repornire")
        change(owner, previous, "dark")
        screen("M231-saved", True)
        w.restore()
        tabs = screen("M231", True)
        require(qa.api._request(owner, PREFS)["theme"] == "dark", "Tema s-a pierdut la repornire.")
        c.step("M231 · plan și deschiderea schiței fără modificări")
        c.rotation.tap(tabs["Plan"])
        tabs = screen("M231-plan", True, "Plan")
        c.rotation.tap(tabs["Acasă"])
        screen("M231-back", True)
        c.click("Continuă editarea")
        w.wait_page("Invitația mea", "Schiță salvată")
        c.back()
        w.home()
        c.step("M231 · revenire la tema inițială")
        change(owner, "dark", previous)
        screen("M231-return", False)
        w.restore()
        screen("M231-restored", False)
        require(qa.api._request(owner, PREFS) == original, "Preferințele originale nu au revenit.")
    finally:
        if qa.api._request(owner, PREFS)["theme"] != previous:
            qa.api._request(owner, PREFS, method="PATCH", csrf=qa.workspace.csrf(owner), body=dict(theme=previous))
            require(qa.api._request(owner, PREFS)["theme"] == previous, "Restaurarea temei a eșuat.")
            c.note("theme-restored-after-failure")
    require(qa.api._request(owner, base + SITE) == initial and qa.api._request(owner, base + "/rsvp-form") is None
            and not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"],
            "Schiță modificată sau destinatari, campanii ori formular create.")
    account()
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M231 · Acasă în tema închisă, navigare, repornire și restaurare")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M231", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
