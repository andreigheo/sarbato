"""M003 localQa: recreate EntryActivity and press Back during one real registration."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import sys
import threading
import time
from xml.etree import ElementTree

sys.dont_write_bytecode = True
spec = spec_from_file_location("local", Path(__file__).with_name("android-local.py"))
local = module_from_spec(spec)
spec.loader.exec_module(local)
adb, shell = local.adb, local.shell
API = ("127.0.0.1", 4000)
DEVICE_PORT = "tcp:4000"
STARTED = time.monotonic()


def stage(name):
    # Only fixed milestones, elapsed time and exception classes may reach the log.
    print(f"M003 +{time.monotonic() - STARTED:.3f}s {name}", flush=True)


def report_worker_failure(worker):
    error = worker.exception()
    if error is not None:
        stage(f"worker_failed {type(error).__name__}")


class Failure(Exception):
    pass


def require(ok, message):
    if not ok:
        raise Failure(message)


def port_free():
    require(b"tcp:4000" not in adb("reverse", "--list").split(),
            "Există deja o mapare pentru portul 4000.")


@contextmanager
def reverse(port):
    port_free()
    adb("reverse", "--no-rebind", DEVICE_PORT, f"tcp:{port}")
    try:
        yield
    finally:
        adb("reverse", "--remove", DEVICE_PORT)
        port_free()


_verified_height = 1055

def preflight(height=1055, *, logout_only=False):
    global _verified_height
    require(height in (1050,1052,1054, 1055, 1056, 1057, 1058, 1281), "Profil de referință necunoscut.")
    require(adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD greșit.")
    require(b"package:" in shell("pm", "path", local.PKG), "Lipsește localQa.")
    for key, value in (("size", f"500x{height}".encode()), ("density", b"200")):
        require(shell("wm", key).split()[-1:] == [value], f"Este necesar 500×{height} la 200 dpi.")
    require(float(shell("settings", "get", "global", "animator_duration_scale")) == 0,
            "Animatorul trebuie oprit.")
    require(shell("cmd", "uimode", "night").split()[-1:] == [b"no"], "Este necesar night no.")
    require(shell("settings", "get", "secure", "show_ime_with_hard_keyboard").strip() == b"0",
            "Folosește tastatura fizică fără tastatură virtuală.")
    port_free()
    if not logout_only:
        local.mail("info")
    with socket.create_connection(API, timeout=2):
        pass
    _verified_height = height


def snapshot():
    # Keep even temporary XML off the device filesystem. Include disabled controls.
    xml = adb("exec-out", "uiautomator dump /dev/stdout | cat")
    start, end = xml.find(b"<hierarchy"), xml.find(b"</hierarchy>")
    require(0 <= start < end, "Arbore Android indisponibil.")
    root = ElementTree.fromstring(xml[start:end + len(b"</hierarchy>")])
    nodes = [n for n in root.iter("node") if n.get("package") == local.PKG]
    require(not any("nu am putut confirma rezultatul" in n.get("text", "").casefold()
                    or n.get("text", "").casefold() == "am primit codul" for n in nodes),
            "Aplicația a afișat rezultatul incert.")
    return nodes


def label(nodes, text):
    for node in nodes:
        if node.get("text", "").casefold() == text.casefold():
            return node
    raise Failure("Lipsește controlul așteptat — " + text)


def await_screen(text):
    for _ in range(3):
        nodes = snapshot()
        if any(n.get("text", "").casefold() == text.casefold() for n in nodes):
            return nodes
    raise Failure("Nu s-a afișat ecranul — " + text)


def tap(node):
    require(node.get("enabled") == "true", "Control dezactivat.")
    x, y, r, b = map(int, re.findall(r"-?\d+", node.get("bounds")))
    require(0 <= x < r <= 500 and 0 <= y < b <= _verified_height, "Control în afara ecranului.")
    local.tap((x + r) // 2, (y + b) // 2)


def enter(node, value):
    # Only generated alphanumeric values / example.test addresses. No secrets in argv.
    require(re.fullmatch(r"[a-zA-Z0-9.@]+", value), "Date de test invalide.")
    tap(node)
    time.sleep(.2)
    subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T", "sh"],
                   input=f"input text {value}\n".encode(), timeout=5, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def fields(nodes):
    return [n for n in nodes if n.get("class") == "android.widget.EditText"]


def activity():
    # The task / ActivityRecord token survives recreation. The Java instance does not.
    component = local.PKG + "/ro.sarbato.mobile.EntryActivity"
    dump = shell("dumpsys", "activity", component)
    instance = re.search(rb"Local Activity ([0-9a-fA-F]+) State:", dump)
    pid = re.search(rb"\bpid=(\d+)", dump)
    require(instance and pid and b"mResumed=true" in dump, "EntryActivity nu este activă.")
    return pid[1], instance[1]


def pending():
    nodes = snapshot()
    button = label(nodes, "Se creează contul…")
    inputs = fields(nodes)
    require(button.get("enabled") == "false" and len(inputs) == 5
            and all(n.get("enabled") == "false" for n in inputs)
            and inputs[2].get("text") == local.EMAIL
            and all(not n.get("text") for n in inputs[3:]),
            "Formularul nu a rămas blocat în așteptarea rezultatului.")


def relay(listener, ready, release, done, *, resend=False):
    # One TCP stream, no HTTP rewriting. Count the request marker across read boundaries.
    marker = (b"POST /api/v1/auth/email-verification-requests HTTP/" if resend
              else b"POST /api/v1/auth/registrations HTTP/")
    tail = b""
    posts = 0
    listener.settimeout(8)
    stage("accept_started")
    client, _ = listener.accept()
    stage("client_accepted")
    with client, socket.create_connection(API, timeout=3) as server:
        stage("upstream_connected")
        client.settimeout(12)
        server.settimeout(12)
        while not done.is_set():
            readable, _, _ = select.select([client, server], [], [], .2)
            for source in readable:
                data = source.recv(16384)
                if not data:
                    stage("client_eof" if source is client else "upstream_eof")
                    return posts
                if source is client:
                    packet = tail + data
                    seen = packet.count(marker)
                    if seen:
                        stage("resend_post_seen" if resend else "registration_post_seen")
                    posts += seen
                    # Keep only a potential prefix, never a slice of the submitted form.
                    tail = next((marker[:i] for i in range(len(marker) - 1, 0, -1)
                                 if packet.endswith(marker[:i])), b"")
                    server.sendall(data)
                    del packet
                else:
                    released = True
                    first = not ready.is_set()
                    if first:
                        stage("first_response_received")
                        ready.set()
                        released = release.wait(8)
                        if not released:
                            stage("response_hold_timeout")
                    client.sendall(data)
                    if first:
                        stage("response_released")
                    require(released, "S-au depășit cele 8 s de așteptare.")
                del data
    return posts


def register(button):
    pid, before = activity()
    ready, release, done = threading.Event(), threading.Event(), threading.Event()
    with socket.create_server(("127.0.0.1", 0), backlog=1) as listener, \
            ThreadPoolExecutor(max_workers=1) as pool, reverse(listener.getsockname()[1]):
        stage("reverse_installed")
        worker = pool.submit(relay, listener, ready, release, done)
        # Report even if a UI assertion exits register() before worker.result().
        worker.add_done_callback(report_worker_failure)
        try:
            stage("submit_tap")
            tap(button)
            if not ready.wait(10):
                if worker.done():
                    if worker.exception() is not None:
                        raise Failure("Releul a eșuat înainte de primul răspuns. Vezi worker_failed.")
                    raise Failure("Conexiunea s-a închis înainte de primul răspuns.")
                raise Failure("Releul nu a primit date de răspuns în 10 s.")
            shell("cmd", "uimode", "night", "yes")
            stage("theme_changed")
            pending()
            stage("pending_checked")
            current_pid, after = activity()
            require(current_pid == pid and after != before,
                    "EntryActivity nu a fost recreată în același proces.")
            stage("activity_recreated")
            require(b"mInputShown=true" not in shell("dumpsys", "input_method"),
                    "Tastatura ar intercepta acțiunea Înapoi.")
            shell("input", "keyevent", "KEYCODE_BACK")
            stage("back_sent")
            pending()
            stage("back_checked")
            release.set()
            nodes = await_screen(local.VERIFY_TITLE)
            local.verification(nodes)
            stage("confirmation_dialog_checked")
        finally:
            release.set()
            done.set()
        # A concurrent retry would be queued on the listener even if the first socket closed.
        require(worker.result() == 1 and not select.select([listener], [], [], 0)[0],
                "Nu s-a observat exact un POST de înregistrare.")
    return nodes


def run():
    preflight()
    shell("am", "start", "-S", "-W", "-n", local.PKG + "/ro.sarbato.mobile.LaunchActivity")
    time.sleep(2)
    tap(label(snapshot(), "Creează un cont"))
    nodes = snapshot()
    inputs = fields(nodes)
    require(len(inputs) == 5 and all(not n.get("text") for n in inputs), "Formular inițial invalid.")
    consent = next(n for n in nodes if n.get("class") == "android.widget.CheckBox")
    require(consent.get("checked") == "false", "Acord deja bifat.")
    for node, value in zip(inputs[:4], ("Test", "Mobil", local.EMAIL, local.PASSWORD)):
        enter(node, value)
    # M005 expands under the password until confirmation matches.
    enter(fields(snapshot())[4], local.PASSWORD)
    tap(consent)
    try:
        filled = snapshot()
        controls = fields(filled)
        require([n.get("text") for n in controls[:3]] == ["Test", "Mobil", local.EMAIL],
                "Datele de identificare nu au fost introduse complet.")
        require(len(controls) == 5 and all(n.get("password") == "true" and
                len(n.get("text", "")) == len(local.PASSWORD) for n in controls[3:]),
                "Parola sau confirmarea nu au fost completate corect.")
        require(any(n.get("class") == "android.widget.CheckBox" and
                    n.get("checked") == "true" for n in filled), "Acord nebifat.")
        stage("form_validated")
        dialog = register(label(filled, "Creează contul"))
        print("PASS M003 recreată, în așteptare înainte și după Înapoi, un singur POST, rezultat primit.")
        # The independent verification POST goes directly to NestJS, without a relay.
        with reverse(API[1]):
            local.confirm_email(dialog, local.verify_mail())
            await_screen("Bine ai revenit")
        require(local.delivery_count() == 1,
                "Număr incorect de emailuri de confirmare.")
    finally:
        shell("cmd", "uimode", "night", "no")
    print("PASS un email în Mailpit, adresă confirmată, conectare afișată.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Failure, local.VerificationError) as error:
        sys.exit(str(error))
    except (Exception, KeyboardInterrupt):
        # Never echo command arguments, UI data, mail, response bodies or tracebacks.
        sys.exit("M003 întrerupt sau infrastructură locală indisponibilă.")
