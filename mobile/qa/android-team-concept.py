#!/usr/bin/env python3
"""M095 · android-team-concept.py OUTPUT · patru membri și o invitație, numai Mailpit local."""
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import traceback
from uuid import UUID
from zoneinfo import ZoneInfo

from PIL import Image

sys.dont_write_bytecode = True
from android_profiles import _layout as ui
import android_event_team as team

spec = spec_from_file_location("team_concept", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
login, rotation, local = runner.login, runner.rotation, runner.local
DISPLAY = ("500x1055", "200", "1.0", "no", False)
MEMBERS = (("Ana Dima", "couple_owner", "Proprietar"), ("Mihai Dima", "couple_partner", "Co-organizator"),
           ("Elena Pop", "wedding_planner", "Organizator de evenimente"), ("Dan Toma", "viewer", "Vizualizator"))
INVITED = "irina" + secrets.token_hex(5) + "@qa.test"
ROLE = "family_collaborator"
ACTIONS = ("Retrimite invitația", "Revocă invitația", team.INVITE)
MONTHS = ("ian", "feb", "mar", "apr", "mai", "iun", "iul", "aug", "sept", "oct", "nov", "dec")


def mailpit_process():
    # Mailpit 1.27.8 exposes manual relay in webui, but not automatic forwarding.
    # Bind both sockets to the same executable. Accept only the two local binds,
    # without --smtp-forward-config, --smtp-relay-config or MP_* overrides.
    listeners = subprocess.check_output(
        ["/usr/bin/ss", "-H", "-ltnp", "( sport = :1025 or sport = :8025 )"],
        text=True, timeout=5, stderr=subprocess.DEVNULL).splitlines()
    ports = {}
    for line in listeners:
        match = re.fullmatch(r'LISTEN\s+\d+\s+\d+\s+127\.0\.0\.1:(1025|8025)\s+\S+\s+'
                             r'users:\(\("mailpit",pid=(\d+),fd=\d+\)\)', line.strip())
        require(match and match[1] not in ports, "Adresă sau proces Mailpit neașteptat.")
        ports[match[1]] = match[2]
    require(set(ports) == {"1025", "8025"} and len(set(ports.values())) == 1,
            "SMTP și interfața de verificare nu aparțin aceluiași proces.")
    proc = Path("/proc") / ports["1025"]
    binary = Path(__file__).resolve().parents[2] / ".local-dev" / "mailpit"
    expected = b"\0".join([bytes(binary), b"-l", b"127.0.0.1:8025", b"-s", b"127.0.0.1:1025", b""])
    # Quiet comparisons only. No argument or environment value enters Python or the audit.
    def status(*command, data=b""):
        return subprocess.run(command, input=data, timeout=5, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, env={"LC_ALL": "C"}).returncode

    require((proc / "exe").samefile(binary)
            and status("/usr/bin/cmp", "-s", "-", proc / "cmdline", data=expected) == 0
            and status("/usr/bin/grep", "-azqE", "^(MP_|MAILPIT_)", proc / "environ") == 1,
            "Pornirea Mailpit fără redirecționare nu este confirmată.")
    return proc


def mailpit():
    # The private Nest launcher separately checks SMTP on 127.0.0.1:1025.
    require(not qa.private_env(), "Modul fără Mailpit nu acceptă această probă.")
    proc = mailpit_process()
    info, webui = local.mail("info"), local.mail("webui")
    require(isinstance(info, dict) and info.get("Version") == "v1.27.8"
            and isinstance(webui, dict) and isinstance(webui.get("MessageRelay"), dict)
            and webui["MessageRelay"].get("Enabled") is False
            and not any(info.get(k) for k in ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled", "ForwardEnabled"))
            and proc == mailpit_process(), "Livrare exclusiv locală neconfirmată.")


def profile(client, user, address, name):
    first, last = name.split()
    require(re.fullmatch(r"[a-z0-9]+@qa\.test", address) and not qa.api._request(client, "/workspaces"),
            "Cont de probă neconfirmat.")
    qa.api._request(client, "/me", method="PATCH", csrf=qa.workspace.csrf(client),
                    body=dict(firstName=first, lastName=last))
    account = qa.api._request(client, "/me")["user"]
    require(account["id"] == user and account["email"] == address and account["firstName"] == first
            and account["lastName"] == last, "Identitatea sintetică diferă.")


def invite(owner, base, address, role, initial, client=None):
    team._local(c, w)
    mailpit()
    require(re.fullmatch(r"(coleg|irina)[0-9a-f]{10}@qa\.test", address)
            and qa.inbox(address) == initial, "Destinatar sau mesaje neașteptate.")
    sent = qa.api._request(owner, base + "/team-invitations", method="POST", expected=201,
                           csrf=qa.workspace.csrf(owner), body=dict(email=address, roleTemplate=role))
    require(sent["email"] == address and sent["role"] == role and sent["status"] == "pending"
            and base == "/workspaces/" + sent["workspaceId"] and sent["workspaceTitle"] == c.TITLE
            and sent["invitedByName"] == MEMBERS[0][0], "Invitație din alt context.")
    subject = "Invitație în " + c.TITLE
    current = qa.actions.wait_delivery(initial, subject, inbox=lambda: qa.inbox(address))
    identifier, = current.keys() - initial.keys()
    mail = qa.message(address, identifier, subject)
    token, = re.findall(r"(?<!\S)http://127\.0\.0\.1:3000/invitation\?token=([A-Za-z0-9_-]{43})(?=\s|$)", mail)
    # No link is opened. Only three of the four invitations are consumed.
    if client is None:
        require(address == INVITED and role == ROLE, "Altă invitație rămasă în așteptare.")
        return sent, current
    require(not qa.api._request(client, "/workspaces"), "Acces înainte de acceptare.")
    saved = qa.api._request(client, "/team-invitations/" + token + "/accept", method="POST",
                            expected=201, csrf=qa.workspace.csrf(client))
    require(base == "/workspaces/" + saved["workspaceId"], "Acceptare pentru alt eveniment.")
    return str(UUID(saved["membershipId"])), current


def prepare(owner):
    user, handle, stack = runner.current_fixture
    require(handle is owner, "Sesiune diferită.")
    profile(owner, user, local.EMAIL, MEMBERS[0][0])
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PLUS")
    require({"team.invite", "team.read", "team.remove"} <= grants, "Acces insuficient pentru invitații.")
    directory = lambda: qa.api._request(owner, base + "/members")
    initial = directory()
    root, = initial["members"]
    require(not initial["invitations"] and root["userId"] == user and root["email"] == local.EMAIL
            and root["role"] == "couple_owner" and root["status"] == "active" and root["name"] == MEMBERS[0][0],
            "Echipa nu aparține exclusiv probei.")
    members = [(owner, user, local.EMAIL, root["id"])]
    deliveries = {}

    def restored():
        after = directory()
        remaining, = after["members"]
        require(not after["invitations"] and remaining == dict(root, lastActiveAt=remaining["lastActiveAt"]),
                "Echipa după curățare diferă.")
        c.note("team-cleanup", ownerOnly=True, invitations=0)

    def remove(address, role, client=None, identity=None):
        # Also covers interruption between the POST and the membership readback.
        data = directory()
        require(any(row["id"] == root["id"] and row["userId"] == user and row["role"] == "couple_owner"
                    for row in data["members"]), "Proprietar diferit la curățare.")
        for row in data["invitations"]:
            if (row["email"] == address and row["role"] == role and row["status"] == "pending"
                    and base == "/workspaces/" + row["workspaceId"]):
                qa.api._request(owner, base + "/team-invitations/" + str(UUID(row["id"])), method="DELETE",
                                expected=204, csrf=qa.workspace.csrf(owner))
        if client is not None:
            for row in data["members"]:
                if (row["userId"] == identity != user and row["role"] == role and row["email"] == address
                        and row["status"] == "active"):
                    qa.api._request(owner, base + "/members/" + str(UUID(row["id"])), method="DELETE",
                                    expected=204, csrf=qa.workspace.csrf(owner))
            require(not qa.api._request(client, "/workspaces"), "Acces rămas după retragere.")

    stack.callback(restored)
    for name, role, _ in MEMBERS[1:]:
        mailpit()
        address = "coleg" + secrets.token_hex(5) + "@qa.test"
        client, identity, inbox = stack.enter_context(qa.new_account(address, "Test9" + secrets.token_hex(16)))
        require(identity not in {m[1] for m in members}, "Cont repetat.")
        profile(client, identity, address, name)
        stack.callback(remove, address, role, client, identity)
        member, deliveries[address] = invite(owner, base, address, role, inbox, client)
        members.append((client, identity, address, member))
    require(not qa.inbox(INVITED), "Adresă sintetică deja utilizată.")
    stack.callback(remove, INVITED, ROLE)
    pending, deliveries[INVITED] = invite(owner, base, INVITED, ROLE, {})

    def audit():
        data = directory()
        row, = data["invitations"]
        require(len(data["members"]) == 4 and row == pending and row["status"] == "pending"
                and datetime.fromisoformat(row["expiresAt"].replace("Z", "+00:00")) > datetime.now(timezone.utc),
                "Invitație modificată sau număr diferit de membri.")
        for member, (name, role, _), (client, identity, address, key) in zip(data["members"], MEMBERS, members):
            scoped = qa.api._request(client, base + "/bootstrap")["membership"]
            require(member["id"] == scoped["id"] == key and member["userId"] == identity
                    and member["name"] == name and member["email"] == address and member["status"] == "active"
                    and member["role"] == scoped["roleTemplate"] == role
                    and set(member["capabilities"]) == set(scoped["capabilities"]),
                    "Identitate, ordine sau acces diferit.")
        require(all(qa.inbox(address) == messages for address, messages in deliveries.items()),
                "Mesaje suplimentare pentru invitați.")
        w.assert_empty(owner, base)
        return [dict(member, lastActiveAt=None) for member in data["members"]]

    return pending["expiresAt"], audit


def expiry_labels(instant, zone):
    dt = datetime.fromisoformat(instant.replace("Z", "+00:00")).astimezone(ZoneInfo(zone))
    month = MONTHS[dt.month - 1]
    return {f"Colaborator din familie · Expiră la {dt.day} {month}{suffix} {dt.year} · {dt:%H:%M}"
            for suffix in ("", ".")}


def checked_tree(expiry):
    # Inspect the entire unfiltered hierarchy before recording even one pixel.
    nodes = local.snapshot()
    names = [name + (" (tu)" if i == 0 else "") for i, (name, _, _) in enumerate(MEMBERS)]
    initials = ["".join(word[0] for word in name.split()) for name, _, _ in MEMBERS]
    allowed = {"", "Echipă", c.TITLE, "Membri", "Înapoi", team.PENDING, INVITED, "I", *expiry, *ACTIONS,
               *names, *initials, *(role for _, _, role in MEMBERS)}
    require(nodes and all(n.get("package") == local.PKG and all(n.get(k, "") in allowed for k in
            ("text", "content-desc", "hint", "hint-text", "error", "state-description")) for n in nodes),
            "Altă fereastră sau text nepermis. Captură refuzată.")

    def one(value, key="text"):
        node, = [n for n in nodes if n.get(key) == value]
        return node

    bounds = lambda n: ui.bounds(n.attrib)
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    require(bounds(scroll) == (0, 0, 500, 1025) and not rotation.fields(nodes), "Profil sau formular diferit.")
    back = one("Înapoi", "content-desc")
    boxes = {"back": bounds(back), "page": bounds(one("Echipă")), "event": bounds(one(c.TITLE)),
             "members": bounds(one("Membri"))}
    require(boxes["page"][3] <= boxes["event"][1] and boxes["event"][3] <= boxes["members"][1],
            "Antet suprapus.")
    edge = boxes["members"][3]
    accepted = [back]
    for index, (_, role, label) in enumerate(MEMBERS):
        title, state = one(names[index]), one(label)
        row, = [n for n in nodes if n.get("clickable") == "true" and title in n.iter("node")]
        values = [n.get("text") for n in row.iter("node") if n.get("text")]
        require(values in ([names[index], label], [initials[index], names[index], label]),
                "Rol alăturat unui alt membru.")
        x, y, r, b = bounds(row)
        name_box, role_box = bounds(title), bounds(state)
        require(0 <= x < r <= 500 and edge <= y < b <= 1025 and min(r-x, b-y) >= 60
                and all(x <= a < right <= r and y <= top < bottom <= b for a, top, right, bottom in
                        (name_box, role_box)) and name_box[3] <= role_box[1], "Rând suprapus sau decupat.")
        boxes[role] = dict(row=bounds(row), name=name_box, label=role_box)
        edge = b
        accepted.append(row)
    status, = [n for n in nodes if n.get("text") in expiry]
    for key, node in (("pending", one(team.PENDING)), ("email", one(INVITED)), ("expiry", status)):
        x, top, r, bottom = bounds(node)
        require(0 <= x < r <= 500 and edge <= top < bottom < 1025, "Invitație decupată sau suprapusă.")
        boxes[key] = bounds(node)
        edge = bottom
    for label in ACTIONS:
        buttons = [n for n in nodes if n.get("text") == label]
        if buttons:
            button, = buttons
            boxes[label] = bounds(button)
            accepted.append(button)
    require(set(accepted) == {n for n in nodes if n.get("clickable") == "true"}
            and all(n.get("enabled") == n.get("focusable") == "true" for n in accepted),
            "Comandă străină sau indisponibilă.")
    return boxes


def capture(expires):
    zone = local.shell("getprop", "persist.sys.timezone").decode().strip()
    expiry = expiry_labels(expires, zone)
    w.wait_page("Echipă", c.TITLE, "Membri", team.PENDING, INVITED)
    require(ui.display() == DISPLAY, "Alt profil de afișare.")
    boxes = checked_tree(expiry)
    data = local.adb("exec-out", "screencap", "-p")
    require(checked_tree(expiry) == boxes, "Ecran schimbat în timpul capturii.")
    with Image.open(BytesIO(data)) as png:
        require(png.format == "PNG" and png.size == (500, 1055), "Altă dimensiune a capturii.")
        png.verify()
    with (c.target / "M095.png").open("xb") as file:
        file.write(data)
    c.note("team-screen", boxes=boxes, active=4, pending=1, initialActions=[
        k for k in ACTIONS if k in boxes and boxes[k][3] - boxes[k][1] >= 60])
    # Resend and revoke are additional commands absent from the reference.
    # Scroll to them if needed. Never trigger either action in this comparison.
    for label in ACTIONS:
        node = c.controls(label)
        x, y, r, b = ui.bounds(node.attrib)
        require(node.get("enabled") == node.get("focusable") == node.get("clickable") == "true"
                and 0 <= x < r <= 500 and 0 <= y < b <= 1025 and min(r-x, b-y) >= 60,
                "Comandă neaccesibilă sau mai mică de 48 dp.")
        c.note("reachable", action=label, bounds=(x, y, r, b))


def exercise(owner):
    c.step("M095 · patru membri sintetici și o invitație locală")
    team._local(c, w)
    require(ui.display() == DISPLAY and ui.PKG == local.PKG and ui.SERIAL == local.SERIAL,
            "Profil localQa diferit.")
    expires, audit = prepare(owner)
    before = audit()
    c.step("M095 · comparație cu planșa la 500 × 1055")
    c.sign_in(expected="Evenimentele mele")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click(c.TITLE)
    w.home()
    w.enter_more(c.TITLE, "Echipă")
    c.click("Echipă")
    capture(expires)
    c.back()
    w.more()
    require(audit() == before, "Echipa s-a schimbat după afișare.")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()
    c.note("verified-before-cleanup", logout=True, teamUnchanged=True, localInvitations=4)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        mailpit()
        runner.run(exercise, 1055)
        require(any(r["event"] == "team-cleanup" for r in c.diagnostics)
                and any(r["event"] == "test-plan" and r["mode"] == "finish" for r in c.diagnostics),
                "Curățarea nu este confirmată.")
        print("PASS M095 · patru membri, o invitație în așteptare și revenire la proprietar.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M095", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
