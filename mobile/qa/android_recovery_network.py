"""Private Android API connection for M042. Never replace another binding."""
from contextlib import contextmanager
from time import monotonic, sleep

RETRY_INFO = "Detaliile evenimentului sunt salvate. Verifică conexiunea și încearcă din nou."


@contextmanager
def disconnected(c):
    host, port = c.rotation.API
    device = c.rotation.DEVICE_PORT
    relay = f"tcp:{port}"

    def bindings():
        return [line.split()[-2:] for line in c.local.adb("reverse", "--list").splitlines() if line.strip()]

    initial = [[device.encode(), relay.encode()]]
    c.require(host == "127.0.0.1" and device == "tcp:4000" and relay != device
              and c.qa.api._BASE == f"http://{host}:{port}/api/v1"
              and c.local.PKG == "ro.sarbato.mobile.localqa" and c.local.SERIAL == "emulator-5580"
              and bindings() == initial, "M042 — conexiune locală neconfirmată.")
    try:
        c.local.adb("reverse", "--remove", device)
        c.rotation.port_free()
        sleep(7)  # Wait for the reusable HTTP connection to close.
        yield
    finally:
        if not bindings():
            c.local.adb("reverse", "--no-rebind", device, relay)
        c.require(bindings() == initial, "M042 — conexiunea inițială nu a fost restabilită.")


def retry_result(c):
    deadline = monotonic() + 16
    while monotonic() < deadline:
        nodes = c.screen("Planul nu e gata")
        if RETRY_INFO in {" ".join(n.get("text", "").split()) for n in nodes}:
            c.note("offline-retry-feedback", updated=True)
            return nodes
        sleep(.25)
    raise c.rotation.Failure("M042 — reîncercarea nu a actualizat mesajul.")
