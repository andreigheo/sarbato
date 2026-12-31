"""M015 · use real navigation keys and TalkBack without UI Automator in the reader session."""
import re
from time import sleep
from android_profiles import _access, _layout as ui, talkback
from android_generation_delay import slow_poll


def hierarchy(reader):
    sections = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", _access.ENTRY))
    active, = [s for s in sections if "mResumed=true" in s and "View Hierarchy:" in s]
    return re.findall(r"^\s*android\.widget\.(\w+)\{[\da-fA-F]+\s+(V\S+)\s+(\S+)",
                      active.partition("View Hierarchy:")[2], re.M)


def exercise(c, qa, owner, base):
    c.step("M015 · navigare cu TalkBack")
    try:
        with talkback() as reader:
            for _ in range(12):
                reader.tab()
                rows = hierarchy(reader)
                buttons = [(kind, state) for kind, flags, state in rows if flags[1:2] == "F" and "C" in flags]
                if buttons and buttons[-1][0] == "Button" and buttons[-1][1][1:2] == "F":
                    break
            else:
                raise AssertionError("Generarea nu a primit focus.")
            ui.require([kind for kind, state in buttons] ==
                       ["ImageButton"] + ["LinearLayout"]*4 + ["CheckBox", "Button"], "Altă pagină.")
            ui.capture(c.target / "M014-focus-generate.png", 500, 1055)
            with slow_poll(c, qa, base) as (held, release):
                reader.shell("input", "keyevent", "KEYCODE_ENTER")
                ui.require(held.wait(15), "Generarea nu a intrat în așteptare.")
                reader.check()
                rows = hierarchy(reader)
                ui.require(any(kind == "ProgressBar" for kind, _, _ in rows), "Bara nu este vizibilă.")
                reader.tab()
                rows = hierarchy(reader)
                focused = [kind for kind, flags, state in rows if flags[1:2] == state[1:2] == "F" and "C" in flags]
                ui.require(focused == ["Button"] and sum(kind == "Button" for kind, _, _ in rows) == 1,
                           "Focusul nu a ajuns la întoarcere.")
                ui.capture(c.target / "M015-focus.png", 500, 1055)
                c.note("tab", home=True, reader=True)
                reader.shell("input", "keyevent", "KEYCODE_ENTER")
                sleep(.5)
                release.set()
                sleep(3)
                reader.check()
    finally:
        event, = qa.api._request(owner, "/workspaces")
        if base == "/workspaces/" + event["id"] and event["title"] == "Ana & Mihai":
            c.TITLE = event["title"]
    c.screen("PLANUL TĂU")
    ui.require(not _access.bound(), "TalkBack nu a revenit la starea inițială.")
    proposal, = qa.api._request(owner, base + "/plan-proposals")["items"]
    ui.require(proposal["status"] == "ready_for_review" and not qa.api._request(owner, base + "/tasks")["items"],
               "Rezultat neașteptat.")
    c.failure_logout()
    c.login.qa.no_saved_session()
