"""M013 · verify saved answers in two local, deterministic plan proposals."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("prefs", Path(__file__).with_name("android-setup-preferences.py"))
p = module_from_spec(spec)
spec.loader.exec_module(p)
c, qa, require = p.c, p.qa, p.require


def exercise(owner):
    c.step("M013 · răspunsuri dintr-o versiune anterioară")
    c.sign_in()
    base, original = p.prepare(owner)

    def read(path):
        return qa.api._request(owner, base + path)

    def write(path, data, version=None, method="PATCH"):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        if version is not None:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + base + path, method=method, headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as response:
            require(response.status in (200, 201), "Cerere neconfirmată.")
            return json.load(response)["data"]

    seed = dict(guest_list=True, guestList=False, guestlist=False, photoVideo=True, photo=False,
                entertainment=True, music=False, catering=True, decor=True)
    prior = write("/onboarding", dict(existingProgress=seed, planningPreferences=dict(assistanceLevel="guided")),
                  original["version"])
    require(prior["existingProgress"] == seed, "Date inițiale diferite.")
    p.resume.restore_setup(p.RESUME)
    c.click(p.RESUME)
    nodes = c.screen(p.PAGE)
    for i, label in enumerate(p.CHECKS):
        p.check_box(c.visible_control(nodes, label), i != 0)
    c.capture("M013-legacy")
    for expected in (False, True):
        c.click(p.CHECKS[-1])
        p.check_box(c.controls(p.CHECKS[-1]), expected)
    require(read("/onboarding") == prior, "Salvare prematură.")
    c.click(p.VERIFY)
    c.screen(p.SUMMARY)
    saved = read("/onboarding")
    require(saved["version"] == prior["version"] + 1 and saved["status"] == "draft"
            and all(saved["existingProgress"][key] is True for key in seed)
            and saved["planningPreferences"]["assistanceLevel"] == "guided"
            and all(saved[k] == prior[k] for k in p.FIRST), "Progres incomplet sau date pierdute.")
    c.note("saved", version=saved["version"], preserved=list(seed))
    explicit = c.controls("Permite serviciului AI să folosească detaliile evenimentului pentru plan")
    p.check_box(explicit, False)
    c.step("M013 · prima propunere prin reguli, fără aplicare")
    c.click("Generează planul")

    def proposals(count):
        deadline = monotonic()+85
        while monotonic() < deadline:
            items = read("/plan-proposals")["items"]
            if len(items) == count and items[0]["status"] == "ready_for_review":
                return items
            sleep(1)
        raise AssertionError("Propunere întârziată.")

    def inspect(proposal):
        def tasks(parent):
            for row in parent.get("items", []):
                if row["type"] == "task":
                    yield row
                yield from tasks(row)
        content = read("/plan-proposals/" + str(UUID(proposal["id"])))
        rows = list(tasks(content))
        expected = ("lista inițială", "direcția foto-video", "formatul de entertainment",
                    "meniul și băuturile", "decorul și florile")
        for part in expected:
            row, = [r for r in rows if part in r["title"].lower()]
            require(row["title"].startswith("Verifică și reconfirmă"), "Activitate reluată în loc de verificare.")
        require(not read("/tasks")["items"], "Aplicare prematură.")
        c.note("review", count=len(rows), checks=list(expected), applied=False)
        return sorted(r["title"] for r in rows)

    first, = proposals(1)
    c.screen("Cu ce începeți?")
    c.capture("M013-proposal")
    titles = inspect(first)
    ready = read("/onboarding")
    require(ready["status"] == "ready" and ready["existingProgress"] == saved["existingProgress"],
            "Progres pierdut la finalizare.")
    c.step("M013 · regenerare după schimbarea fusului orar în evenimentul de test")
    event = read("/bootstrap")["workspace"]
    require(base == "/workspaces/" + event["id"] and event["title"] == c.TITLE
            and event["timezone"] == "Europe/Bucharest", "Eveniment greșit.")
    changed = write("", dict(timezone="Europe/Paris", version=event["version"]))
    require(changed["id"] == event["id"] and changed["timezone"] == "Europe/Paris", "Fus orar neschimbat.")
    write("/plan-generations", dict(mode="deterministic"), ready["version"], "POST")
    second, old = proposals(2)
    require(old["id"] == first["id"] != second["id"] and inspect(second) == titles
            and ready == read("/onboarding"), "Progres diferit după regenerare.")
    p.w.restore()
    c.click("Propunerea de plan")
    c.screen("Cu ce începeți?")
    c.capture("M013-regenerated")
    require(not read("/tasks")["items"] and len(read("/plan-proposals")["items"]) == 2,
            "Sarcini sau propuneri suplimentare.")
    c.failure_logout()
    p.runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        p.runner.run(exercise, 1055)
        print("PASS M013 · progres păstrat în două propuneri, fără aplicare.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M013", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
