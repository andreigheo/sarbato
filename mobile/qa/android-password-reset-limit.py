#!/usr/bin/env python3
"""M034 localQa — 429 real, Enter și două ferestre cu același termen Retry-After."""
from contextlib import closing
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import select
import shlex
import signal
import socket
import sys
from time import monotonic, sleep
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("reset", Path(__file__).with_name("android-password-reset-api.py"))
reset = module_from_spec(spec)
spec.loader.exec_module(reset)
rotation, qa, require = reset.rotation, reset.qa, reset.require
PATH = "/api/v1/auth/password-resets"
TIMER = re.compile(r"Reîncearcă în ([1-9]|[1-5][0-9]|60) s")
NOTICE = reset.intents.LIMIT
# VIEW poate apărea în istoricul Android. Folosim numai marcajul public din proba M034.
MARKER = "M034_" + "aZ9-" * 9 + "QA"
URL = "http://127.0.0.1:3000/reset-password?token=" + MARKER
VIEW = ("-a", "android.intent.action.VIEW", "-c", "android.intent.category.BROWSABLE",
        "-p", reset.share.PKG, "--activity-exclude-from-recents", "-d", shlex.quote(URL))
MISMATCH = "Parolele nu coincid."
stage = "precondiții localQa"


def warm_up():
    host, port = rotation.API
    require(host == "127.0.0.1" and port != 4000 and reset.api._BASE == f"http://{host}:{port}/api/v1",
            "Instanța privată nu a fost confirmată.")
    for remaining in range(4, -1, -1):
        body = {"token": secrets.token_urlsafe(32), "password": "Qa9" + secrets.token_hex(8)}
        with closing(HTTPConnection(host, port, timeout=5)) as api:
            api.request("POST", PATH, json.dumps(body).encode("ascii"),
                        {"Content-Type": "application/json", "Connection": "close"})
            with api.getresponse() as response:
                problem = json.load(response)
                require(response.status == problem.get("status") == 400 and problem.get("code") == "TOKEN_INVALID"
                        and response.getheader("Set-Cookie") is None, "Refuzul tokenului sintetic nu s-a confirmat.")
                require(response.getheader("X-RateLimit-Limit") == "5"
                        and response.getheader("X-RateLimit-Remaining") == str(remaining)
                        and 0 < int(response.getheader("X-RateLimit-Reset")) <= 60,
                        "Cota izolată nu corespunde celor cinci cereri pe minut.")


def limited_post(listener, button, token, password):
    qa.quiet(listener)
    rotation.tap(button)
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        header, payload = qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(header.startswith(f"POST {PATH} HTTP/".encode("ascii"))
                and not re.search(rb"(?im)^(cookie|authorization):", header)
                and payload == {"token": token, "password": password}, "POST Android incorect.")
        request = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
        with socket.create_connection(rotation.API, timeout=5) as api:
            api.sendall(request[:-2] + b"Connection: close\r\n\r\n" + raw[len(header):])
            del raw, payload
            # Transmiterea este integrală. Cronometrăm răspunsul real livrat Android.
            response, problem = qa.forward_json(api, client)
            received = monotonic()
    values = re.findall(rb"(?im)^retry-after:[ \t]*(\d+)[ \t]*\r?$", response)
    require(response.split(b" ", 2)[1] == b"429" and problem.get("status") == 429
            and problem.get("code") == "RATE_LIMITED" and b"\r\nset-cookie:" not in response.lower()
            and len(values) == 1 and 0 < int(values[0]) <= 60, "429 sau Retry-After incorect.")
    seconds = int(values[0])
    return seconds, received + seconds


def observe(listener, until):
    require(not select.select([listener], [], [], max(0, until - monotonic()))[0],
            "Cerere Android suplimentară în timpul probei.")


def active(dump=None):
    if dump is None:
        dump = reset.local.shell("dumpsys", "activity", reset.share.TARGET)
    blocks = [b for b in re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
              if b.startswith(reset.share.TARGET.encode() + b" ") and b"mResumed=true" in b]
    if len(blocks) != 1:
        return None
    pid = re.search(rb"\bpid=(\d+)", blocks[0].split(b"\n", 1)[0])
    instance = re.search(rb"Local Activity ([0-9a-fA-F]+) State:", blocks[0])
    require(pid and instance, "Identitatea instanței M034 lipsește.")
    return pid[1], instance[1]


def open_first(listener):
    # ShareTestActivity impune NO_HISTORY. Prima fereastră trebuie să rămână în stivă.
    require(reset.LINK.fullmatch(URL), "URL sintetic M034 incorect.")
    reset.share.launch(*VIEW)
    _, nodes = reset.intents.wait_for(reset.local, "TextView", reset.TITLE, timeout=15)
    reset._editors()
    fields, _ = reset._form(nodes, (0, 0), False)
    texts = [" ".join(n.get("text", "").split()) for n in nodes if n.get("class") == "android.widget.TextView"]
    icons = [n.get("content-desc") for n in nodes if n.get("class") == "android.widget.ImageButton"]
    require(all(texts.count(label) == 1 for label in (reset.TITLE, *reset.FIELDS, *reset.RULES, reset.NOTE))
            and sorted(icons) == sorted(("Înapoi", "Arată parola", "Arată confirmarea parolei"))
            and any(n.get("class") == "android.widget.ImageView" and n.get("content-desc") == "Sarbato"
                    for n in nodes)
            and all(n.get("focused") == "false" for n in fields)
            and not any(MARKER in v for n in nodes for v in n.attrib.values()), "Formular inițial incorect.")
    qa.no_saved_session()
    qa.quiet(listener)
    return nodes


def check_form(size, deadline, *, expired=False, focused=False):
    global stage
    # intents.wait_for oprește proba la mesajul 429. Citim și butonul inactiv.
    start = monotonic()
    nodes = rotation.snapshot()
    end = monotonic()
    texts = [" ".join(n.get("text", "").split()) for n in nodes
             if n.get("class") == "android.widget.TextView" and n.get("text", "").strip()]
    expected = [reset.TITLE, *reset.FIELDS, *reset.RULES, reset.NOTE]
    require(MISMATCH not in texts and not any(MARKER in v for n in nodes for v in n.attrib.values()),
            "Nepotrivire falsă sau marcaj vizibil în M034.")
    buttons = [n for n in nodes if n.get("class") == "android.widget.Button"]
    require(len(buttons) == 1, "Acțiune M034 absentă sau duplicată.")
    if expired:
        require(start >= deadline, "Verificare prematură a reactivării.")
        reset._form(nodes, (size, size), True)
        stage = "buton reactivat, verificarea dispariției mesajului 429"
        require(sorted(texts) == sorted(expected), "Eroare rămasă după reactivare.")
        return
    require(sorted(texts) == sorted([*expected, NOTICE]), "Mesaj de limitare sau stare M034 incorectă.")
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == list(reset.FIELDS)
            and all(n.get("password") == n.get("enabled") == "true"
                    and n.get("text") in {glyph * size for glyph in "•●*"} for n in fields),
            "Editoare sau parole mascate modificate după 429.")
    if focused:
        require(fields[1].get("focused") == "true", "Confirmarea nu are focus înainte de Enter.")
    timer = TIMER.fullmatch(buttons[0].get("text", ""))
    require(timer and buttons[0].get("enabled") == "false", "Salvarea nu este blocată cu numărătoare.")
    seconds = int(timer[1])
    # Captura arborelui se situează între start și end. Android rotunjește în sus și actualizează la 1 s.
    require(start + seconds <= deadline + 2.5 and end + seconds >= deadline - 1,
            "Numărătoarea nu corespunde termenului Retry-After.")
    return seconds, fields[1]


def enter_during_limit(listener, original, size, deadline):
    global stage
    stage = "Enter pe confirmarea focalizată în pauza 429"
    require(active() == original and monotonic() < deadline - 7, "Instanță sau termen incorect înainte de Enter.")
    # FormIssue este primul TextView după editorul 342. Următorul tick îl poate
    # ascunde înainte de dump-ul UI Automator, deci citim și ierarhia imediat după Enter.
    dump = reset.local.shell("input keyevent KEYCODE_ENTER && dumpsys activity " + reset.share.TARGET)
    require(active(dump) == original, "Enter a schimbat instanța.")
    confirmation = re.search(rb"(?m)^\s*android\.widget\.EditText\{[^\n}]* #156\b", dump)
    require(confirmation, "Editorul de confirmare lipsește.")
    issue = re.search(rb"(?m)^\s*android\.widget\.TextView\{[\da-fA-F]+\s+([VIG])",
                      dump[confirmation.end():])
    require(issue and issue[1] == b"G", "Eroare de nepotrivire după Enter cu parole egale.")
    observe(listener, monotonic())
    check_form(size, deadline)
    qa.quiet(listener)


def second_window(listener, original, size, deadline):
    global stage
    stage = "același VIEW în task separat fără istoric"
    # NEW_TASK | MULTIPLE_TASK, fără -S. Back trebuie să readucă exact prima instanță.
    result = reset.local.shell("am", "start", "-W", "-f", "0x18000000", "--activity-no-history", *VIEW)
    require(b"Status: ok" in result, "Al doilea VIEW nu a pornit.")
    until = min(deadline - 7, monotonic() + 6)
    while not (current := active()) or current == original:
        require(monotonic() < until, "A doua instanță nu a devenit activă.")
        sleep(.15)
    require(current[0] == original[0], "Procesul s-a schimbat la redeschidere.")
    stage = "termen păstrat în a doua instanță cu editoare goale"
    remaining, _ = check_form(0, deadline)
    reset._editors()
    require(active() == current, "A doua instanță s-a schimbat.")
    qa.quiet(listener)
    stage = "Back la prima instanță cu parolele păstrate"
    reset.local.shell("input", "keyevent", "KEYCODE_BACK")
    until = min(deadline - 7, monotonic() + 6)
    while active() != original:
        require(monotonic() < until, "Back nu a restaurat prima instanță.")
        sleep(.15)
    restored, _ = check_form(size, deadline)
    require(restored <= remaining and monotonic() < deadline - 7, "Termen repornit sau fereastră depășită.")
    qa.quiet(listener)
    return remaining, restored


def run():
    global stage
    with reset.private_relay() as listener:
        stage = "M034 cu link sintetic neemis"
        button, password = reset.fill_reset(listener, open_first(listener))
        original = active()
        require(original, "Prima instanță M034 nu este activă.")
        # Completarea formularului poate fi lentă. Începem fereastra NestJS imediat înainte de tap.
        stage = "cinci POST private 400 TOKEN_INVALID"
        warm_up()
        stage = "al șaselea POST din Android, 429 RATE_LIMITED"
        retry, deadline = limited_post(listener, button, MARKER, password)
        stage = "mesaj nativ și numărătoare"
        observe(listener, monotonic() + .6)
        first, confirmation = check_form(len(password), deadline)
        require(first <= retry, "Contorul depășește Retry-After.")
        qa.no_saved_session()
        stage = "focus pe confirmare în pauza 429"
        rotation.tap(confirmation)
        observe(listener, monotonic() + 2)
        second, _ = check_form(len(password), deadline, focused=True)
        require(second < first, "Contorul nu scade.")
        enter_during_limit(listener, original, len(password), deadline)
        other, restored = second_window(listener, original, len(password), deadline)
        require(other < second, "Contorul a repornit la redeschidere.")
        print(f"M034 — 5 × 400 TOKEN_INVALID, POST Android 429, Retry-After {retry} s, "
              f"contor {first} → {second} s, Enter fără nepotrivire, "
              f"a doua instanță {other} s, revenire {restored} s.", flush=True)
        stage = "blocare până aproape de termen"
        observe(listener, deadline - 7)
        last, _ = check_form(len(password), deadline)
        require(last < second, "Contorul s-a oprit sau a repornit.")
        stage = "reactivare fără eroare după Retry-After"
        observe(listener, deadline + 1.5)
        check_form(len(password), deadline, expired=True)
        stage = "formular păstrat, fără sesiune sau cerere automată"
        require(active() == original, "Reactivarea nu a avut loc în prima instanță.")
        reset._editors()
        qa.quiet(listener)
        qa.no_saved_session()
        reset.share.check_history(password)
        qa.quiet(listener)
    print("PASS M034 — salvare reactivată la termen, fără eroare rămasă, POST automat sau sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-password-reset-limit.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M034 — {stage} ({type(error).__name__})")
