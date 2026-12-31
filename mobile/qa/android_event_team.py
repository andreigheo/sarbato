"""M202–M204 · a fresh viewer on the current private event, Home to Home."""
import json
import re
import secrets
from urllib.request import Request
from uuid import UUID


ROLE = "Vizualizator"
INVITE = "Invită un coleg"
SEND = "Trimite invitația"
PENDING = "Invitații în așteptare"
KINDS = {"wedding", "baptism", "birthday", "corporate", "conference", "anniversary",
         "private_party", "festival", "fundraiser", "other"}


def _local(c, w):
    # android-login-membership.cjs validates local SMTP on 127.0.0.1:1025 before
    # yielding this API. Never create another runner, mail transport or ADB mapping.
    qa = w.qa
    host, port = c.rotation.API
    c.require(c is w.tour and c.qa is qa and qa.actions.rotation is c.rotation
              and c.local.PKG == "ro.sarbato.mobile.localqa" and c.rotation._verified_height == 1055
              and host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1"
              and not qa.private_env() and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", c.local.EMAIL),
              "M202 — profilul privat cu Mailpit nu este confirmat.")
    routes = [line.split()[-2:] for line in c.local.adb("reverse", "--list").splitlines()
              if line.split()[-2:-1] == [b"tcp:4000"]]
    c.require(routes == [[b"tcp:4000", f"tcp:{port}".encode()]], "M202 — altă instanță pe telefon.")
    info = c.local.mail("info")
    c.require(isinstance(info, dict) and info and not any(info.get(k) for k in
              ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled", "ForwardEnabled")),
              "M202 — livrarea exclusiv locală nu este confirmată.")


def _capture(c, name, nodes):
    # Only the empty form and the owner-only team page are eligible for evidence.
    c.require(nodes and not any(marker in n.get(key, "") for n in nodes
              for key in ("text", "content-desc", "hint") for marker in ("@", "token=", "://")),
              "M202 — captură oprită pentru protejarea datelor contului.")
    c.capture(name, 1055)


def _denied(qa, viewer, path):
    with viewer.open(Request(qa.api._BASE + path), timeout=12) as response:
        body = json.load(response)
        qa.require(response.status == 403 and body.get("code") == "FORBIDDEN" and "data" not in body,
                   "M203 — răspuns nepermis pentru vizualizator.")


def _invite(c, w, base, directory, viewer, address, initial):
    qa = w.qa
    w.enter_more(c.TITLE, "Echipă")
    c.click("Echipă")
    w.wait_page("Echipă", c.TITLE, "Membri", INVITE)
    c.click(INVITE)
    nodes = w.wait_page(INVITE, c.TITLE, "Email", ROLE)
    _capture(c, "M202-empty", nodes)
    address_field, = c.rotation.fields(nodes)
    x, y, right, bottom = map(int, re.findall(r"-?\d+", address_field.get("bounds")))
    c.note("team-email", bounds=[x, y, right, bottom])
    c.require(0 <= x < right <= 500 and 0 <= y < bottom <= 1025
              and min(right - x, bottom - y) >= 60 and address_field.get("clickable") == "true",
              "M202 — câmpul de email este decupat sau sub 48 dp.")
    c.fill("Email", address)
    selector, = [n for n in c.rotation.snapshot() if n.get("class") == "android.widget.Spinner"]
    c.require(any(n.get("text") == ROLE for n in selector.iter("node")), "M202 — rol inițial diferit.")
    c.click("Verifică accesul")
    nodes = w.wait_page("Permisiuni")
    group, = [n for n in nodes if n.get("content-desc") == "Participanți · Doar citire · Extinde"]
    c.rotation.tap(group)
    option = c.controls("Vezi lista")
    c.require(option.get("checked") == option.get("checkable") == "true", "M203 — drept inițial incorect.")
    c.rotation.tap(option)
    c.require(c.controls("Vezi lista").get("checked") == "false", "M203 — drept rămas selectat.")

    def confirm():
        c.click(SEND)
        nodes = c.screen("Anulează", "Button")
        c.require(any(n.get("text", "").strip().splitlines() ==
                      [address, ROLE + " · " + c.TITLE, "Retrage · Vezi lista"] for n in nodes),
                  "M203 — destinație, eveniment sau excepții diferite.")

    confirm()
    c.dialog_button("Anulează")
    c.require(not directory()["invitations"] and qa.inbox(address) == initial, "M202 — anularea a trimis mesaj.")
    confirm()
    _local(c, w)
    c.dialog_button(SEND)
    w.wait_page("Echipă", c.TITLE, PENDING)
    pending = directory()
    row, = pending["invitations"]
    c.require(len(pending["members"]) == 1 and row["email"] == address and row["role"] == "viewer"
              and row["status"] == "pending" and base == "/workspaces/" + row["workspaceId"]
              and not qa.api._request(viewer, "/workspaces"), "M202 — invitație sau acces prematur.")
    subject = "Invitație în " + c.TITLE
    messages = qa.actions.wait_delivery(initial, subject, inbox=lambda: qa.inbox(address))
    message_id, = messages.keys() - initial.keys()
    mail = qa.message(address, message_id, subject)
    token, = re.findall(r"(?<!\S)http://127\.0\.0\.1:3000/invitation\?token=([A-Za-z0-9_-]{43})(?=\s|$)", mail)
    # Never open the link, log it or transfer it to Android.
    accepted = qa.api._request(viewer, "/team-invitations/" + token + "/accept",
                               method="POST", expected=201, csrf=qa.workspace.csrf(viewer))
    c.require(base == "/workspaces/" + accepted["workspaceId"], "M202 — invitație pentru alt eveniment.")
    c.note("team-invite", cancelled=True, pending=True, messages=1, accepted=True)
    return str(UUID(accepted["membershipId"])), messages


def _reopen(c, w, *markers):
    c.back()
    w.more(c.TITLE, "Echipă")
    c.click("Echipă")
    return w.wait_page("Echipă", c.TITLE, "Membri", *markers)


def _cleanup(qa, owner, base, address, user):
    # Failure only. Never remove the owner, another member, or another pending invitation.
    directory = qa.api._request(owner, base + "/members")
    for row in directory["invitations"]:
        if (row["email"] == address and row["status"] == "pending" and row["role"] == "viewer"
                and base == "/workspaces/" + row["workspaceId"]):
            qa.api._request(owner, base + "/team-invitations/" + str(UUID(row["id"])),
                            method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
    for row in directory["members"]:
        if row["email"] == address and row["userId"] == user and row["status"] == "active" and row["role"] == "viewer":
            qa.api._request(owner, base + "/members/" + str(UUID(row["id"])),
                            method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))


def check(c, w, kind, owner, base):
    c.require(kind in KINDS, "M202 — tip de eveniment necunoscut.")
    c.step("M202 · " + kind + " · vizualizator nou prin Mailpit local")
    _local(c, w)
    qa, require = w.qa, c.require
    w.home()
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + str(UUID(event["id"])) and event["title"] == c.TITLE
            and event["eventType"] == kind and event["role"] == "couple_owner" and event["status"] == "active"
            and {"team.read", "team.invite", "team.remove", "task.read", "guest.read"} <= set(event["capabilities"]),
            "M202 — tip, rol sau eveniment incorect.")

    def directory():
        return qa.api._request(owner, base + "/members")

    before = directory()
    actor, = before["members"]
    require(actor["email"] == c.local.EMAIL and actor["role"] == "couple_owner" and not before["invitations"],
            "M202 — echipa inițială nu aparține exclusiv probei.")
    tasks = qa.api._request(owner, base + "/tasks")
    require(not tasks.get("nextCursor"), "M202 — lista de sarcini nu încape într-o singură citire.")
    address = "coleg" + secrets.token_hex(6) + "@qa.test"
    with qa.new_account(address, "Test9" + secrets.token_hex(16)) as (viewer, user, initial):
        require(user != actor["userId"] and not qa.api._request(viewer, "/workspaces"), "M202 — cont deja folosit.")
        try:
            membership, mail = _invite(c, w, base, directory, viewer, address, initial)
            c.step("M203 · " + kind + " · sarcini în citire, participanți și echipă refuzate")
            scope = qa.api._request(viewer, base + "/bootstrap")
            member = scope["membership"]
            grants = set(member["capabilities"])
            data = directory()
            row, = [r for r in data["members"] if r["userId"] == user]
            require(len(data["members"]) == 2 and not data["invitations"] and row["email"] == address
                    and row["status"] == "active" and row["id"] == member["id"] == membership
                    and row["role"] == member["roleTemplate"] == "viewer" and set(row["capabilities"]) == grants
                    and scope["workspace"]["id"] == event["id"] and scope["workspace"]["eventType"] == kind
                    and {"workspace.read", "task.read"} <= grants
                    and not grants.intersection({"guest.read", "guest.write", "task.write", "task.assign",
                                                 "team.read", "team.invite", "team.update_role", "team.remove"}),
                    "M203 — drepturi efective sau identitate greșite.")
            visible = qa.api._request(viewer, base + "/tasks")
            require([r["id"] for r in visible["items"]] == [r["id"] for r in tasks["items"]],
                    "M203 — sarcini diferite la vizualizator.")
            for path in ("/guests", "/members"):
                _denied(qa, viewer, base + path)
            c.note("viewer-access", role="viewer", tasks=len(tasks["items"]), guests=403, members=403)

            c.step("M204 · " + kind + " · retragere fără reatribuirea sarcinilor")
            nodes = _reopen(c, w, ROLE)
            c.rotation.tap(c.rotation.label(nodes, ROLE))
            nodes = w.wait_page("Drepturi în echipă", c.TITLE)
            require(any(n.get("text") == address for n in nodes), "M204 — alt coleg selectat.")
            c.click("Revocă accesul")
            w.wait_page("Retragi accesul?", c.TITLE, "Sarcini active vizibile · 0")
            c.click("Retrage accesul")
            dialog = c.screen("Anulează", "Button")
            require(any(n.get("text") == address + " va pierde accesul la " + c.TITLE + "." for n in dialog),
                    "M204 — confirmarea nu identifică exact membrul și evenimentul.")
            c.dialog_button("Retrage")
            w.wait_page("Echipă", c.TITLE, "Membri", INVITE)
            nodes = _reopen(c, w, INVITE)
            restored = directory()
            remaining, = restored["members"]
            # /members reports the most recently active session, including our own reads.
            require(not any(n.get("text") in (ROLE, PENDING, address) for n in nodes)
                    and not restored["invitations"] and remaining == dict(actor, lastActiveAt=remaining["lastActiveAt"])
                    and not qa.api._request(viewer, "/workspaces"),
                    "M204 — revocarea nu persistă.")
            _capture(c, "M204-restored", nodes)
            for path in ("/bootstrap", "/tasks"):
                _denied(qa, viewer, base + path)
            require(qa.inbox(address) == mail, "M204 — livrare suplimentară.")
        except (Exception, SystemExit):
            _cleanup(qa, owner, base, address, user)
            raise

    c.back()
    w.more(c.TITLE, "Echipă")
    c.back()
    w.home()
    require(qa.api._request(owner, "/workspaces") == [event] and qa.api._request(owner, base + "/tasks") == tasks,
            "M204 — eveniment sau sarcini modificate.")
    c.note("event-team", kind=kind, revoked=True, bootstrap=403, tasksAfterRemoval=403,
           ownerOnly=True, tasksUnchanged=True, returnedHome=True)
