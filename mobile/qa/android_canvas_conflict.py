"""M062 • survive a failed save and a second editor changing a draft while away."""
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID
import json


def exercise(driver, owner):
    c, qa, studio, local = driver.c, driver.qa, driver.studio, driver.local
    require, rotation, canvas = driver.require, driver.rotation, driver.canvas
    studio.step("M062 · editare fără conexiune, prima salvare neconfirmată")
    workspace_id = driver.wedding(owner)
    base = "/workspaces/" + str(UUID(workspace_id))
    site = "/invitation-site"

    def get(route):
        return qa.api._request(owner, base + route)

    def append(suffix, before):
        field = c.controls(driver.FIELD, editor=True)
        require(field.get("text") == before, "Alt nume de pornire.")
        rotation.tap(field)
        local.shell("input", "keyevent", "KEYCODE_MOVE_END")
        local.shell("input", "text", suffix)
        require(c.controls(driver.FIELD, editor=True).get("text") == before + suffix, "Editare nereținută.")

    first_name = c.TITLE + "A"
    append("A", c.TITLE)
    c.click("Gata")
    c.screen("Modificări nesalvate")
    c.controls(first_name)
    studio.readback(owner, workspace_id, 0)
    port, relay = rotation.DEVICE_PORT, f"tcp:{rotation.API[1]}"

    def connected():
        routes = local.adb("reverse", "--list").strip().splitlines()
        return len(routes) == 1 and routes[0].split()[-2:] == [port.encode(), relay.encode()] and relay != port

    require(connected(), "Conexiunea privată nu a fost identificată.")
    try:
        local.adb("reverse", "--remove", port)
        rotation.port_free()
        sleep(7)
        c.click("Salvează schița")
        c.controls("Fără conexiune")
        c.controls("Salvat pe telefon")
        rotation.port_free()
        studio.readback(owner, workspace_id, 0)
        canvas.capture("M062-offline")
    finally:
        if not connected():
            local.adb("reverse", "--no-rebind", port, relay)
        require(connected(), "Conexiunea privată nu a fost restabilită.")
        c.note("relay-restored")
    studio.step("M062 · repornire și salvare explicită după reconectare")
    studio.open_studio()
    c.screen("Schiță nesalvată")
    c.click("Continuă editarea")
    c.screen("Modificări nesalvate")
    c.controls(first_name)
    studio.readback(owner, workspace_id, 0)
    canvas.capture("M062-local")
    c.click("Salvează schița")
    c.screen("Schiță salvată")
    first = get(site)
    require(first["workspaceId"] == workspace_id and first["draft"]["versionNumber"] == 1
            and first["draft"]["document"]["sections"][0]["content"]["names"] == first_name
            and first["published"] is None, "Salvarea nu corespunde.")
    studio.step("M062 · altă editare în fundal, protejarea ambelor nume")
    canvas.tap_native(first_name, "TextView")
    append("Local", first_name)
    identity = rotation.activity()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 15
    while True:
        dump = local.shell("dumpsys", "activity", driver.login.roles.ENTRY)
        if b"Local Activity " + identity[1] + b" State:" in dump and b"mStopped=true" in dump:
            break
        require(monotonic() < deadline, "Editorul nu a trecut în fundal.")
        sleep(.3)
    require(get(site) == first, "Prima modificare a fost salvată în fundal.")
    remote = first_name + "Server"
    doc = json.loads(json.dumps(first["draft"]["document"]))
    doc["sections"][0]["content"]["names"] = remote
    body = dict(slug=first["slug"], accessPolicy="TOKEN_ONLY", availableLanguages=["ro"], defaultLanguage="ro",
                document=doc, settings=first["draft"]["settings"])
    req = Request(qa.api._BASE + base + site + "/draft", method="PUT", data=json.dumps(body).encode(),
                  headers={"Content-Type": "application/json", "If-Match": str(first["version"]),
                           "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(req, timeout=16) as response:
        require(response.status == 200 and json.load(response)["data"]["version"] == first["version"] + 1,
                "Modificarea concurentă nu a fost confirmată.")
    second = get(site)
    require(b"Status: ok" in local.shell("am", "start", "-W", *driver.login.roles.LAUNCH),
            "Revenirea din fundal a eșuat.")
    c.screen("Două versiuni")
    require(rotation.activity() == identity, "Instanță diferită.")
    c.controls("Ambele versiuni sunt păstrate.")
    canvas.capture("M062-conflict")
    for label, expected in (("Pe telefon", first_name + "Local"), ("Pe server", remote)):
        node, = [n for n in rotation.snapshot() if n.get("content-desc") == "Previzualizare · " + label]
        rotation.tap(node)
        c.screen("Previzualizare")
        c.controls(expected)
        canvas.capture("M062-" + label.split()[-1])
        c.back()
        c.screen("Două versiuni")
    c.click("Păstrează ambele")
    c.controls("PLANUL TĂU")
    studio.open_studio()
    c.screen("Două versiuni")
    canvas.capture("M062-reopened")
    versions = get(site + "/versions")["items"]
    require(second == get(site) and second["published"] is None and second["draft"]["document"] == doc
            and [v["versionNumber"] for v in versions] == [2,1]
            and versions[1]["document"] == first["draft"]["document"]
            and not get("/campaigns")["items"] and not get("/invitation-recipients")["items"],
            "Versiuni sau destinatari neașteptați.")
    c.note("verified", versions=2, published=False, local_and_remote=True)
    c.click("Renunță la copia locală")
    c.dialog_button("Șterge")
    c.screen("Schiță salvată")
    c.controls(remote)
    require(second == get(site), "Abandonul local a modificat serverul.")
    c.back()
    canvas.logout()
