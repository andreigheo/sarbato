"""M016 · rename from the native dialog, validate empty input and cancel an addition."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
from android_profiles import _layout as ui

spec = spec_from_file_location("ime", Path(__file__).with_name("android-registration-ime.py"))
ime = module_from_spec(spec)
spec.loader.exec_module(ime)


def exercise(c, rows):
    c.step("M016 · tastatură și redenumire")
    original = rows[0]["title"]
    desc = "Modifică sarcina "
    button = ui.find(ui.snapshot(), "ImageButton", desc + original)
    ui.require(button and button["enabled"] == "true", "Editare indisponibilă.")
    full = ime.bottom(ime.snapshot())
    previous = ime.shell("settings", "get", "secure", ime.SETTING)
    ui.require(previous == "0" and ime.SERIAL == c.local.SERIAL and ime.PKG == c.local.PKG, "Profil IME diferit.")
    try:
        ime.shell("settings", "put", "secure", ime.SETTING, "1")
        ui.shell("input", "tap", *map(str, c.intents.center(button)))
        _, nodes = c.intents.wait_for(c.local, "TextView", "Titlul sarcinii", timeout=15)
        field, = c.rotation.fields(nodes)
        ui.require(field.get("text") == original, "Titlu inițial diferit.")
        c.rotation.tap(field)
        ime.wait_for_ime(full)
        ime.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(original)))
        field = ui.find(ui.snapshot(), "EditText")
        ui.require(field and not field["text"], "Titlul nu a fost golit.")
        c.dialog_button("Confirmă")
        sleep(.6)
        c.capture("M016-empty")
        empty = ui.snapshot()
        field = ui.find(empty, "EditText")
        error = ui.find(empty, "TextView", "Introdu titlul sarcinii.")
        buttons = [n for n in empty if n["class"] == "android.widget.Button"]
        ui.require(error and len(buttons) == 2 and ui.bounds(field)[3] <= ui.bounds(error)[1] and
                   ui.bounds(error)[3] <= min(ui.bounds(n)[1] for n in buttons), "Mesaj suprapus.")
        ui.require(field and field["focused"] == "true" and not field["text"], "Dialog închis fără titlu.")
        title = "Verifica detaliile pentru furnizori si confirma programul intregii echipe"
        ime.shell("input", "text", title.replace(" ", "%s"))
        nodes = ui.snapshot()
        field = ui.find(nodes, "EditText", title)
        ui.require(field and field["focused"] == "true", "Titlul lung nu a fost păstrat.")
        top = ime.ime_top()
        for control in [field] + [n for n in nodes if n["class"] == "android.widget.Button"]:
            ui.require(ui.bounds(control)[3] <= top, "Tastatura acoperă dialogul.")
        c.note("keyboard", top=top, field=ui.bounds(field), length=len(title))
        ui.require(not ui.find(nodes, "TextView", "Introdu titlul sarcinii."), "Eroarea nu s-a stins.")
        c.capture("M016-keyboard")
        c.step("M016 · revenire cu titlul neconfirmat")
        c.local.shell("input", "keyevent", "KEYCODE_HOME")
        sleep(2)
        ui.require(b"mStopped=true" in c.local.shell("dumpsys", "activity", c.login.roles.ENTRY),
                   "Aplicația nu este în fundal.")
        ui.require(b"Status: ok" in c.local.shell("am", "start", "-W", *c.login.roles.LAUNCH),
                   "Revenire eșuată.")
        _, nodes = c.intents.wait_for(c.local, "TextView", "Titlul sarcinii", timeout=20)
        field, = c.rotation.fields(nodes)
        ui.require(field.get("text") == title, "Titlu nesalvat pierdut.")
        c.capture("M016-resumed-editor")
        c.dialog_button("Confirmă")
        c.screen("Cu ce începeți?")
        nodes = ui.snapshot()
        check = ui.find(nodes, "CheckBox", title)
        ui.require(check and check["checked"] == "true" and ui.find(nodes, "ImageButton", desc + title),
                   "Selecția sau eticheta accesibilă nu corespunde titlului nou.")
        c.capture("M016-long")
        c.click("Adaugă o sarcină")
        c.screen("Sarcină nouă")
        c.dialog_button("Anulează")
        c.controls(f"Sarcini selectate · {len(rows)} din {len(rows)}")
        c.controls(title)
        c.note("cancel", unchanged=True)
    finally:
        ime.shell("settings", "put", "secure", ime.SETTING, previous)
        ui.require(ime.shell("settings", "get", "secure", ime.SETTING) == previous, "Setare IME nerestaurată.")
