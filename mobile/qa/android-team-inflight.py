#!/usr/bin/env python3
"""M204 · livrare întârziată a răspunsului real după preluarea unei sarcini."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import sys
from time import monotonic
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_profiles import _layout as ui
from android_resume_inflight import _relay, _turn

spec = spec_from_file_location("partial", Path(__file__).with_name("android-team-partial.py"))
p = module_from_spec(spec)
spec.loader.exec_module(p)
m, c, qa, rotation, require = p.m, p.c, p.qa, p.rotation, p.require
BASE = ("500x1057", "200", "1.0", "no", False)
TAKE = "Preiau sarcinile bifate"
CHECK = "Verifică echipa"
RESULT = "Verifică rezultatul"


def prepare_panel():
    m.open_team()
    m.open_member()
    m.press("Revocă accesul")
    nodes = c.screen("Sarcini active vizibile · 1")
    labels = {n.get("text") for n in nodes}
    require({c.TITLE, m.COLLEAGUE, "Retragi accesul?", TAKE} <= labels
            and not {"Alege alt responsabil", "Reatribuie selecția"}.intersection(labels)
            and not any(n.get("class") == "android.widget.Spinner" for n in nodes)
            and [n.get("text") for n in nodes if n.get("class") == "android.widget.CheckBox"] == [m.TASK],
            "Panoul nu oferă preluarea unicei sarcini de către proprietar.")
    rotation.tap(m.checked(m.TASK, False))
    m.checked(m.TASK, True)
    m.capture("M204-inflight-selected")
    m.press(TAKE)
    nodes = c.screen("Reatribui sarcinile?")
    require(any(n.get("text", "").startswith(f"{m.TASK} → {p.RECIPIENT}\n") for n in nodes)
            and any(n.get("resource-id") == "android:id/button1" and n.get("enabled") == "true"
                    and n.get("text", "").casefold() == "reatribuie" for n in nodes),
            "Rezumatul transferului nu corespunde.")
    m.capture("M204-inflight-confirm")


def read(listener, route, name):
    qa.actions.exchange(listener, "GET", route.lstrip("/"), 200)
    c.note("android-read", resource=name, status=200)


def access(listener, base):
    read(listener, "/workspaces", "events")
    read(listener, "/me", "account")
    read(listener, base + "/bootstrap", "access")


def turn_during_transfer(listener, owner, base, task, recipient):
    original = rotation.activity()
    route = p.path(base, task)
    c.dialog_button("Reatribuie")
    read(listener, route, "task-before")
    read(listener, base + "/members", "team-before")
    read(listener, "/auth/csrf", "csrf")
    client, peer = listener.accept()
    with client:
        started = monotonic()
        reply = bytearray()

        # Reuse the exact request, If-Match, payload and Nest response checks from
        # the partial transfer. Only the return bytes wait here, entirely in RAM.
        class Held:
            def __init__(self):
                self.makefile = client.makefile
                self.settimeout = client.settimeout
                self.sendall = reply.extend

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

        saved = p.forward_assignment(SimpleNamespace(accept=lambda: (Held(), peer)), route, task, recipient)
        require(qa.api._request(owner, route) == saved and rotation.activity() == original,
                "Transferul nu este salvat înaintea rotirii.")
        c.note("patch-held", status=200, before=task["version"], after=saved["version"], ownerVerified=True)
        rotated = _turn(c, original, "1057x500")
        # The new activity refreshes access independently. Keep the original
        # response pending to separate these reads from the old worker's GET.
        access(listener, base)
        elapsed = monotonic() - started
        require(elapsed < 11 and not select.select([client, listener], [], [], 0)[0],
                "Conexiune întreruptă, reluare neașteptată sau livrare prea târzie.")
        client.sendall(reply)
        c.note("patch-released", elapsedMs=round(elapsed * 1000), afterRecreation=True)
    read(listener, route, "task-after")
    return rotated, saved


def neutral(listener, activity, landscape):
    qa.actions.quiet(listener)
    nodes = c.screen(RESULT)
    forbidden = ("@", "token=", "://", m.TASK, p.RECIPIENT, TAKE, "Retrage accesul", "Revocă accesul",
                 "Reatribui sarcinile?", "Sarcini active vizibile", "Drepturi în echipă", "Retragi accesul?")
    require(rotation.activity() == activity and any("modificare în echipă" in n.get("text", "") for n in nodes)
            and not any(marker in n.get(key, "") for marker in forbidden for n in nodes
                        for key in ("text", "content-desc", "hint"))
            and not any(n.get("class") in ("android.widget.CheckBox", "android.widget.Spinner") for n in nodes),
            "Datele sau acțiunile din panou au reapărut după rotire.")
    control, = [n for n in nodes if n.get("text") == CHECK and n.get("class") == "android.widget.Button"]
    require(control.get("clickable") == control.get("enabled") == "true", "Verificarea echipei e indisponibilă.")
    if landscape:
        ui.capture(c.target / "M204-inflight-landscape.png", 1057, 500)
    else:
        m.target(control, CHECK)
        m.capture("M204-inflight-restored")
    qa.actions.quiet(listener)
    c.note("neutral", landscape=landscape, replay=False)


def interrupted(listener, owner, base, task, recipient):
    try:
        rotated, saved = turn_during_transfer(listener, owner, base, task, recipient)
        neutral(listener, rotated, True)
        portrait = _turn(c, rotated, BASE[0])
        access(listener, base)
        neutral(listener, portrait, False)
    finally:
        if ui.display()[0] != BASE[0]:
            ui.shell("wm", "size", BASE[0])
            c.sleep(2)
        require(ui.display() == BASE, "Profilul inițial nu a revenit.")
    c.step("M204 · recitirea explicită a echipei fără alt transfer")
    m.press(CHECK)
    read(listener, base + "/members", "team-after")
    nodes = c.screen("Membri")
    require({"Echipă", c.TITLE, m.ROLE, "Proprietar"} <= {n.get("text") for n in nodes}
            and not any(n.get("text") in (RESULT, TAKE, m.TASK) for n in nodes), "Echipă incompletă după revenire.")
    m.capture("M204-inflight-team")
    qa.actions.quiet(listener)
    c.note("android-transfer", patches=1, revocations=0, explicitTeamRead=True)
    return saved


def exercise(owner, owner_id, viewer, port):
    c.step("M204 · o singură sarcină publică atribuită vizualizatorului")
    require(ui.display() == BASE and ui.SERIAL == p.local.SERIAL and ui.PKG == p.local.PKG,
            "Profil de rotire incorect.")
    colleague, viewer_id, _ = viewer
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    root = qa.api._request(owner, base + "/bootstrap")["membership"]
    require({"team.invite", "team.remove", "task.read", "task.write", "task.assign"} <= set(root["capabilities"])
            and owner_id != viewer_id and not qa.api._request(owner, base + "/tasks")["items"],
            "Acces sau eveniment inițial diferit.")
    member, _ = p.t.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require("task.read" in member["capabilities"] and not {"task.write", "team.remove"}.intersection(
        member["capabilities"]), "Colegul nu este vizualizator.")
    task = p.write_fixture(owner, base, dict(title=m.TASK, assigneeMembershipId=member["id"]))

    def verify(expected):
        data = qa.api._request(owner, base + "/members")
        require(len(data["members"]) == 2 and not data["invitations"], "Echipa s-a schimbat.")
        versions = []
        for client, user, email, role, original in (
                (owner, owner_id, p.local.EMAIL, "couple_owner", root),
                (colleague, viewer_id, m.COLLEAGUE, "viewer", member)):
            active = qa.api._request(client, base + "/bootstrap")["membership"]
            require(active["id"] == original["id"] and set(active["capabilities"]) == set(original["capabilities"]),
                    "Drepturile efective s-au schimbat.")
            versions.append(p.t.check_member(data, user, email, role, active))
            page = qa.api._request(client, base + "/tasks")
            row, = page["items"]
            detail = qa.api._request(client, p.path(base, task))
            keys = ("id", "title", "assigneeMembershipId", "version", "status", "isPrivate")
            require(not page.get("nextCursor") and all(row[k] == detail[k] == expected[k] for k in keys)
                    and (client is not owner or detail == expected), "Sarcină diferită în listă sau detalii.")
        c.note("readback", membershipVersions=versions, taskVersion=expected["version"],
               assignedToOwner=expected["assigneeMembershipId"] == root["id"], viewerActive=True)
        return versions

    initial = verify(task)
    with rotation.reverse(port):
        c.sign_in("Evenimentele mele")
        prepare_panel()
        c.step("M204 · rotire după salvare și înaintea livrării răspunsului")
        with _relay(c, qa) as listener:
            saved = interrupted(listener, owner, base, task, root["id"])
            require(saved["version"] == task["version"] + 1 and saved["assigneeMembershipId"] == root["id"]
                    and verify(saved) == initial, "Transfer sau apartenențe diferite după recitire.")
            qa.actions.quiet(listener)
        c.back()
        c.screen("Mai mult")
        c.click("Schimbă evenimentul")
        c.screen("Evenimentele mele")
        c.click("Deconectare")
        p.login.welcome()
        p.login.qa.no_saved_session()
        require(verify(saved) == initial, "Starea nu s-a păstrat după deconectare.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-inflight.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    p.exercise = exercise
    try:
        p.run()
        print("PASS M204 · răspuns întârziat, un transfer, pagină neutră și acces păstrat.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
