"""M016 · suspend only this emulator's private route and verify unsaved choices."""
from android_profiles import _layout as ui
from android_generation_profiles import tap


def exercise(c, rotation, unchecked):
    c.step("M016 · selecție locală fără conexiune")
    tap(c.controls(unchecked).attrib)
    ui.require(c.controls(unchecked).get("checked") == "false", "Debifare nereușită.")
    c.capture("M016-before-offline")
    resume_offline(c, rotation, "M016")
    c.screen("Cu ce începeți?")
    ui.require(c.controls(unchecked).get("checked") == "false", "Selecție pierdută după reconectare.")
    c.capture("M016-retry")
    c.note("restored", private=True, selection=True)


def resume_offline(c, rotation, frame):
    port, relay = rotation.DEVICE_PORT, f"tcp:{rotation.API[1]}"

    def dedicated():
        routes = c.local.adb("reverse", "--list").strip().splitlines()
        return len(routes) == 1 and routes[0].split()[-2:] == [port.encode(), relay.encode()] and relay != port

    ui.require(dedicated(), "Conexiune privată neidentificată.")
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    c.sleep(2)
    try:
        c.local.adb("reverse", "--remove", port)
        rotation.port_free()
        c.sleep(7)
        c.local.shell("am", "start", "-W", *c.login.roles.LAUNCH)
        retry, nodes = c.intents.wait_for(c.local, "Button", "Încearcă din nou", timeout=22)
        allowed = {"", "Nu ai conexiune", "Verifică internetul și încearcă din nou.", "Încearcă din nou"}
        ui.require({n.get("text", "").strip() for n in nodes} <= allowed
                   and all(n.get("content-desc", "") in ("", "Sarbato") for n in nodes)
                   and not c.rotation.fields(nodes), "Date vizibile înainte de verificarea accesului.")
        c.capture(frame + "-offline-protected")
    finally:
        if not dedicated():
            c.local.adb("reverse", "--no-rebind", port, relay)
        ui.require(dedicated(), "Conexiune nerestaurată.")
    c.rotation.tap(retry)
