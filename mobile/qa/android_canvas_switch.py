"""M062: type via Text and check both answers to the tool-switch dialog."""
import re
from time import monotonic, sleep


def check(c, field, step, capture, toolbar):
    local, rotation, require = c.local, c.rotation, c.require
    ime = "show_ime_with_hard_keyboard"
    step("M062 · fila Text deschide tastatura și așază cursorul la final")
    require(local.shell("settings", "get", "secure", ime).strip() == b"0", "Profil IME modificat.")
    try:
        local.shell("settings", "put", "secure", ime, "1")
        sleep(.6)
        c.click("Text")
        deadline = monotonic() + 16
        while True:
            match = re.search(rb"type=ime frame=\[0,(\d+)\]\[500,1055\].*?visible=true",
                              local.shell("dumpsys", "window"))
            if match and 0 < int(match[1]) < 905 and b"mInputShown=true" in local.shell("dumpsys", "input_method"):
                break
            require(monotonic() < deadline, "Fila Text nu a deschis tastatura.")
            sleep(.4)
        sleep(.7)
        capture("M062-text-ime")
        nodes = rotation.snapshot()
        edit, = rotation.fields(nodes)
        done, = [n for n in nodes if n.get("text") == "Gata"]
        edge = int(re.search(rb"type=ime frame=\[0,(\d+)\]\[500,1055\].*?visible=true",
                             local.shell("dumpsys", "window"))[1])
        rect, button = [list(map(int, re.findall(r"-?\d+", n.get("bounds")))) for n in (edit, done)]
        c.note("text-ime", keyboard_top=edge, field=rect, button=button, focus=edit.get("focused"))
        require(edit.get("focused") == "true" and edit.get("text") == c.TITLE and
                0 <= rect[1] < rect[3] < button[1] < button[3] <= edge - 8 and min(rect[3]-rect[1], button[3]-button[1]) >= 60,
                "Câmpul sau Gata nu este vizibil deasupra tastaturii.")
        local.shell("input", "text", "Nou")
    finally:
        local.shell("settings", "put", "secure", ime, "0")
        require(local.shell("settings", "get", "secure", ime).strip() == b"0", "Profil IME nerestabilit.")
    sleep(.6)
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        c.back()
    changed = c.TITLE + "Nou"
    require(c.controls(field, editor=True).get("text") == changed, "Cursorul nu era la final.")
    step("M062 · anulare la schimbarea filei, apoi păstrare și anulare în editor")
    c.click("Stil")
    c.screen("Păstrezi modificarea?")
    capture("M062-confirm-switch")
    c.dialog_button("Anulează")
    require(c.controls(field, editor=True).get("text") == changed, "Anularea a pierdut textul.")
    capture("M062-cancel-switch")
    c.click("Stil")
    c.screen("Păstrezi modificarea?")
    c.dialog_button("Păstrează")
    c.screen("Stil")
    c.back()
    c.screen("Modificări nesalvate")
    c.controls(changed)
    capture("M062-keep-switch")
    toolbar("Anulează modificarea")
    c.controls(c.TITLE)
    c.note("switch", cancelled=True, kept=True, undone=True)
    c.rotation.tap(c.controls(c.TITLE))
    require(c.controls(field, editor=True).get("text") == c.TITLE, "Anularea nu a refăcut numele.")
