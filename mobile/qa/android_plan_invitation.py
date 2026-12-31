"""M050 · două etape încheiate, cu și fără o schiță privată Bujor."""
import json
import re
from io import BytesIO
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID, uuid4

from PIL import Image, ImageChops


CONTINUE = "Continuă etapa"
EDIT = "Continuă editarea"


def _finish_two(p, owner, base, plan, before):
    c, qa, require = p.c, p.qa, p.require
    c.step("M050 · verificarea planului privat înainte de închiderea primelor două etape")
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + str(UUID(event["id"])) and event["title"] == c.TITLE
            and event["eventType"] == "wedding" and event["status"] == "active"
            and event["role"] == "couple_owner" and {"task.write", "timeline.write", "task.read",
                "invitation.read", "invitation.write"} <= set(event["capabilities"]),
            "M050 — alt eveniment sau acces incomplet.")

    def read(path):
        return qa.api._request(owner, base + path)

    timeline = read("/timeline")
    phases = timeline["phases"]
    first, original = before
    proposal, = read("/plan-proposals")["items"]
    require(proposal["id"] == plan[0] and proposal["status"] == "applied"
            and len(phases) == len(plan[1]) == 5 and first == phases[0]
            and [phase["title"] for phase in phases] == [title for title, _ in plan[1]]
            and len({phase["id"] for phase in phases}) == 5 and p.tasks(owner, base) == original,
            "M050 — planul aplicat s-a schimbat înaintea pregătirii.")
    selected = {phase["id"] for phase in phases[:2]}
    tasks = [t for t in original.values() if t["phaseId"] in selected]
    invitation, = [t for t in original.values() if t["phaseId"] == phases[2]["id"]
                   and t["category"] == "invitations"]
    require(invitation["status"] == "not_started" and all(
        phase["taskTotal"] == sum(t["phaseId"] == phase["id"] for t in tasks) > 0
        and phase["milestones"] and all(m["phaseId"] == phase["id"] and m["status"] != "completed"
                                        for m in phase["milestones"]) for phase in phases[:2])
        and all(t["status"] == "not_started" and not t["parentTaskId"]
                and t["dependencyCount"] == t["subtaskTotal"] == 0 for t in tasks),
        "M050 — sarcini, dependențe sau repere inițiale neașteptate.")

    def write(path, method, data, version):
        headers = {"Content-Type": "application/json", "If-Match": str(version),
                   "X-CSRF-Token": qa.workspace.csrf(owner)}
        req = Request(qa.api._BASE + base + path, method=method, headers=headers,
                      data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as response:
            require(response.status in (200, 201), "M050 — modificare neconfirmată.")
            return json.load(response)["data"]

    c.step("M050 · finalizarea exclusivă a sarcinilor și reperelor primelor două etape")
    expected = original.copy()
    for task in tasks:
        key, version = str(UUID(task["id"])), task["version"]
        row = write("/tasks/" + key + "/transitions", "POST",
                    dict(transition="COMPLETE", version=version), version)
        expected[key] = dict(task, version=version + 1, status="completed",
                             completedAt=row["completedAt"], updatedAt=row["updatedAt"])
        require(row["completedAt"] and all(row[k] == v for k, v in expected[key].items()),
                "M050 — tranziția sarcinii a modificat alte date.")
    finished = []
    for phase in phases[:2]:
        milestones = []
        for item in phase["milestones"]:
            saved = write("/milestones/" + str(UUID(item["id"])), "PATCH",
                          dict(status="completed"), item["version"])
            require(saved == dict(item, status="completed", version=item["version"] + 1),
                    "M050 — termenul sau conținutul reperului a fost modificat.")
            milestones.append(saved)
        finished.append(dict(phase, milestones=milestones, delayedItems=0,
                             taskCompleted=phase["taskTotal"], progressPercent=100))
    expected_timeline = dict(timeline, phases=finished + phases[2:])
    # Critical task IDs are computed from open tasks, with no ordering guarantee.
    remaining = set(timeline["criticalTaskIds"]) - {t["id"] for t in tasks}

    def unchanged():
        fresh = read("/timeline")
        require(set(fresh["criticalTaskIds"]) == remaining
                and dict(fresh, criticalTaskIds=timeline["criticalTaskIds"]) == expected_timeline
                and p.tasks(owner, base) == expected
                and read("/plan-proposals")["items"] == [proposal],
                "M050 — progres, termene, alte etape sau propunere modificate.")

    unchanged()
    c.note("plan-progress", completedPhases=2, phases=5, completedTasks=len(tasks),
           completedMilestones=sum(len(phase["milestones"]) for phase in finished))
    return phases, unchanged


def _draft(p, owner, base):
    p.w.assert_empty(owner, base)
    document = dict(sections=[dict(id="hero", type="hero", visible=True, title="Copertă",
                                   content=dict(names=p.c.TITLE, subtitle="Programul zilei"))])
    payload = dict(slug="qa-plan-" + uuid4().hex, accessPolicy="TOKEN_ONLY", defaultLanguage="ro",
                   availableLanguages=["ro"], document=document, settings=dict(template="bujor",
                   experience=dict(enabled=True, opening="matched", style="envelope")))
    site = p.qa.api._request(owner, base + "/invitation-site/draft", method="PUT",
                             body=payload, csrf=p.qa.workspace.csrf(owner))
    p.require(site["workspaceId"] == base.split("/")[-1] and site["accessPolicy"] == "token_only"
              and site["status"] == "draft" and site["published"] is None
              and site["draft"]["versionNumber"] == 1 and site["draft"]["document"] == document
              and site["draft"]["settings"]["template"] == "bujor", "M050 — altă schiță.")
    return site


def _bounds(node):
    return tuple(map(int, re.findall(r"-?\d+", node.get("bounds"))))


def _capture_cover(p, name, region):
    # StationeryImage decodes asynchronously and is absent from the accessibility tree.
    deadline = monotonic() + 5
    while monotonic() < deadline:
        png = p.c.local.adb("exec-out", "screencap", "-p")
        with Image.open(BytesIO(png)) as source:
            p.require(source.format == "PNG" and source.size == (500, p.HEIGHT), "M050 — alt profil.")
            red, green, blue = source.crop(region).convert("RGB").split()
        mask = ImageChops.subtract(red, ImageChops.lighter(green, blue)).point(lambda v: 255 if v > 35 else 0)
        box = mask.getbbox()
        pixels = mask.histogram()[255]
        if box and box[2]-box[0] >= 100 and box[3]-box[1] >= 35 and pixels > 500:
            with (p.c.target / (name + ".png")).open("xb") as file:
                file.write(png)
            p.c.note("plan-preview", image=name, region=region, redBounds=box, redPixels=pixels)
            return
        sleep(.25)
    raise AssertionError("M050 — ornamentul Bujor lipsește între etapa activă și butonul editorului.")


def _plan(p, phases, action, capture=None):
    c, require = p.c, p.require
    nodes = p.w.wait_page("Plan", c.TITLE, "Etape", "Sarcini", "Calendar",
                          "2 din 5 etape finalizate", action)
    other = CONTINUE if action == EDIT else EDIT
    require(not any(n.get("text") == other for n in nodes), "M050 — acțiune nepotrivită etapei.")
    tab, = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == "Plan"]
    require(tab.get("selected") == "true", "M050 — fila Plan nu este selectată.")
    rows = []
    for index, phase in enumerate(phases):
        marker = ("Etapă finalizată" if index < 2 else "Etapa curentă" if index == 2 else f"Etapa {index+1}")
        row, = [n for n in nodes if n.get("clickable") == "true"
                and any(v.get("content-desc") == marker for v in n.iter("node"))
                and any(v.get("text") == phase["title"] for v in n.iter("node"))]
        rows.append(_bounds(row))
    button, = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == action]
    x, y, r, b = _bounds(button)
    require(button.get("clickable") == button.get("enabled") == "true"
            and 0 <= x < r <= 500 and min(r-x, b-y) >= 60
            and all(a[3] <= z[1] for a, z in zip(rows, rows[1:]))
            and 0 <= rows[2][3] <= y < b <= rows[3][1] and rows[4][3] <= _bounds(tab)[1],
            "M050 — butonul activ nu este între etapele trei și patru sau este decupat.")
    if capture:
        c.note("plan-layout", image=capture, rows=rows, action=(x, y, r, b))
        if action == EDIT:
            _capture_cover(p, capture, (x, rows[2][3], r, y))
        else:
            c.capture(capture, p.HEIGHT)
    return button


def exercise(phases_module, owner, base, plan, before):
    p = phases_module
    c, w, qa = p.c, p.w, p.qa
    phases, unchanged = _finish_two(p, owner, base, plan, before)
    c.step("M050 · a treia etapă fără invitație")
    w.restore()
    c.click("Plan")
    c.rotation.tap(_plan(p, phases, CONTINUE, "M050-no-draft"))
    w.wait_page(phases[2]["title"], c.TITLE, "Repere")
    c.back()
    _plan(p, phases, CONTINUE)
    c.back()
    w.home()
    unchanged()
    c.step("M050 · schiță Bujor privată și deschiderea editorului din Plan")
    site = _draft(p, owner, base)

    def verify():
        unchanged()
        def read(path):
            return qa.api._request(owner, base + path)
        p.require(read("/invitation-site") == site and read("/rsvp-form") is None
                  and not read("/campaigns")["items"] and not read("/invitation-recipients")["items"],
                  "M050 — schiță modificată, publicare, formular sau destinatari neașteptați.")

    c.click("Plan")
    c.rotation.tap(_plan(p, phases, EDIT, "M050"))
    w.wait_page("Invitația mea", "Schiță salvată")
    c.capture("editor", p.HEIGHT)
    c.back()
    _plan(p, phases, EDIT, "M050-return")
    verify()
    c.step("M050 · persistența etapei și a schiței după repornire")
    w.restore()
    c.click("Plan")
    _plan(p, phases, EDIT, "M050-restored")
    verify()
    c.note("verified", completedPhases=2, activePhase=3, draft="bujor", published=False,
           editorBack=True, restart=True, tasksUnchanged=True, recipients=0, campaigns=0)
