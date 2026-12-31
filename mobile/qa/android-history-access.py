#!/usr/bin/env python3
"""M096 · android-history-access.py OUTPUT · localQa 500×1055, fără capturi."""
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import select
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request
from uuid import UUID
from xml.etree import ElementTree

sys.dont_write_bytecode = True
from android_resume_inflight import _relay

spec = spec_from_file_location("access", Path(__file__).with_name("android-notifications-access.py"))
access = module_from_spec(spec)
spec.loader.exec_module(access)
fixture, c, w, qa, require = access.fixture, access.c, access.w, access.qa, access.require
local, login, rotation, team = access.local, access.login, access.rotation, access.team
READ, RESTRICTED = "task.read", "task.read_private"
PRIVATE, PUBLIC, CURRENT = "AtelierRezervatQA", "IntrareInitialaQA", "IntrareActualaQA"
ALL = "/activity?limit=50"
PLANNING = ALL + "&category=planning"
CREATED, OPEN = "Sarcină creată", "Deschide sarcina"
DENIED, SAME = "Sarcina nu mai este disponibilă.", "Vezi aceeași categorie"


def hidden(nodes, *extra):
    require(nodes and not any(marker.casefold() in n.get(key, "").casefold()
            for n in nodes for key in ("text", "content-desc", "state-description", "hint", "error")
            for marker in (PRIVATE, PUBLIC, "Task creat:", "Task actualizat:", *extra)),
            "M096 — sumar brut, titlu privat sau comandă nepermisă.")


def tasks(owner, base, cleanup):
    saved = {}
    require(not qa.api._request(owner, base + "/tasks")["items"], "M096 — sarcini anterioare.")

    def remove(path):
        current = qa.api._request(owner, path)
        expected = saved[path]
        # A committed rename may have lost its HTTP response.
        renamed = expected["title"] == PUBLIC and current["title"] == CURRENT
        require(current["id"] == expected["id"] and current["isPrivate"] == expected["isPrivate"]
                and current["assigneeMembershipId"] is None and (current == expected or
                (renamed and current["version"] == expected["version"] + 1)),
                "M096 — sarcină sau versiune incertă la curățare.")
        headers = {"If-Match": str(current["version"]), "X-CSRF-Token": qa.workspace.csrf(owner)}
        with owner.open(Request(qa.api._BASE + path, method="DELETE", headers=headers), timeout=12) as response:
            require(response.status == 200 and json.load(response)["data"]["deleted"], "M096 — ștergere refuzată.")
        c.note("task-cleanup", deleted=True)

    for title in (PUBLIC, PRIVATE):
        task = access.notices.create(owner, base + "/tasks", dict(title=title, isPrivate=title == PRIVATE))
        path = base + "/tasks/" + str(UUID(task["id"]))
        require(path not in saved and task["title"] == title and task["assigneeMembershipId"] is None
                and task["isPrivate"] == (title == PRIVATE), "M096 — date inițiale diferite.")
        saved[path] = task
        cleanup.callback(remove, path)
        require(qa.api._request(owner, path) == task, "M096 — sarcina nu a fost recitită identic.")
    return saved


def rename(owner, saved, path):
    original = saved[path]
    require(original["title"] == PUBLIC and not original["isPrivate"]
            and qa.api._request(owner, path) == original, "M096 — control public schimbat.")
    request = Request(qa.api._BASE + path, method="PATCH", data=json.dumps(dict(title=CURRENT)).encode(),
                      headers={"Content-Type": "application/json", "If-Match": str(original["version"]),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "M096 — actualizarea controlului public a eșuat.")
    fresh = qa.api._request(owner, path)
    require(fresh == dict(original, title=CURRENT, version=original["version"] + 1, updatedAt=fresh["updatedAt"]),
            "M096 — alte date modificate la redenumire.")
    saved[path] = fresh


def verify_denial(partner, path, status):
    with partner.open(Request(qa.api._BASE + path), timeout=12) as response:
        error = json.load(response)
        require(response.status == status and error.get("code") == {404: "NOT_FOUND", 403: "FORBIDDEN"}[status]
                and "data" not in error and all(text not in json.dumps(error) for text in (PRIVATE, PUBLIC, CURRENT)),
                "M096 — refuzul fișei nu protejează titlul.")


def projection(owner, partner, base, saved, actor):
    # Wait for the real worker. Keep the two task IDs in the service's own
    # chronological order to distinguish otherwise identical Android rows.
    deadline = monotonic() + 40
    ids = {task["id"] for task in saved.values()}

    def rows(client, route):
        page = qa.api._request(client, base + route)
        require(not page.get("nextCursor"), "M096 — altă pagină de activitate neașteptată.")
        return [r for r in page["items"] if r["category"] == "planning" and r["action"] == "task_created"]

    while True:
        projected = rows(owner, PLANNING)
        if {r["entityId"] for r in projected} == ids:
            break
        require(monotonic() < deadline, "M096 — activitatea sarcinilor nu a fost proiectată.")
        sleep(.7)
    items = rows(partner, ALL)
    require(len(items) == 2 and items == rows(partner, PLANNING)
            and [r["id"] for r in items] == [r["id"] for r in projected]
            and all(r["entityType"].lower() == "task" and r["actorMembershipId"] == actor
                    and r["actorName"] and "@" not in r["actorName"] for r in items),
            "M096 — alte evenimente, tipuri sau autori la recitirea istoricului.")
    by_id = {r["entityId"]: r for r in items}
    private, = [task for task in saved.values() if task["isPrivate"]]
    exposed = PRIVATE in by_id[private["id"]]["summary"]
    c.note("service-projection", privateTaskDetail=404, historyStatus=200,
           privateTitleInSummary=exposed, categoryChecked=True)
    if exposed:
        print("M096 · Serviciul include titlul privat în istoric deși fișa refuză accesul.", flush=True)
    return items


def android(base, rows, public, private, update, withdraw):
    identity = rotation.activity()
    with _relay(c, qa) as listener:
        def listing(route):
            qa.actions.exchange(listener, "GET", base[1:] + route, 200)
            nodes = w.wait_page("Activitate", c.TITLE, *(("Planificare", "Toate categoriile") if route == PLANNING else ()))
            hidden(nodes, CURRENT, OPEN)
            links = [n for n in nodes if n.get("clickable") == "true"
                     and any(x.get("text") == CREATED for x in n.iter("node"))]
            require(len(links) == len(rows) and rotation.activity() == identity, "M096 — fișe generice absente.")
            targets = {}
            for row, link in zip(rows, links):
                x, y, right, bottom = map(int, re.findall(r"-?\d+", link.get("bounds")))
                require(link.get("enabled") == "true" and min(right-x, bottom-y) >= 60
                        and 0 <= x < right <= 500 and 0 <= y < bottom <= fixture.HEIGHT - 30
                        and any(re.fullmatch(re.escape(row["actorName"]) + r" · \d\d:\d\d", child.get("text", ""))
                                for child in link.iter("node")), "M096 — rând, actor sau oră incorectă.")
                targets[base + "/tasks/" + row["entityId"]] = link
            qa.actions.quiet(listener)
            return targets

        def inspect(link, path, status):
            rotation.tap(link)
            require(select.select([listener], [], [], 12)[0] and rotation.activity() == identity,
                    "M096 — nu s-a verificat fișa sarcinii.")
            raw = local.adb("exec-out", "uiautomator dump --windows /dev/stdout | cat")
            xml = re.search(rb"<displays\b.*?</displays>", raw, re.S)
            require(xml, "M096 — ferestre inaccesibile.")
            pending = [n for n in ElementTree.fromstring(xml[0]).iter("node") if n.get("package") == local.PKG]
            hidden(pending, CURRENT, OPEN)
            require({"Se verifică…", "Activitate", CREATED} <= {n.get("text") for n in pending},
                    "M096 — dialogul și activitatea de dedesubt nu apar împreună.")
            qa.actions.exchange(listener, "GET", path[1:], status)
            nodes = w.wait_page("Detalii activitate", SAME)
            if status == 200:
                hidden(nodes, DENIED)
                require(any(n.get("text") == CURRENT for n in nodes) and c.visible_control(nodes, OPEN) is not None,
                        "M096 — titlul curent ori comanda autorizată lipsește.")
            else:
                hidden(nodes, CURRENT, OPEN)
                require(any(n.get("text") == DENIED for n in nodes), "M096 — refuzul nu a fost explicat.")
            qa.actions.quiet(listener)
            c.note("android-detail", taskStatus=status, privateTitle=False, currentTitle=status == 200,
                   canOpen=status == 200, hiddenWhileChecking=True)

        try:
            c.step("M096 · sarcină privată ascunsă în listă și refuzată la deschidere")
            c.click("Activitate")
            inspect(listing(ALL)[private], private, 404)
            c.step("M096 · activitatea din Planificare și titlul actual al sarcinii publice")
            c.click(SAME)
            visible = listing(PLANNING)
            update()
            inspect(visible[public], public, 200)
            c.back()
            visible = listing(PLANNING)
            c.step("M096 · retragerea citirii sarcinilor cu istoricul deschis")
            withdraw()
            inspect(visible[public], public, 403)
            c.back()
            listing(PLANNING)
            c.back()
            listing(ALL)
            c.back()
            w.more()
            qa.actions.quiet(listener)
        except (Exception, SystemExit, KeyboardInterrupt):
            login.stop_localqa()
            raise
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def exercise(owner, owner_id, partner, user, initial):
    c.step("M096 · proprietar și coorganizator fără drept general asupra sarcinilor private")
    with ExitStack() as cleanup:
        membership = messages = actor = None

        def invite(base):
            nonlocal membership, messages, actor
            directory = qa.api._request(owner, base + "/members")
            root, = directory["members"]
            account = qa.api._request(partner, "/me")["user"]
            require(not directory["invitations"] and root["userId"] == owner_id != user
                    and root["role"] == "couple_owner" and root["status"] == "active"
                    and account["id"] == user and root["email"] != local.EMAIL == account["email"],
                    "M096 — alte conturi inițiale.")
            actor = root["id"]
            cleanup.callback(lambda: fixture.cleanup_failed_invite(
                owner, partner, base, root, local.EMAIL, user, membership))
            membership, messages = team.invite(owner, partner, user, base, initial)
            return partner

        base, rights = w.prepare(owner, draft_author=invite)
        require({"workspace.read", "team.update_role", "team.remove", "task.write", "task.delete", READ} <= rights,
                "M096 — drepturi insuficiente pentru pregătire și curățare.")

        def effective():
            directory = qa.api._request(owner, base + "/members")
            member, = [r for r in directory["members"] if r["id"] == membership]
            grants = fixture.grants(partner, base, membership)
            require(len(directory["members"]) == 2 and not directory["invitations"]
                    and member["userId"] == user and member["email"] == local.EMAIL
                    and member["role"] == team.ROLE and member["status"] == "active"
                    and set(member["capabilities"]) == grants and "workspace.read" in grants
                    and qa.inbox(local.EMAIL) == messages, "M096 — apartenență, drepturi sau mesaje diferite.")
            return member["version"], grants

        version, initial_grants = effective()
        require({READ, RESTRICTED} <= initial_grants, "M096 — acces inițial diferit.")

        def restrict(delta, denied):
            require(effective() == (version + delta - 1, initial_grants - set(denied[:-1])),
                    "M096 — drepturi modificate înaintea probei.")
            result = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                                     csrf=qa.workspace.csrf(owner), body={"version": version + delta - 1,
                                     "capabilityOverrides": [dict(capability=key, effect="deny") for key in denied]})
            require(result["id"] == membership and result["userId"] == user and effective() ==
                    (version + delta, initial_grants - set(denied)), "M096 — alte drepturi modificate.")

        # Enter the event before either title exists. A cached role or the
        # dashboard cannot supply the private title during this history test.
        c.sign_in(expected="Evenimentele mele")
        w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
        c.click(c.TITLE)
        w.home()
        w.enter_more()
        restrict(1, (RESTRICTED,))
        saved = tasks(owner, base, cleanup)
        public, private = saved
        listed, = qa.api._request(partner, base + "/tasks")["items"]
        require(listed["id"] == saved[public]["id"] and qa.api._request(partner, public) == saved[public],
                "M096 — filtrele sarcinilor nu corespund drepturilor.")
        verify_denial(partner, private, 404)
        rows = projection(owner, partner, base, saved, actor)

        def update():
            rename(owner, saved, public)
            require(qa.api._request(partner, public) == saved[public], "M096 — control public inaccesibil.")

        def withdraw():
            restrict(2, (RESTRICTED, READ))
            verify_denial(partner, public, 403)

        android(base, rows, public, private, update, withdraw)
        require(effective() == (version + 2, initial_grants - {RESTRICTED, READ})
                and all(qa.api._request(owner, path) == task for path, task in saved.items()),
                "M096 — alte schimbări de date sau acces.")
        w.assert_empty(owner, base)
        c.note("verified-before-cleanup", logout=True, eventRetained=True, androidWrites=0, exports=0)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(not qa.private_env() and qa.actions.rotation is rotation and fixture.HEIGHT == 1055
                and local.SERIAL == "emulator-5580" and local.PKG == "ro.sarbato.mobile.localqa",
                "M096 — profil local incorect.")
        info = local.mail("info")
        require(info and not any(info.get(k) for k in ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled",
                                                       "ForwardEnabled")), "M096 — Mailpit local neconfirmat.")
        fixture.exercise = exercise
        fixture.run()
        print("PASS M096 Android · titlul privat ascuns, titlul public recitit, refuzurile verificate.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M096", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
