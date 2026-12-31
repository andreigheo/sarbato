#!/usr/bin/env python3
"""M008 localQa. Acțiuni reale pe contul confirmat, fără capturi sau afișarea datelor."""
import re
import secrets
import select
import signal
import socket
import sys
from time import monotonic, sleep
from types import SimpleNamespace
from urllib.parse import urlencode

sys.dont_write_bytecode = True
from confirmed_ui import ADDRESS, BANNER, REMEMBER, TITLE, intents, local, open_confirmed, qa, roles, rotation

require = rotation.require
INVALID = "Emailul sau parola nu sunt corecte."
CHANGED_BANNER = "Parola a fost schimbată. Conectează-te din nou."
LOGIN = "Conectează-te"
RESET = "Resetează parola Sarbato"
RESET_OPEN = "Ai uitat parola?"
RESET_HINT = "Introdu adresa de email a contului tău."
RESET_SEND = "Trimite linkul de resetare"
RESET_BACK = "Înapoi la conectare"
RESET_ROUTE = "password-reset-requests"
RESET_VALIDITY = "Linkul este valabil 30 de minute."
MAGIC = "Linkul tău magic Sarbato"
MAGIC_OPEN = "Primește un link pe email"
MAGIC_TITLE = "Conectare fără parolă"
MAGIC_SEND = "Trimite linkul"
SENT_TITLE = "Verifică emailul"
OPEN_MAIL = "Deschide emailul"
RESEND_LINK = "Retrimite linkul"
CHANGE_ADDRESS = "Schimbă adresa"
USE_PASSWORD = "Folosește parola"


def deliveries():
    # Only the search index. Never open a reset/magic message or follow its link.
    result = local.mail("search?" + urlencode({"query": "to:" + ADDRESS}))
    return {m["ID"]: m["Subject"] for m in result["messages"]
            if any(p["Address"] == ADDRESS for p in m["To"])}


def wait_delivery(previous, subject, *, inbox=deliveries):
    deadline = monotonic() + 25
    while monotonic() < deadline:
        current = inbox()
        if current != previous:
            added = current.keys() - previous.keys()
            require(previous.items() <= current.items() and len(added) == 1
                    and current[next(iter(added))] == subject,
                    "Mailpit nu conține exact mesajul nou așteptat.")
            return current
        sleep(.5)
    raise rotation.Failure("Mesajul solicitat nu a sosit în Mailpit.")


def quiet(listener):
    require(not select.select([listener], [], [], .6)[0], "Cerere API suplimentară sau automată.")


def login_cookie(header):
    cookies = [line.split(b":", 1)[1].strip() for line in header.split(b"\r\n")
               if line.lower().startswith(b"set-cookie:")]
    require(len(cookies) == 1 and b"httponly" in cookies[0].lower(),
            "Loginul nu a emis un singur cookie HttpOnly.")
    cookie = bytes(cookies[0].split(b";", 1)[0])
    require(b"=" in cookie and cookie.split(b"=", 1)[1], "Cookie gol.")
    return cookie


def exchange(listener, method, path, status, expected=None, *, cookie=None):
    """Forward one expected request to loopback. Compare session cookies only in RAM."""
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        if method == "POST":
            raw = bytearray()
            header, data = qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
            if path == "auth/" + RESET_ROUTE:
                require(not re.search(rb"(?im)^(cookie|authorization):", header),
                        "Autentificare neașteptată la resetare.")
            require(data == expected and ("remember" not in expected
                    or data["remember"] is expected["remember"]), "Date POST diferite de formular.")
            body = raw[len(header):]
            del raw, data
        else:
            # Only bodyless GET and DELETE.
            header = bytearray()
            with client.makefile("rb") as stream:
                while not header.endswith(b"\r\n\r\n"):
                    line = stream.readline(32769)
                    require(line and len(header) + len(line) <= 32768, "Antet HTTP incomplet.")
                    header.extend(line)
            body = b""
            require(not re.search(rb"(?im)^(transfer-encoding:|content-length:\s*[1-9])", header),
                    "Corp neașteptat la cererea autentificată.")
            if cookie is not None:
                cookies = [line[7:].strip() for line in header.split(b"\r\n")
                           if line[:7].lower() == b"cookie:"]
                require(len(cookies) == 1 and secrets.compare_digest(cookies[0], cookie),
                        "Sesiune absentă, duplicată sau diferită de cea de la login.")
        require(header.startswith(f"{method} /api/v1/{path} HTTP/".encode("ascii")),
                "Rută sau metodă neașteptată. Cererea nu a fost transmisă.")
        # One connection per exchange so a second POST cannot reuse a previous socket.
        header = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
        with socket.create_connection(rotation.API, timeout=3) as api:
            api.settimeout(12)
            api.sendall(header[:-2] + b"Connection: close\r\n\r\n" + body)
            del header, body
            if method == "POST":
                response, result = qa.forward_json(api, client)
                require(response.split(b" ", 2)[1] == str(status).encode(),
                        "Status HTTP neașteptat la POST.")
                if status == 401:
                    require(result.get("code") == "INVALID_CREDENTIALS",
                            "401 fără INVALID_CREDENTIALS.")
                else:
                    key = "accepted" if status == 202 else "authenticated"
                    require(result["data"][key] is True, "Serviciul nu a acceptat operația.")
                    if path == "auth/" + RESET_ROUTE:
                        require(result["data"] == {"accepted": True}, "Răspuns de resetare diferit.")
                if status != 200:
                    require(b"\r\nset-cookie:" not in response.lower(), "Cookie neașteptat la POST.")
                elif path == "auth/sessions":
                    return login_cookie(response)
            else:
                with api.makefile("rb") as stream:
                    line = stream.readline(512)
                    require(line.split(b" ", 2)[1] == str(status).encode(),
                            "Status neașteptat la accesul autentificat.")
                    if path == "workspaces":
                        # No parallel /me while Android is still awaiting the first HTTP status.
                        quiet(listener)
                    elif path == "me":
                        require(not any(n.get("text") == "Evenimentele mele" for n in rotation.snapshot()),
                                "Contul a fost afișat înainte de răspunsul /me.")
                    client.sendall(line)
                    while chunk := stream.read1(16384):
                        client.sendall(chunk)


def account_reads(listener, cookie):
    require(cookie, "Cookie de login absent înainte de recitirea contului.")
    for path in ("workspaces", "me"):
        try:
            exchange(listener, "GET", path, 200, cookie=cookie)
        except TimeoutError:
            raise rotation.Failure(f"Nu s-a confirmat GET /{path} automat cu HTTP 200.") from None


def button(nodes, label):
    node = rotation.label(nodes, label)
    require(node.get("class") == "android.widget.Button", "Acțiunea nu este un buton.")
    return node


def form(remember=True, *, address=ADDRESS):
    _, nodes = intents.wait_for(local, "TextView", TITLE)
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and fields[0].get("text") == address and fields[1].get("password") == "true",
            "Adresa confirmată sau mascarea parolei s-a schimbat.")
    checks = [n for n in nodes if n.get("class") == "android.widget.CheckBox"
              and n.get("text", "").strip() == REMEMBER]
    require(len(checks) == 1 and checks[0].get("checked") == str(remember).lower(),
            "Starea opțiunii de păstrare a sesiunii este incorectă.")
    return nodes, fields[1], checks[0]


def dismiss(message):
    _, nodes = intents.wait_for(local, "TextView", message, timeout=20)
    require(any(n.get("text") == message for n in nodes), "Mesaj nativ incorect.")
    rotation.tap(button(nodes, "Am înțeles"))
    qa.no_saved_session()


def invalid_credentials(listener, *, remember, length, banner=None, edit_email=False):
    """După POST 401, verifică M038 și revenirea prin editare, fără alt submit."""
    _, nodes = intents.wait_for(local, "TextView", INVALID, timeout=20)
    instance = active_entry()
    signup = "Creează un cont"
    require(banner in (None, BANNER, CHANGED_BANNER) and length > 1, "Stare inițială M038 incorectă.")

    def rejected(nodes):
        labels = {n.get(key, "").strip().casefold() for n in nodes for key in ("text", "content-desc")}
        texts = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"]
        require(texts.count(INVALID) == texts.count(TITLE) == texts.count("sau") == 1
                and not any(n.get("class") == "android.widget.CheckBox" for n in nodes)
                and not labels.intersection({"ok", "am înțeles", REMEMBER.casefold(), signup.casefold(),
                                             "nu ai cont?", BANNER.casefold(), CHANGED_BANNER.casefold()}),
                "M038 trebuie să afișeze doar bannerul de eroare, fără dialog, memorare sau înscriere.")
        fields = rotation.fields(nodes)
        require([n.get("content-desc") for n in fields] == ["Email", "Parolă"]
                and all(n.get("enabled") == "true" for n in fields)
                and fields[0].get("text") == ADDRESS and fields[0].get("password") == "false"
                and fields[1].get("password") == "true"
                and fields[1].get("text") in {c * length for c in "•●*"},
                "Adresa sau parola mascată nu s-au păstrat în M038.")
        require(all(button(nodes, label).get("enabled") == "true" for label in (LOGIN, RESET_OPEN, MAGIC_OPEN)),
                "Acțiune M038 indisponibilă.")
        return fields[0 if edit_email else 1]

    def restored(address, size):
        nodes, password, check = form(remember, address=address)
        texts = [n.get("text", "").strip() for n in nodes]
        require(INVALID not in texts and texts.count(BANNER) == int(banner == BANNER)
                and texts.count(CHANGED_BANNER) == int(banner == CHANGED_BANNER)
                and texts.count("sau") == int(banner != CHANGED_BANNER)
                and texts.count(signup) == int(banner is None) and check.get("enabled") == "true"
                and password.get("text") in {c * size for c in "•●*"} and active_entry() == instance,
                "Editarea nu a restabilit formularul anterior în aceeași instanță.")
        return rotation.fields(nodes)[0 if edit_email else 1]

    field = rejected(nodes)
    qa.no_saved_session()
    quiet(listener)
    rotation.tap(field)
    sleep(.4)
    if 0 < qa.ime.ime_top() < 1025:
        roles.key("BACK")
        sleep(.4)
    require(rejected(rotation.snapshot()).get("focused") == "true",
            "Focusul singur a închis M038 sau nu a ajuns în editor.")
    if edit_email:
        # Schimbarea adresei golește parola. Restaurăm adresa fără a retrimite.
        local.shell("input", "keyevent", "KEYCODE_MOVE_HOME", "KEYCODE_X")
        require(restored("x" + ADDRESS, 0).get("focused") == "true", "Focus pierdut la editarea adresei.")
        local.shell("input", "keyevent", "KEYCODE_MOVE_HOME", "KEYCODE_FORWARD_DEL")
    else:
        local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL")
        require(restored(ADDRESS, length - 1).get("focused") == "true", "Focus pierdut la editarea parolei.")
        local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * (length - 1)))
    restored(ADDRESS, 0)
    qa.no_saved_session()
    quiet(listener)


def active_entry(*, editor_id=None):
    # M029, M032 and their callers share a component. Only the resumed block counts.
    dump = local.shell("dumpsys", "activity", roles.ENTRY)
    blocks = re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
    active = [block for block in blocks
              if block.startswith(roles.ENTRY.encode() + b" ") and b"mResumed=true" in block]
    require(len(active) == 1, "Instanța EntryActivity activă este ambiguă.")
    instance = re.search(rb"Local Activity ([0-9a-fA-F]+) State:", active[0])
    require(instance, "Identitatea EntryActivity lipsește.")
    if editor_id is not None:
        # A numeric ID assigned in Kotlin has no resource name in UI Automator.
        hierarchy = active[0].partition(b"View Hierarchy:")[2]
        require(re.search(rb"(?im)^\s*android\.widget\.EditText\{[^\n}]* #" +
                          format(editor_id, "x").encode() + rb"\b", hierarchy),
                "Identificatorul nativ al editorului M032 lipsește.")
    return instance[1]


def reset_form(address):
    title, nodes = intents.wait_for(local, "TextView", RESET_OPEN)
    fields = rotation.fields(nodes)
    require(title.get("text") == RESET_OPEN and len(fields) == 1
            and fields[0].get("content-desc") == "Email" and fields[0].get("text") == address
            and fields[0].get("enabled") == "true" and fields[0].get("password") == "false"
            and any(n.get("class") == "android.widget.TextView" and n.get("text") == "Email" for n in nodes)
            and sum(n.get("text") == RESET_HINT for n in nodes) == 1, "Formular M032 incorect.")
    for label in (RESET_SEND, RESET_BACK):
        control = button(nodes, label)
        require(control.get("text") == label and control.get("enabled") == control.get("clickable") == "true",
                "Acțiune M032 indisponibilă.")
    return nodes


def open_reset(listener, trigger, address):
    origin = active_entry()
    quiet(listener)
    rotation.tap(trigger)
    nodes = reset_form(address)
    instance = active_entry(editor_id=321)
    require(instance != origin, "M032 nu s-a deschis într-o nouă EntryActivity.")
    qa.no_saved_session()
    quiet(listener)
    return origin, instance, nodes


def reset_sent(address, instance):
    """Return the initial M033 nodes. Keep the synthetic address out of diagnostics."""
    title, nodes = intents.wait_for(local, "TextView", SENT_TITLE)
    notice = f"Dacă există un cont pentru {address}, vei primi un link de resetare."
    texts = [" ".join(n.get("text", "").split()) for n in nodes
             if n.get("class") == "android.widget.TextView" and n.get("text", "").strip()]
    require(title.get("text") == SENT_TITLE and texts == [SENT_TITLE, notice, RESET_VALIDITY]
            and not rotation.fields(nodes) and active_entry() == instance,
            "M033 trebuie să afișeze mesajul neutru și valabilitatea în aceeași instanță.")
    require(any(n.get("class") == "android.widget.ImageView" and n.get("content-desc") == "Sarbato"
                for n in nodes), "Marca Sarbato lipsește din M033.")
    controls = [n for n in nodes if n.get("class") in ("android.widget.ImageButton", "android.widget.Button")]
    require(len(controls) == 3 and sum(n.get("class") == "android.widget.ImageButton"
            and n.get("content-desc") == "Înapoi" for n in controls) == 1
            and all(n.get("enabled") == n.get("clickable") == "true" for n in controls)
            and all(button(nodes, label).get("text") == label for label in (OPEN_MAIL, RESEND_LINK)),
            "Acțiuni M033 absente, suplimentare sau inactive.")
    qa.no_saved_session()
    return nodes


def back_from_reset_sent(listener, nodes, address, instance, *, system=False):
    quiet(listener)
    if system:
        roles.key("BACK")
    else:
        rotation.tap(next(n for n in nodes if n.get("class") == "android.widget.ImageButton"
                          and n.get("content-desc") == "Înapoi"))
    form_nodes = reset_form(address)
    require(active_entry(editor_id=321) == instance, "Înapoi din M033 a înlocuit instanța M032.")
    quiet(listener)
    return form_nodes


def reset_pause(listener, nodes, address, instance, accepted, visible):
    # Sending from M032 during the pause reopens the existing receipt locally.
    require(monotonic() - accepted < 55, "Nu mai putem verifica pauza de retrimitere.")
    rotation.tap(button(nodes, RESET_SEND))
    quiet(listener)
    sent = reset_sent(address, instance)
    quiet(listener)
    tapped = monotonic()
    require(tapped - accepted < 59, "Fereastra de retrimitere s-a încheiat.")
    rotation.tap(button(sent, RESEND_LINK))
    quiet(listener)
    close, dialog = intents.wait_for(local, "Button", "Am înțeles")
    seconds = [int(match[1]) for n in dialog if n.get("class") == "android.widget.TextView"
               and (match := re.fullmatch(r"Poți retrimite linkul peste ([1-9]\d?) s\.", n.get("text", "")))]
    require(len(seconds) == 1 and 0 < seconds[0] <= 60
            and 59 - (monotonic() - accepted) <= seconds[0] <= 62 - (tapped - visible)
            and active_entry() == instance, "Pauza de 60 s lipsește sau s-a resetat.")
    rotation.tap(close)
    quiet(listener)
    sent = reset_sent(address, instance)
    return back_from_reset_sent(listener, sent, address, instance, system=True)


def return_from_reset(listener, origin, instance, nodes, address, *, remember, confirmed):
    require(active_entry() == instance, "M032 a fost înlocuit înainte de revenire.")
    quiet(listener)
    rotation.tap(button(nodes, RESET_BACK))
    nodes, password, _ = form(remember, address=address)
    require(active_entry() == origin and not password.get("text")
            and any(n.get("text") == BANNER for n in nodes) == confirmed,
            "Revenire incorectă din M032 sau parolă păstrată.")
    qa.no_saved_session()
    quiet(listener)


def magic_form(address):
    title, nodes = intents.wait_for(local, "TextView", MAGIC_TITLE)
    fields = rotation.fields(nodes)
    require(title.get("text") == MAGIC_TITLE and len(fields) == 1
            and fields[0].get("enabled") == "true" and fields[0].get("password") == "false"
            and fields[0].get("text") == address, "Formularul M029 sau adresa nu corespunde.")
    require(button(nodes, USE_PASSWORD).get("enabled") == "true", "Revenirea la parolă este inactivă.")
    return nodes


def open_magic(listener, trigger, address):
    origin = active_entry()
    quiet(listener)
    rotation.tap(trigger)
    nodes = magic_form(address)
    require(active_entry() != origin, "M029 nu s-a deschis într-o nouă EntryActivity.")
    quiet(listener)
    return origin, nodes


def magic_sent(address, instance):
    # Never pass the address to a lookup that includes its label in a failure.
    title, nodes = intents.wait_for(local, "TextView", SENT_TITLE)
    notice = f"Dacă există un cont pentru {address}, vei primi un link valabil 15 minute."
    texts = [" ".join(n.get("text", "").split()) for n in nodes
             if n.get("class") == "android.widget.TextView"]
    require(title.get("text") == SENT_TITLE and texts.count(notice) == 1
            and not rotation.fields(nodes) and active_entry() == instance,
            "M030 trebuie să prezinte mesajul neutru în aceeași instanță, fără editor.")
    back = [n for n in nodes if n.get("class") == "android.widget.ImageButton"
            and n.get("content-desc") == "Înapoi"]
    require(len(back) == 1 and back[0].get("enabled") == back[0].get("clickable") == "true",
            "Acțiunea Înapoi din M030 este indisponibilă.")
    for label in (OPEN_MAIL, "Lipește linkul", RESEND_LINK, CHANGE_ADDRESS):
        control = button(nodes, label)
        require(control.get("text") == label and control.get("clickable") == "true"
                and (label == RESEND_LINK or control.get("enabled") == "true"),
                f"Acțiune M030 incorectă — {label}.")
    qa.no_saved_session()
    return nodes


def change_magic_address(listener, address, instance):
    nodes = magic_sent(address, instance)
    quiet(listener)
    rotation.tap(button(nodes, CHANGE_ADDRESS))
    nodes = magic_form(address)
    require(active_entry() == instance, "Schimbă adresa a înlocuit instanța M029.")
    return nodes


def return_from_magic(listener, origin, *, back=False, confirmed=True):
    nodes = magic_form(ADDRESS)
    if back:
        # A distinct synthetic address must be discarded on system Back.
        rotation.tap(rotation.fields(nodes)[0])
        local.shell("input", "keyevent", "KEYCODE_MOVE_HOME", "KEYCODE_B")
        magic_form("b" + ADDRESS)
        if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
            roles.key("BACK")
            magic_form("b" + ADDRESS)
        roles.key("BACK")
    else:
        rotation.tap(button(nodes, USE_PASSWORD))
    nodes, password, _ = form()
    require(active_entry() == origin and not password.get("text")
            and any(n.get("text") == BANNER for n in nodes) == confirmed,
            "Revenire incorectă la formularul inițial sau parolă păstrată.")
    qa.no_saved_session()
    quiet(listener)
    return nodes


def request_mail(listener, previous, label, route, subject, *, check_reset_pause=False):
    nodes, password, _ = form()
    require(not password.get("text") and deliveries() == previous, "Stare inițială neașteptată.")
    magic = route == "magic-link-requests"
    confirmed = any(n.get("text") == BANNER for n in nodes)
    if magic:
        # A disposable draft, never the account password. No capture or UI dump on disk.
        draft = "Qa7" + secrets.token_hex(4)
        local.type_at(*intents.center(password), draft)
        sleep(1.6)
        nodes, password, _ = form()
        require(password.get("text") in {mask * len(draft) for mask in "•●*"},
                "Parola temporară nu este mascată.")
        origin, _ = open_magic(listener, button(nodes, label), ADDRESS)
        nodes = return_from_magic(listener, origin, back=True, confirmed=confirmed)
        origin, nodes = open_magic(listener, button(nodes, label), ADDRESS)
        instance = active_entry()
        require(deliveries() == previous, "Livrare înainte de trimiterea explicită.")
        label = MAGIC_SEND
    else:
        require(route == RESET_ROUTE and label == RESET_OPEN and subject == RESET, "Rută M032 incorectă.")
        origin, instance, nodes = open_reset(listener, button(nodes, label), ADDRESS)
        require(deliveries() == previous, "Livrare înainte de trimiterea explicită din M032.")
        label = RESET_SEND
    quiet(listener)
    rotation.tap(button(nodes, label))
    exchange(listener, "POST", "auth/" + route, 202, {"email": ADDRESS})
    if magic:
        change_magic_address(listener, ADDRESS, instance)
        return_from_magic(listener, origin, confirmed=confirmed)
    else:
        accepted = monotonic()
        sent = reset_sent(ADDRESS, instance)
        visible = monotonic()
        nodes = back_from_reset_sent(listener, sent, ADDRESS, instance)
        if check_reset_pause:
            nodes = reset_pause(listener, nodes, ADDRESS, instance, accepted, visible)
        return_from_reset(listener, origin, instance, nodes, ADDRESS, remember=True, confirmed=confirmed)
    current = wait_delivery(previous, subject)
    quiet(listener)
    require(deliveries() == current, "Livrare suplimentară în Mailpit.")
    step = "M008 → M029 → M030 → M029 → M008" if magic else "M008 → M032 → M033 → M032 → M008"
    print(f"PASS {step} — {label} — un POST 202, accepted=true, un mesaj în Mailpit.", flush=True)
    return current


def login(listener, password, *, remember, status):
    _, field, _ = form(remember)
    if field.get("text"):
        rotation.tap(field)
        local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(field.get("text"))))
        _, field, _ = form(remember)
    require(not field.get("text"), "Parola precedentă nu s-a șters.")
    local.type_at(*intents.center(field), password)
    sleep(1.6)  # Android may briefly reveal the last character.
    nodes, field, _ = form(remember)
    require(field.get("text") in {mask * len(password) for mask in "•●*"}, "Parola nu este mascată.")
    quiet(listener)
    rotation.tap(button(nodes, LOGIN))
    return exchange(listener, "POST", "auth/sessions", status,
                    {"email": ADDRESS, "password": password, "remember": remember})


def run():
    open_confirmed()
    initial = deliveries()
    require(len(initial) == 1 and initial.keys() == local.delivery_ids(), "Mesaj inițial neconfirmat.")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(12)
        reset = request_mail(listener, initial, RESET_OPEN, RESET_ROUTE, RESET)
        both = request_mail(listener, reset, MAGIC_OPEN, "magic-link-requests", MAGIC)
        login(listener, local.PASSWORD + "X", remember=True, status=401)
        invalid_credentials(listener, remember=True, length=len(local.PASSWORD) + 1, banner=BANNER)
        quiet(listener)
        print("PASS M008 → M038 — 401 INVALID_CREDENTIALS, revenire prin editarea parolei, fără sesiune.",
              flush=True)

        _, _, check = form()
        rotation.tap(check)
        cookie = login(listener, local.PASSWORD, remember=False, status=200)
        account_reads(listener, cookie)
        _, nodes = intents.wait_for(local, "TextView", "Evenimentele mele", timeout=20)
        try:
            qa.no_saved_session()
        finally:
            rotation.tap(button(nodes, "Deconectare"))
            exchange(listener, "GET", "auth/csrf", 200, cookie=cookie)
            exchange(listener, "DELETE", "auth/session", 204, cookie=cookie)
        intents.wait_for(local, "Button", "Am o invitație")
        qa.no_saved_session()
        quiet(listener)
        require(deliveries() == both, "Număr final neașteptat de mesaje.")
    print("PASS M008 — remember=false, GET /workspaces 200 apoi GET /me 200, "
          "aceeași sesiune fără memorare, logout 204.",
          flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M008 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M008 — {type(error).__name__}")
