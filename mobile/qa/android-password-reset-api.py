#!/usr/bin/env python3
"""M034 localQa — M033, link Mailpit, resetare reală și refuzul reutilizării."""
from contextlib import contextmanager
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import string
import subprocess
import sys
from time import sleep
from urllib.request import HTTPCookieProcessor, Request

sys.dont_write_bytecode = True
from android_reset_delivery import _link

spec = spec_from_file_location("membership", Path(__file__).with_name("android-login-membership.py"))
membership = module_from_spec(spec)
spec.loader.exec_module(membership)
share = membership.recheck.load("android-verification-link")
login, actions, api = membership.login, membership.actions, membership.api
local, rotation, intents, require = membership.local, membership.rotation, membership.intents, membership.require
qa = login.qa
TITLE = "Alege o parolă nouă"
FIELDS = ("Parolă nouă", "Confirmă parola nouă")
RULES = ("Minimum 8 caractere", "Litere mici și mari", "Cel puțin o cifră")
NOTE = "După schimbare, te vei conecta din nou."
SAVE, BUSY = "Salvează parola nouă", "Se salvează…"
SUCCESS = "Parola a fost schimbată. Conectează-te din nou."
INVALID, AGAIN = "Linkul nu mai este valabil.", "Cere un link nou"
CHANGED = "Parola Sarbato a fost schimbată"
LINK = re.compile(r"http://127\.0\.0\.1:3000/reset-password\?token=([A-Za-z0-9_-]{43})")
stage = "precondiții localQa"


@contextmanager
def private_relay():
    """Instanță privată, profil Sarbato și releu unic, fără creare de cont."""
    require(not os.getenv("ADB_TRACE") and local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == share.local.SERIAL == "emulator-5580"
            and actions.rotation is membership.rotation is qa.rotation is rotation
            and membership.workspace.api is api, "Configurație localQa incorectă.")
    with membership.private_api():
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and api._BASE == f"http://{host}:{port}/api/v1",
                "Instanță NestJS privată neconfirmată.")
        rotation.preflight()
        require(float(local.shell("settings", "get", "system", "font_scale")) == 1, "Font incorect.")
        qa.no_saved_session()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                yield listener
            finally:
                login.stop_localqa()
            actions.quiet(listener)
        qa.no_saved_session()


def reset_link(address, identifier):
    """Citește numai mesajul selectat al contului sintetic, fără a urma URL-ul."""
    require(re.fullmatch(r"a[0-9a-f]{6}@qa\.test", address)
            and membership.inbox(address).get(identifier) == actions.RESET, "Mesaj de resetare incorect.")
    return _link(membership, address, identifier, actions.RESET)


def request_link(listener, initial, *, remember=True):
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Pornirea localQa a eșuat.")
    rotation.tap(login.welcome())
    login.enter_email()
    nodes, _, checkbox = actions.form()
    if not remember:
        rotation.tap(checkbox)
        nodes, _, _ = actions.form(remember=False)
    _, instance, form = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), local.EMAIL)
    rotation.tap(actions.button(form, actions.RESET_SEND))
    actions.exchange(listener, "POST", "auth/" + actions.RESET_ROUTE, 202, {"email": local.EMAIL})
    actions.reset_sent(local.EMAIL, instance)
    current = actions.wait_delivery(initial, actions.RESET)
    identifier, = current.keys() - initial.keys()
    link = reset_link(local.EMAIL, identifier)
    require(membership.inbox(local.EMAIL) == current, "Livrare suplimentară la resetare.")
    actions.quiet(listener)
    return link, current


def _editors():
    dump = local.shell("dumpsys", "activity", share.TARGET)
    active = [b for b in re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
              if b.startswith(share.TARGET.encode() + b" ") and b"mResumed=true" in b]
    require(len(active) == 1, "VerificationLinkActivity nu este activă.")
    hierarchy = active[0].partition(b"View Hierarchy:")[2]
    ids = re.findall(rb"(?im)^\s*android\.widget\.EditText\{[^\n}]* #([0-9a-f]+)\b", hierarchy)
    require([int(i, 16) for i in ids] == [341, 342], "Identificatori M034 incorecți.")


def _form(nodes, lengths, enabled):
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == list(FIELDS), "Editoare M034 incorecte.")
    for field, size in zip(fields, lengths):
        require(field.get("password") == field.get("enabled") == "true"
                and field.get("text") in {glyph * size for glyph in "•●*"}, "Mascare M034 incorectă.")
    button = actions.button(nodes, SAVE)
    require(button.get("text") == SAVE and button.get("enabled") == str(enabled).lower()
            and (not enabled or button.get("clickable") == "true"), "Stare incorectă la salvare.")
    return fields, button


def open_reset(listener, link, *, allow_resume=False, separate_task=False):
    """Deschide M034 din Share și întoarce nodurile inițiale, fără POST."""
    match = LINK.fullmatch(link)
    require(match, "Link de resetare nelocal sau incorect.")
    share.private_share(link, allow_resume=allow_resume, separate_task=separate_task)
    _, nodes = intents.wait_for(local, "TextView", TITLE, timeout=15)
    _editors()
    fields, _ = _form(nodes, (0, 0), False)
    texts = [" ".join(n.get("text", "").split()) for n in nodes if n.get("class") == "android.widget.TextView"]
    require(all(texts.count(label) == 1 for label in (TITLE, *FIELDS, *RULES, NOTE))
            and all(f.get("focused") == "false" for f in fields), "Etichete sau focus inițial M034 incorecte.")
    icons = [n.get("content-desc") for n in nodes if n.get("class") == "android.widget.ImageButton"]
    require(sorted(icons) == sorted(("Înapoi", "Arată parola", "Arată confirmarea parolei"))
            and any(n.get("class") == "android.widget.ImageView" and n.get("content-desc") == "Sarbato"
                    for n in nodes), "Marca sau comenzile grafice M034 nu corespund.")
    require(not any(match[1] in v for n in nodes for v in n.attrib.values()), "Link expus în formular.")
    share.check_history(match[1])
    qa.no_saved_session()
    actions.quiet(listener)
    return nodes


def _append(fields, index, value):
    require(re.fullmatch(r"[a-zA-Z0-9]+", value), "Valoare sintetică incorectă.")
    rotation.tap(fields[index])
    sleep(.4)
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        login.roles.key("BACK")
    current = rotation.fields(rotation.snapshot())
    require(len(current) == 2 and current[index].get("content-desc") == FIELDS[index]
            and current[index].get("password") == current[index].get("focused") == "true",
            "Editorul protejat nu are focus.")
    local.shell("input", "keyevent", "KEYCODE_MOVE_END")
    subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T", "sh"],
                   input=f"input text {value}\n".encode("ascii"), check=True, timeout=15,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sleep(1.7)
    return rotation.snapshot()


def fill_reset(listener, nodes):
    """Parolă nouă generată în RAM. Întoarce butonul activ și parola pentru verificarea POST."""
    letters = "".join(secrets.choice(string.ascii_lowercase) for _ in range(16))
    password = "Qa" + letters + secrets.choice(string.digits)
    size = len(password)
    fields, _ = _form(nodes, (0, 0), False)
    # Coincidența fără cifră nu este suficientă. Apoi ambele sunt valide, dar diferite.
    nodes = _append(fields, 0, password[:-1])
    fields, _ = _form(nodes, (size - 1, 0), False)
    nodes = _append(fields, 1, password[:-1])
    fields, _ = _form(nodes, (size - 1, size - 1), False)
    nodes = _append(fields, 0, password[-1])
    fields, _ = _form(nodes, (size, size - 1), False)
    texts = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"]
    require(all(texts.count(rule) == 1 for rule in RULES), "Regulile parolei M034 nu corespund.")
    nodes = _append(fields, 1, password[-1] + "X")
    fields, _ = _form(nodes, (size, size + 1), False)
    require(fields[1].get("focused") == "true", "Focus pierdut înainte de corectarea confirmării.")
    local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL")
    sleep(1.7)
    _, button = _form(rotation.snapshot(), (size, size), True)
    actions.quiet(listener)
    return button, password


class _Pending:
    """Păstrează conexiunea deschisă până la verificarea celei de-a doua apăsări."""
    def __init__(self, listener):
        self.listener = listener

    def settimeout(self, seconds):
        self.listener.settimeout(seconds)

    def accept(self):
        client, peer = self.listener.accept()
        try:
            nodes = rotation.snapshot()
            busy = actions.button(nodes, BUSY)
            fields = rotation.fields(nodes)
            require(busy.get("text") == BUSY and busy.get("enabled") == "false"
                    and len(fields) == 2 and all(n.get("enabled") == "false" and n.get("password") == "true"
                                                 for n in fields)
                    and not any(n.get("text") == SUCCESS for n in nodes), "Salvare neblocată sau succes prematur.")
            left, top, right, bottom = login.roles.ui.bounds(busy.attrib)
            require(0 <= left < right <= 500 and 0 <= top < bottom <= 1055, "Buton de salvare inaccesibil.")
            local.tap((left + right) // 2, (top + bottom) // 2)
            actions.quiet(self.listener)
            return client, peer
        except BaseException:
            client.close()
            raise


def submit_reset(listener, link, button, password, *, status=200):
    """Verifică schimbul real și unic. Pentru 410, apelantul verifică UI după TOKEN_EXPIRED."""
    match = LINK.fullmatch(link)
    require(match and status in (200, 400, 410) and re.fullmatch(r"Qa[a-z]{16}[0-9]", password)
            and rotation.API[0] == "127.0.0.1" and rotation.API[1] != 4000
            and api._BASE == f"http://127.0.0.1:{rotation.API[1]}/api/v1", "Parametri M034 incorecți.")
    actions.quiet(listener)
    rotation.tap(button)
    result = qa.exchange(_Pending(listener), "password-resets",
                         {"token": match[1], "password": password}, status)
    if status == 200:
        require(result["data"].get("reset") is True, "Resetarea nu a fost confirmată.")
    else:
        expected = "TOKEN_INVALID" if status == 400 else "TOKEN_EXPIRED"
        require(result.get("code") == expected, "Refuz de resetare incorect.")
    actions.quiet(listener)
    qa.no_saved_session()
    share.check_history(match[1])
    share.check_history(password)


def _revoked(opener, jar, original):
    # Un 401 fără cookie nu ar demonstra revocarea sesiunii anterioare.
    request = Request(api._BASE + "/me")
    with opener.open(request, timeout=8) as response:
        require(request.get_header("Cookie") == original and response.status == 401
                and json.load(response).get("code") == "UNAUTHENTICATED", "Revocare neconfirmată.")
    # new_account nu trebuie să încerce logout pe sesiunea deja revocată.
    jar.clear()


def _credentials(opener, jar, user_id, password):
    body = {"email": local.EMAIL, "password": local.PASSWORD, "remember": False}
    request = Request(api._BASE + "/auth/sessions", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"})
    with opener.open(request, timeout=8) as response:
        require(response.status == 401 and json.load(response).get("code") == "INVALID_CREDENTIALS"
                and not jar and not response.headers.get("Set-Cookie"), "Parola veche nu a fost refuzată.")
    body["password"] = password
    result = api._request(opener, "/auth/sessions", method="POST", body=body)
    require(result["authenticated"] is True and len(jar) == 1
            and api._request(opener, "/me")["user"]["id"] == user_id, "Login cu parola nouă neconfirmat.")


def run():
    global stage
    require(local.EMAIL == login.ADDRESS == actions.ADDRESS and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD), "Identitate nesintetică.")
    with private_relay() as listener:
        stage = "cont nou confirmat și sesiune QA activă"
        with membership.new_account(local.EMAIL, local.PASSWORD) as (opener, user_id, initial):
            jar, = [h.cookiejar for h in opener.handlers if isinstance(h, HTTPCookieProcessor)]
            stage = "M018 → M032 → M033 → Mailpit"
            link, current = request_link(listener, initial)
            stage = "M034 — deschidere și validare"
            button, password = fill_reset(listener, open_reset(listener, link))
            request = Request(api._BASE + "/me")
            with opener.open(request, timeout=8) as response:
                original = request.get_header("Cookie")
                require(original and response.status == 200 and json.load(response)["data"]["user"]["id"] == user_id,
                        "Sesiune QA inițială neconfirmată.")
            stage = "POST de resetare și revocare"
            try:
                submit_reset(listener, link, button, password)
            finally:
                _revoked(opener, jar, original)
            stage = "titlu de succes și notificare Mailpit"
            title, _ = intents.wait_for(local, "TextView", SUCCESS)
            require(title.get("text") == SUCCESS, "Titlu de succes incorect.")
            changed = actions.wait_delivery(current, CHANGED)
            identifier, = changed.keys() - current.keys()
            body = membership.message(local.EMAIL, identifier, CHANGED)
            require("Parola contului tău a fost schimbată." in body
                    and all(v not in body for v in (password, local.PASSWORD, LINK.fullmatch(link)[1])),
                    "Notificare de securitate incorectă.")
            stage = "parola veche 401 și parola nouă 200"
            _credentials(opener, jar, user_id, password)
            # La ieșire, new_account închide sesiunea nouă prin CSRF, DELETE 204 și GET /me 401.
            stage = "logout și verificarea sesiunii închise"
        stage = "M034 — redeschidere și refuzul linkului consumat"
        button, other = fill_reset(listener, open_reset(listener, link))
        submit_reset(listener, link, button, other, status=400)
        again, nodes = intents.wait_for(local, "Button", AGAIN)
        require(again.get("text") == AGAIN and again.get("clickable") == "true"
                and any(n.get("class") == "android.widget.TextView" and n.get("text") == INVALID for n in nodes)
                and not any(n.get("text") == SUCCESS for n in nodes), "Mesaj sau acțiune de recuperare incorectă.")
        require(membership.inbox(local.EMAIL) == changed, "Livrare suplimentară după resetare.")
        actions.quiet(listener)
        qa.no_saved_session()
    print("PASS M034 — M033, link Mailpit, salvare unică 200 fără cookie, notificare și revocare 401, "
          "parola veche 401, nouă 200, logout 204/401, reutilizare 400 TOKEN_INVALID.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-password-reset-api.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M034 — {stage} ({type(error).__name__})")
