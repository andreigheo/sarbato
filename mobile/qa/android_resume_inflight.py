"""M023 · schimbare de orientare în timpul recitirii schiței, fără o nouă apăsare."""
from contextlib import contextmanager
import json
import select
import socket
from time import monotonic, sleep
from types import SimpleNamespace
from uuid import UUID

from android_event_identity_profiles import BASE
from android_profiles import _layout as ui


@contextmanager
def _relay(c, qa):
    host, port = c.rotation.API
    device = c.rotation.DEVICE_PORT
    ui.require(host == "127.0.0.1" and port != 4000 and device == "tcp:4000"
               and qa.api._BASE == f"http://{host}:{port}/api/v1" and qa.actions.rotation is c.rotation
               and c.local.SERIAL == ui.SERIAL and c.local.PKG == ui.PKG, "M023 — instanță privată diferită.")

    def routes():
        return [line.split()[-2:] for line in c.local.adb("reverse", "--list").splitlines() if line.strip()]

    original = [device.encode(), f"tcp:{port}".encode()]
    ui.require(routes() == [original], "M023 — conexiunea privată nu a fost identificată.")
    with socket.create_server((host, 0), backlog=4) as listener:
        listener.settimeout(12)
        ours = [device.encode(), f"tcp:{listener.getsockname()[1]}".encode()]
        try:
            c.local.adb("reverse", "--remove", device)
            c.local.adb("reverse", "--no-rebind", device, ours[1].decode())
            ui.require(routes() == [ours], "M023 — conexiune temporară neconfirmată.")
            sleep(7)  # Se închid conexiunile directe anterioare către serviciul privat.
            qa.actions.quiet(listener)
            yield listener
        finally:
            if routes() == [ours]:
                c.local.adb("reverse", "--remove", device)
            if not routes():
                c.local.adb("reverse", "--no-rebind", device, original[1].decode())
            ui.require(routes() == [original], "M023 — conexiunea inițială nu a revenit.")


def _turn(c, previous, size):
    # Schimbăm numai dimensiunile, fără alte recreări pentru densitate sau font.
    ui.shell("wm", "size", size)
    deadline = monotonic() + 6
    while monotonic() < deadline:
        sleep(.2)
        try:
            current = c.rotation.activity()
        except c.rotation.Failure:
            continue
        if current[1] != previous[1]:
            ui.require(current[0] == previous[0] and ui.display() == (size, *BASE[1:]),
                       "M023 — proces sau profil diferit după rotire.")
            c.note("recreated", size=size, sameProcess=True)
            return current
    raise AssertionError("M023 — schimbarea orientării nu a recreat activitatea.")


def _delay_first_read(c, qa, listener, path, saved):
    original = c.rotation.activity()
    c.click("Reia de la buget")
    client, peer = listener.accept()
    with client:
        reply = bytearray()

        class Held:
            def __init__(self):
                self.settimeout = client.settimeout
                self.makefile = client.makefile
                self.sendall = reply.extend

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

        started = monotonic()
        qa.actions.exchange(SimpleNamespace(accept=lambda: (Held(), peer)), "GET", path, 200)
        ui.require(json.loads(reply.partition(b"\r\n\r\n")[2])["data"] == saved,
                   "M023 — serviciul nu a răspuns cu schița inițială.")
        c.note("held", version=saved["version"], status=200)
        rotated = _turn(c, original, "1055x500")
        elapsed = monotonic() - started
        ui.require(elapsed < 11 and not select.select([client], [], [], 0)[0],
                   "M023 — prima conexiune nu a rămas activă până la rotire.")
        client.sendall(reply)
        c.note("released", afterRecreation=True, elapsedMs=round(elapsed * 1000))
    return rotated


def _verify_form(c, qa, listener, base, activity, landscape):
    # La prima deschidere M012 citește și moneda evenimentului. La revenire o are deja.
    bootstrap = base[1:] + "/bootstrap"
    reads = [("events", "workspaces"), ("account", "me"), ("access", bootstrap)]
    if landscape:
        reads.extend([("draft", base[1:] + "/onboarding"), ("currency", bootstrap)])
    for resource, path in reads:
        qa.actions.exchange(listener, "GET", path, 200)
        c.note("read", landscape=landscape, resource=resource, status=200)
    qa.actions.quiet(listener)
    nodes = c.screen("Pasul 3 din 4")
    field, = c.rotation.fields(nodes)
    ui.require(c.rotation.activity() == activity and field.get("enabled") == "true" and not field.get("text")
               and {"Nuntă", "Bugetul și stilul", "Buget estimat"} <= {n.get("text") for n in nodes}
               and any(n.get("content-desc") == "Monedă · RON" for n in nodes)
               and not any(n.get("checked") == "true" for n in nodes), "M023 — reluare greșită după rotire.")
    if landscape:
        ui.capture(c.target / "M023-inflight-landscape.png", 1055, 500)
    else:
        c.capture("M023-inflight-restored")
    qa.actions.quiet(listener)


def check_second(c, qa, base, saved):
    ui.require(ui.display() == BASE and base == "/workspaces/" + str(UUID(saved["workspaceId"]))
               and saved["status"] == "draft" and saved["currentStep"] == 5
               and all(saved[k].get("confirmed") is True for k in ("couple", "dateEvents", "location", "guests"))
               and not saved["budget"] and not saved["style"], "M023 — profil sau schiță inițială diferită.")
    c.step("M023 · rotire în timpul reluării bugetului")
    restored = False
    try:
        with _relay(c, qa) as listener:
            rotated = _delay_first_read(c, qa, listener, base[1:] + "/onboarding", saved)
            _verify_form(c, qa, listener, base, rotated, True)
            portrait = _turn(c, rotated, BASE[0])
            restored = True
            _verify_form(c, qa, listener, base, portrait, False)
    finally:
        if not restored:
            ui.shell("wm", "size", BASE[0])
            sleep(2)
        ui.require(ui.display() == BASE, "M023 — profilul inițial nu a revenit.")
    c.note("resume", actual=3, clicks=1, writes=0, restored=True)
