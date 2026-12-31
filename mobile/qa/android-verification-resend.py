#!/usr/bin/env python3
"""M006 localQa. Retrimitere offline, apoi NestJS și Mailpit locale, cu pauza reală de 60 s."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import select
import signal
import socket
import subprocess
import sys
import threading
from time import monotonic, sleep
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_profiles import _load

rotation, intents, ime = _load("rotation"), _load("intents"), _load("ime")
local, require = rotation.local, rotation.require
SUCCESS = "Dacă adresa este eligibilă, vei primi un cod nou."
# Link verification still uses the generic network message.
OFFLINE = "Verifică internetul și încearcă din nou."
RESEND_OFFLINE = "Nu am putut confirma retrimiterea. Verifică mesajele înainte de a cere alt cod."
RESENDING = "Se retrimite…"
# Only android-invalid-code.py's baseline on the previous APK uses INVALID.
INVALID = "Codul nu este valid sau a expirat. Verifică mesajul ori cere un cod nou."
INVALID_CODE = "Codul nu este valid. Verifică cele 6 cifre."
RETRY = "Încearcă din nou"


def start(account):
    require(not account.delivery_ids(), "Există deja emailuri pentru contul sintetic.")
    result = account.shell("am", "start", "-S", "-W", "-n",
                           account.PKG + "/ro.sarbato.mobile.LaunchActivity")
    require(b"Status: ok" in result, "Lansarea localQa a eșuat.")
    sleep(2)
    account.fill_registration()


def inline(account, message):
    _, nodes = intents.wait_for(account, "TextView", message, timeout=25)
    require(any(n.get("text") == message for n in nodes), "Mesaj inline incorect.")
    # The caller also checks M006 in these same nodes, excluding a standalone dialog.
    return nodes


def offline():
    account = intents.new_identity()
    rotation.port_free()
    start(account)
    rotation.port_free()
    account.expect("Creează contul", True)
    account.expect("Am primit codul", True)
    _, button, seconds = account.verification(account.expect(account.VERIFY_TITLE))
    require(seconds == 0, "Rezultatul incert a pornit pauza de retrimitere.")
    rotation.port_free()
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        nodes = offline_resend(listener, account, button, "", set())
        field, _, _ = account.verification(nodes)
        # This identity was never registered. Only send a resend request, not the digits.
        digits = "135790"
        account.type_at(*intents.center(field), digits)
        _, nodes = intents.wait_for(account, "Button", account.VERIFY_CONFIRM)
        field, button, seconds = account.verification(nodes)
        require(field.get("text") == digits and not seconds
                and all(n.get("text") != RESEND_OFFLINE for n in nodes),
                "M007 nu s-a activat corect după editare.")
        offline_resend(listener, account, button, digits, set())
    print("PASS M006/M007 — retrimitere întreruptă, mesaj incert, fără timer sau email.", flush=True)


def countdown(nodes, *, started=None, deadline=None):
    _, _, seconds = local.verification(nodes)
    now = monotonic()
    require(0 < seconds <= 60, "Pauza de retrimitere lipsește.")
    # Compare every sample to the first deadline. The UI rounds up and
    # refreshes once per second. Two reads may fall in the same tick.
    if deadline is None:
        deadline = now + seconds
        require(deadline >= started + 59, "Pauza inițială este prea scurtă.")
    else:
        require(abs(now + seconds - deadline) <= 2.5,
                "Termenul de retrimitere s-a schimbat după revenire sau recreare.")
    print(f"PASS M006 — retrimitere inactivă, {seconds} s rămase.", flush=True)
    return deadline


def registration_deadline():
    # Start timing at the actual tap. A slow UI dump or a previous 429 and
    # its 61 s wait must not count towards this account's first cooldown.
    for attempt in range(2):
        button, nodes = intents.wait_for(local, "Button", "Creează contul")
        require(any(n.get("class") == "android.widget.Button" and n.get("text") == intents.DEFAULT
                    for n in nodes)
                and any(n.get("text") == local.EMAIL for n in rotation.fields(nodes))
                and any(n.get("class") == "android.widget.CheckBox" and n.get("checked") == "true"
                        for n in nodes), "Formularul sintetic nu corespunde.")
        started = monotonic()
        local.tap(*intents.center(button))
        try:
            _, dialog = intents.wait_for(local, "TextView", local.VERIFY_TITLE, timeout=25)
            return countdown(dialog, started=started)
        except intents.Limited:
            if attempt:
                raise
            local.expect("Am înțeles", True)
            sleep(61)


def await_resend(deadline):
    sleep(max(0, deadline - monotonic()))
    while True:
        _, button, seconds = local.verification(rotation.snapshot())
        if not seconds:
            return button
        require(monotonic() < deadline + 2.5, "Retrimiterea nu s-a reactivat la expirare.")
        sleep(.25)


def double_resend(button, initial_ids):
    # NestJS can return 202 twice and issue only one email. Count the HTTP
    # requests as well. Hold the real response just until both taps reach
    # Android, so the inline message cannot move the second tap onto "Schimbă".
    x, y = intents.center(button)
    ready, release, done = threading.Event(), threading.Event(), threading.Event()
    with socket.create_server(("127.0.0.1", 0), backlog=1) as listener, \
            ThreadPoolExecutor(max_workers=1) as pool, rotation.reverse(listener.getsockname()[1]):
        worker = pool.submit(rotation.relay, listener, ready, release, done, resend=True)
        try:
            local.shell(f"input tap {x} {y}; input tap {x} {y}")
            require(ready.wait(12), "Niciun răspuns NestJS la retrimitere.")
            started = monotonic()
            release.set()
            deadline = countdown(inline(local, SUCCESS), started=started)
            code = local.verify_mail(exclude=initial_ids)
        finally:
            release.set()
            done.set()
        require(worker.result() == 1 and not select.select([listener], [], [], 0)[0],
                "Dublul tap nu a produs exact un POST de retrimitere.")
    return deadline, code


def forward_json(source, destination):
    # SarbatoApi uses fixed-length streaming and NestJS sends a JSON problem
    # with Content-Length. Forward bytes unchanged, never print the transcript.
    with source.makefile("rb") as stream:
        header = bytearray()
        while not header.endswith(b"\r\n\r\n"):
            line = stream.readline(32769)
            require(line and len(header) + len(line) <= 32768, "Antet local incomplet sau prea mare.")
            header.extend(line)
        size = re.search(rb"(?im)^content-length:\s*(\d+)\r?$", header)
        require(size and 0 < int(size[1]) <= 16384, "Lungime JSON locală neașteptată.")
        data = stream.read(int(size[1]))
        require(len(data) == int(size[1]), "Corp JSON incomplet.")
        destination.sendall(header)
        destination.sendall(data)
        return header, json.loads(data)


def exchange(listener, path, expected, status):
    """Validate a single Android request in RAM before forwarding to local NestJS."""
    listener.settimeout(12)
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        request, payload = forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(request.startswith(f"POST /api/v1/auth/{path} HTTP/".encode("ascii"))
                and b"\r\ncookie:" not in request.lower() and payload == expected,
                "Rută, sesiune sau date neașteptate la verificare.")
        # NestJS must not advertise reuse of a socket closed after one exchange.
        header = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", request)
        with socket.create_connection(rotation.API, timeout=3) as api:
            api.settimeout(12)
            api.sendall(header[:-2] + b"Connection: close\r\n\r\n" + raw[len(request):])
            del raw, payload
            response, result = forward_json(api, client)
        require(response.split(b" ", 2)[1] == str(status).encode("ascii")
                and b"\r\nset-cookie:" not in response.lower(), "Status sau cookie neașteptat.")
        return result


def rejected_exchange(listener, old):
    problem = exchange(listener, "email-verifications", {"email": local.EMAIL, "code": old}, 400)
    require(problem.get("code") == "TOKEN_INVALID", "Se aștepta HTTP 400 TOKEN_INVALID.")


def no_saved_session():
    # SessionStore.exists() checks the key in access.xml. No preference value
    # leaves the device. Distinguish an absent key from a failed read.
    check = b"""file=shared_prefs/access.xml
if [ ! -e "$file" ]; then exit 0; fi
grep -Eq 'name="session(Id)?"' "$file"
[ "$?" = 1 ]
"""
    result = subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T", "run-as", local.PKG, "sh"],
                            input=check, timeout=8, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    require(result.returncode == 0, "Sesiune salvată sau verificarea localQa indisponibilă.")


def quiet(listener):
    require(not select.select([listener], [], [], .6)[0], "Conexiune API suplimentară sau automată.")


def pending_resend(account, code, invalid):
    # The request is already on the wire and the client has not received a byte.
    # Back must reach the dialog, not the IME. Inspect the still-open dialog.
    ime.ime(False)
    account.shell("input", "keyevent", "KEYCODE_BACK")
    nodes = rotation.snapshot()
    fields = rotation.fields(nodes)
    texts = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"]
    require(len(fields) == 1 and fields[0].get("content-desc") == account.VERIFY_CODE
            and fields[0].get("text") == code and fields[0].get("enabled") == "false"
            and account.VERIFY_TITLE in texts and (INVALID_CODE in texts) == invalid
            and RESEND_OFFLINE not in texts, "Editor sau stare incorectă la retrimitere după Înapoi.")
    expected = {"Înapoi", RESENDING, RETRY if invalid else account.VERIFY_CONFIRM}
    if not code or invalid:
        expected.update(("Deschide emailul", account.VERIFY_CHANGE))
    controls = [n for n in nodes if n.get("class") in ("android.widget.ImageButton", "android.widget.Button")]
    labels = [n.get("text") or n.get("content-desc") for n in controls]
    require(len(controls) == len(expected) and set(labels) == expected
            and all(n.get("enabled") == "false" for n in controls),
            "Lipsește „Se retrimite…” sau comenzile nu sunt toate inactive, inclusiv Înapoi.")


def offline_resend(listener, account, button, code, ids, *, invalid=False):
    """Observe exactly one request, with no upstream and no simulated HTTP response."""
    quiet(listener)
    require(account.delivery_ids() == ids, "Email neașteptat înainte de încercarea offline.")
    started = monotonic()
    rotation.tap(button)
    listener.settimeout(5)
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        request, payload = forward_json(client, SimpleNamespace(sendall=lambda _: None))
        require(request.startswith(b"POST /api/v1/auth/email-verification-requests HTTP/")
                and b"\r\ncookie:" not in request.lower() and payload == {"email": account.EMAIL},
                "Cerere neașteptată la retrimiterea offline.")
        pending_resend(account, code, invalid)
        require(monotonic() - started < 11.5, "Verificarea a depășit fereastra de retrimitere.")
    # Closing the connection above is the only fault. Verify both notices on M037.
    nodes = inline(account, RESEND_OFFLINE)
    if invalid:
        field, _, _, seconds = invalid_controls(nodes, code)
    else:
        field, _, seconds = account.verification(nodes)
        require(rotation.label(nodes, account.VERIFY_CONFIRM).get("enabled") == str(len(code) == 6).lower()
                and all(n.get("text") not in (INVALID_CODE, RETRY) for n in nodes),
                "Confirmarea nu a revenit la starea anterioară.")
    require(not seconds and field.get("text") == code
            and all(n.get("text") not in (SUCCESS, RESENDING, OFFLINE) for n in nodes),
            "Retrimiterea offline a schimbat codul, mesajul sau pauza.")
    no_saved_session()
    quiet(listener)
    require(account.delivery_ids() == ids, "Retrimiterea offline a produs un email.")
    return nodes


def invalid_controls(nodes, code):
    # M037 has a different action and also allows changing the address. The
    # generic M006/M007 local.verification() deliberately rejects this state.
    texts = [n.get("text", "") for n in nodes if n.get("class") == "android.widget.TextView"]
    require(local.VERIFY_TITLE in texts and texts.count(INVALID_CODE) == 1
            and INVALID not in texts and any(local.EMAIL in t and "Introdu codul primit la" in t
                                              for t in texts), "Mesaj sau adresă incorectă în M037.")
    fields = rotation.fields(nodes)
    require(len(fields) == 1 and fields[0].get("content-desc") == local.VERIFY_CODE
            and fields[0].get("enabled") == "true" and fields[0].get("text") == code,
            "Editorul nu păstrează codul respins.")
    buttons = [n for n in nodes if n.get("class") == "android.widget.Button"]
    retry = [n for n in buttons if n.get("text") == RETRY]
    require(len(retry) == 1 and retry[0].get("enabled") == retry[0].get("clickable") == "true"
            and all(n.get("text") != local.VERIFY_CONFIRM for n in buttons),
            "Acțiunea de reîncercare lipsește sau este ambiguă.")
    require(any(n.get("text") == local.VERIFY_CHANGE and n.get("enabled") == "true" for n in buttons),
            "Schimbarea adresei nu este disponibilă în M037.")
    resend = [(n, int(m[1]) if m else 0) for n in buttons
              if (m := re.fullmatch(r"Retrimite în ([1-9][0-9]?) s", n.get("text", "")))
              or n.get("text") == local.VERIFY_RESEND]
    require(len(resend) == 1, "Retrimitere absentă sau ambiguă în M037.")
    button, seconds = resend[0]
    require(seconds <= 60 and button.get("enabled") == ("false" if seconds else "true"),
            "Pauză de retrimitere incorectă după refuz.")
    return fields[0], retry[0], button, seconds


def reject(listener, button, code):
    quiet(listener)
    local.tap(*intents.center(button))
    rejected_exchange(listener, code)
    controls = invalid_controls(inline(local, INVALID_CODE), code)
    ime.ime(False)
    field = controls[0]
    x, y, right, bottom = ime.bounds(field.attrib)
    # UIAutomator exposes focus, not the editor's selection range. Prove the
    # later selectAll by replacing all six digits with just one keystroke.
    require(field.get("focused") == "false" and 0 <= x < right <= 500 and 0 <= y < bottom <= 1025,
            "Codul respins a păstrat focusul sau este în afara ecranului.")
    no_saved_session()
    quiet(listener)
    print("PASS M037 — HTTP 400 TOKEN_INVALID, eroare inline, Încearcă din nou, fără sesiune.", flush=True)
    return controls


def rejected_code(listener, nodes, old):
    entry, _, _ = local.verification(nodes)
    require(not entry.get("text"), "Editorul codului nu este gol.")
    local.type_at(*intents.center(entry), old)
    button, filled = intents.wait_for(local, "Button", local.VERIFY_CONFIRM)
    require(local.verification(filled)[0].get("text") == old, "Codul inițial nu a fost introdus.")
    return reject(listener, button, old)


def editing(nodes, expected, *, awaiting_edit=False):
    field, _, _ = local.verification(nodes)
    button = rotation.label(nodes, local.VERIFY_CONFIRM)
    enabled = len(expected) == 6 and not awaiting_edit
    require(field.get("focused") == "true" and field.get("text") == expected,
            "Selecția automată sau înlocuirea codului a eșuat.")
    require(all(n.get("text") not in (INVALID, INVALID_CODE, RETRY) for n in nodes)
            and button.get("class") == "android.widget.Button"
            and button.get("enabled") == str(enabled).lower()
            and (not enabled or button.get("clickable") == "true"),
            "Eroarea sau starea confirmării nu s-a actualizat la corectare.")
    return button


def select_rejected(listener, control, old, *, retry=False, keyboard=False):
    local.tap(*intents.center(control))
    if keyboard:
        ime.wait_for_ime(1025)
        require("com.google.android.inputmethod.latin/" in ime.ime(True), "Gboard nu este activ.")
    nodes = rotation.snapshot()
    if retry:
        # Six selected but rejected digits cannot be submitted unchanged.
        editing(nodes, old, awaiting_edit=True)
    else:
        # With Gboard open, the title and lower actions can be outside the viewport.
        fields = rotation.fields(nodes)
        require(len(fields) == 1 and fields[0].get("focused") == "true"
                and fields[0].get("text") == old and fields[0].get("content-desc") == local.VERIFY_CODE
                and any(n.get("class") == "android.widget.TextView" and n.get("text") == INVALID_CODE
                        for n in nodes) and not any(n.get("text") == local.VERIFY_CONFIRM for n in nodes),
                "Atingerea editorului nu a păstrat M037 până la prima cifră.")
    quiet(listener)


def replace_selection(listener, code):
    # The caller taps the rejected field or Retry. No DEL or manual Select All.
    # The very first digit must replace all six before the remaining five.
    require(re.fullmatch(r"[0-9]{6}", code), "Format de cod incorect.")
    sleep(.4)
    for digits, expected in ((code[:1], code[:1]), (code[1:], code)):
        subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T", "sh"],
                       input=f"input text {digits}\n".encode("ascii"), check=True, timeout=10,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        button = editing(rotation.snapshot(), expected)
        quiet(listener)
    return button


def confirm(listener, button, code):
    quiet(listener)
    local.tap(*intents.center(button))
    result = exchange(listener, "email-verifications", {"email": local.EMAIL, "code": code}, 200)
    require(result["data"]["verified"] is True, "Confirmarea nu a fost acceptată.")
    intents.wait_for(local, "TextView", "Bine ai revenit", timeout=25)
    _, nodes = intents.wait_for(local, "TextView", local.CONFIRMED, timeout=25)
    local.confirmed_form(nodes)
    no_saved_session()
    quiet(listener)


def real():
    no_saved_session()
    with rotation.reverse(rotation.API[1]):
        start(local)
        deadline = registration_deadline()
        old = local.verify_mail()
        initial_ids = local.delivery_ids()
        require(len(initial_ids) == 1, "Înregistrarea nu a produs exact un email.")
        nodes = intents.reopen_confirmation(local, intents.DEFAULT)
        countdown(nodes, deadline=deadline)
        button = await_resend(deadline)
        require(local.delivery_ids() == initial_ids, "Retrimitere automată la expirarea pauzei.")

    deadline, code = double_resend(button, initial_ids)
    require(old != code, "Coduri identice în cele două mesaje. Revocarea nu poate fi demonstrată.")
    with rotation.reverse(rotation.API[1]):
        nodes = intents.reopen_confirmation(local, intents.DEFAULT)
        countdown(nodes, deadline=deadline)
        pid, instance = rotation.activity()
        local.shell("cmd", "uimode", "night", "yes")
        sleep(1.2)
        nodes = rotation.await_screen(local.VERIFY_TITLE)
        countdown(nodes, deadline=deadline)
        new_pid, new_instance = rotation.activity()
        require(new_pid == pid and new_instance != instance, "EntryActivity nu a fost recreată.")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        field, _, _, _ = rejected_code(listener, nodes, old)
        select_rejected(listener, field, old)
        button = replace_selection(listener, code)
        confirm(listener, button, code)
        final_ids = local.delivery_ids()
        require(initial_ids < final_ids and len(final_ids) == 2,
                "Se așteptau mesajul inițial și exact un mesaj nou.")
    print("PASS M006 — dublu tap, un POST, un email nou, timer păstrat, selecție automată și corectare → conectare.",
          flush=True)


def run():
    require(not os.getenv("ADB_TRACE") and rotation.API == ("127.0.0.1", 4000)
            and local.PKG == "ro.sarbato.mobile.localqa", "Este necesar localQa fără ADB_TRACE.")
    rotation.preflight()
    require(float(local.shell("settings", "get", "system", "font_scale")) == 1,
            "Este necesar font 100%.")
    try:
        offline()
        local.shell("am", "force-stop", local.PKG)
        real()
    finally:
        try:
            local.shell("am", "force-stop", local.PKG)
        finally:
            local.shell("cmd", "uimode", "night", "no")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M006 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M006 — test întrerupt sau infrastructură locală indisponibilă.")
