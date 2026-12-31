#!/usr/bin/env python3
"""Generate a plan only with the explicit rules-only option on a private wedding fixture."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from datetime import date, timedelta
from urllib.request import Request
from uuid import UUID, uuid4
from time import monotonic
from time import sleep
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
PROPOSAL_TEST = sys.argv[2].removeprefix("proposal-") if len(sys.argv)==3 and sys.argv[2].startswith("proposal-") else None
RECOVERY = sys.argv[2].removeprefix("recovery-") if len(sys.argv) == 3 and sys.argv[2].startswith("recovery-") else None
RECOVERY_READ_ONLY = {"reader", "expiry", "manual", "home", "exit", "discard"}
LOSS = sys.argv[2:] == ["apply-loss"]
OVERLAP = sys.argv[2:] == ["overlap"]
CONFLICT = OVERLAP or sys.argv[2:] == ["conflict"]
ORDER = sys.argv[2:] == ["order"]
BACKGROUND = ORDER or CONFLICT or sys.argv[2:] == ["background"]
VENUE = sys.argv[2:] == ["venue"]
RESUME_WAIT = sys.argv[2:] == ["resume-wait"]
PROFILE = sys.argv[2] if sys.argv[2:] in (["phone"], ["compact"], ["tall"], ["landscape"]) else None
READER = sys.argv[2:] == ["reader"]
TIMEOUT = sys.argv[2:] == ["timeout"]
PROGRESS = TIMEOUT or READER or bool(PROFILE) or RESUME_WAIT or sys.argv[2:] == ["progress"]
SUMMARY = PROGRESS or VENUE or sys.argv[2:] == ["summary"]

def prepare(owner, invite=None):
    def write(path, data, method="POST", version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        if version is not None:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + path, method=method, headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as response:
            require(response.status in (200, 201), "Date inițiale neconfirmate.")
            return json.load(response)["data"]
    require(not qa.api._request(owner, "/workspaces"), "Alt eveniment în cont.")
    day = (date.today() + timedelta(days=300)).isoformat()
    created = write("/workspaces", dict(title=c.TITLE, eventType="wedding", partnerOneName="AnaTest",
                    partnerTwoName="IonTest", weddingDate=day, location="Brasov", timezone="Europe/Bucharest"))
    base = "/workspaces/" + str(UUID(created["id"]))
    if created["title"] == c.TITLE and c.target.parent.name.startswith("sarbato-registration-"):
        with c.target.with_suffix(".event").open("x", encoding="utf-8") as marker:
            marker.write(c.TITLE + "\n")
    if invite:
        owner = invite(base)
    route = base + "/onboarding"
    draft = qa.api._request(owner, route)
    data = {k: {"confirmed": True} for k in ("couple","dateEvents","location","guests","budget","style",
                                               "existingProgress","planningPreferences")}
    data["couple"].update(partnerOne="AnaTest",partnerTwo="IonTest",title=c.TITLE,eventType="wedding")
    data["dateEvents"].update(exactDate=day, date=day, civil=True,religious=True,reception=True)
    data["location"].update(city="Brasov",venue="LocTest")
    data["budget"].update(amount=80000,currency="RON")
    data["guests"].update(guestCount=75)
    data["planningPreferences"].update(assistanceLevel="guided")
    if RECOVERY == "first":
        data["budget"] = dict(confirmed=True, currency="EUR", budget="12345.67",
                              priorities=["Muzica"], flexibility="flexibil")
        data["planningPreferences"].update(aiLevel="proactiv", concern="ziua")
    if SUMMARY:
        data["existingProgress"].update(guestlist=True,guestList=True,catering=True)
    if PROGRESS or VENUE:
        data["couple"].update(partnerOne="Ana", partnerTwo="Mihai", title="Ana & Mihai")
    data["currentStep"]=8
    saved = write(route,data,"PATCH",draft["version"])
    if SUMMARY:
        require(saved["status"]=="draft" and saved["currentStep"]==8,"Rezumatul lipsește.")
        return base
    result = write(route + "/complete",{},version=saved["version"])
    require(result["completed"] and result["planGeneration"] == "not_started", "Configurare incompletă.")
    require(not qa.api._request(owner, base + "/tasks")["items"], "Sarcini deja existente.")
    return base


class RecoveryCheck:
    """Keep the original M016 document in memory only, before leaving for M042."""

    def __init__(self, owner, base, proposal):
        from android_proposal_profiles import tasks

        self.owner = owner
        self.base = base
        self.proposal = proposal
        self.detail = base + "/plan-proposals/" + str(UUID(proposal["id"]))
        self.saved = qa.api._request(owner, self.detail)
        self.draft = qa.api._request(owner, base + "/onboarding")
        self.rows = list(tasks(self.saved))
        self.selected = [row["title"] for row in self.rows if row["included"]]
        require(base == "/workspaces/" + self.saved["workspaceId"]
                and self.draft["workspaceId"] == self.saved["workspaceId"]
                and self.draft["id"] == self.saved["onboardingDraftId"]
                and self.draft["version"] == self.saved["onboardingVersion"]
                and self.saved["provider"] == "deterministic" and self.saved["appliedAt"] is None
                and dict(self.saved, items=[]) == proposal and self.selected
                and len({row["id"] for row in self.rows}) == len(self.rows),
                "M042 — documentul inițial nu corespunde propunerii private.")

    def selection(self, nodes, stage):
        # M016 initially renders only the first four task choices.
        summary = f"Sarcini selectate · {len(self.selected)} din {len(self.rows)}"
        choices = [(n.get("text"), n.get("checked")) for n in nodes
                   if n.get("class") == "android.widget.CheckBox"]
        require(any(n.get("text") == summary for n in nodes)
                and choices == [(r["title"], str(r["included"]).lower()) for r in self.rows[:4]],
                "M042 — ordinea, titlurile, selecția sau totalul afișat diferă.")
        c.note("recovery-selection", phase=stage, visible=len(choices),
               selected=len(self.selected), total=len(self.rows))

    def unchanged(self, stage):
        require(qa.api._request(self.owner, self.base + "/plan-proposals")["items"] == [self.proposal]
                and qa.api._request(self.owner, self.detail) == self.saved
                and qa.api._request(self.owner, self.base + "/onboarding") == self.draft
                and not qa.api._request(self.owner, self.base + "/tasks")["items"],
                "M042 — configurare sau propunere modificată ori aplicare prematură.")
        c.note("recovery-document", phase=stage, unchanged=True, setupUnchanged=True, proposals=1, tasks=0)

    def confirm(self, nodes, stage):
        lines = [*self.saved["warnings"], f"Sarcini selectate · {len(self.selected)}",
                 *("• " + title for title in self.selected)]
        message = "\n".join(lines)
        require(any(n.get("text") == message for n in nodes),
                "M042 — confirmarea nu enumeră selecția recuperată.")
        c.note("recovery-confirmation", phase=stage, selected=len(self.selected), exact=True)

    def read_tasks(self):
        # A single /tasks response contains at most 50 rows.
        route = self.base + "/tasks"
        result = []
        seen = set()
        cursor = None
        while True:
            page = qa.api._request(self.owner, route + ("?cursor=" + cursor if cursor else ""))
            result.extend(page["items"])
            if page["nextCursor"] is None:
                return result
            cursor = str(UUID(page["nextCursor"]))
            require(page["items"] and cursor == result[-1]["id"] and cursor not in seen,
                    "M042 — paginare incorectă la recitirea sarcinilor.")
            seen.add(cursor)

    def applied(self, proposal, tasks, stage):
        current = qa.api._request(self.owner, self.detail)
        # Application changes status, version and timestamps, not the proposal tree.
        require(proposal["appliedAt"] and dict(current, items=[]) == proposal
                and qa.api._request(self.owner, self.base + "/onboarding") == self.draft
                and current == dict(self.saved, status="applied", version=self.saved["version"] + 1,
                                    updatedAt=proposal["updatedAt"], appliedAt=proposal["appliedAt"])
                and len({t["id"] for t in tasks}) == len(tasks)
                and sorted(t["title"] for t in tasks) == sorted(self.selected),
                "M042 — propunerea aplicată sau sarcinile create diferă de selecția inițială.")
        c.note("recovery-applied", phase=stage, exact_titles=True, preserved_items=True, tasks=len(tasks))


def recover_proposal(owner, base, recovery):
    c.step("M042 · propunere inaccesibilă, reluare fără a doua generare")
    from android_recovery_network import disconnected, retry_result
    with disconnected(c):
        c.click("Propunerea de plan")
        c.screen("Planul nu e gata")
        labels = [node.get("text", "") for node in c.local.snapshot()]
        require(any(text == c.TITLE or text.startswith(c.TITLE + " · ") for text in labels),
                "Evenimentul lipsește din ecranul de recuperare.")
        c.controls("Încearcă din nou")
        c.capture("M042")
        if RECOVERY == "reader":
            import android_recovery_reader
            android_recovery_reader.exercise(c)
        else:
            c.click("Încearcă din nou")
        retry_result(c)
        recovery.unchanged("offline-retry")
        if RECOVERY == "exit":
            import android_recovery_exit
            resume_exit = android_recovery_exit.back_offline(c, recovery)
    if RECOVERY == "exit":
        return resume_exit()
    if RECOVERY == "expiry":
        import android_recovery_expiry
        return android_recovery_expiry.exercise(c, qa, owner, base, recovery.proposal)
    if RECOVERY in ("manual", "home"):
        if RECOVERY == "manual":
            c.click("Continuă manual")
            w.wait_page("Plan", c.TITLE, "Etape", "Sarcini")
            c.capture("M042-manual")
            c.back()
        else:
            c.click("Înapoi acasă")
        w.wait_page(c.TITLE, "Propunerea de plan")
        c.capture("M042-returned-home")
        recovery.unchanged(RECOVERY)
        c.note("recovery-exit", via=RECOVERY, unchanged=True, tasks=0)
        c.click("Propunerea de plan")
        return
    c.click("Încearcă din nou")


def complete_initial_budget(owner, base, tasks):
    """Only transition the first budget task from this run's newly applied proposal."""
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + str(UUID(event["id"])) and event["title"] == c.TITLE
            and event["eventType"] == "wedding" and event["role"] == "couple_owner"
            and event["status"] == "active"
            and {"task.write", "task.read", "marketplace.read"} <= set(event["capabilities"]),
            "Alt eveniment sau acces incomplet.")
    dashboard = qa.api._request(owner, base + "/dashboard")
    first = dashboard["nextBestAction"]
    budget = min(tasks, key=lambda row: row["position"])
    require(first["type"] == "task" and first["taskId"] == budget["id"]
            and first["title"] == budget["title"] == "Definește bugetul orientativ"
            and budget["category"] == "budget" and budget["status"] == "not_started"
            and budget["parentTaskId"] is None and budget["dependencyCount"] == budget["subtaskTotal"] == 0
            and dashboard["planning"]["totalTasks"] == len(tasks)
            and dashboard["planning"]["completedTasks"] == 0, "Prima recomandare nu este bugetul inițial.")
    key = str(UUID(budget["id"]))
    version = budget["version"]
    headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
               "If-Match": str(version)}
    request = Request(qa.api._BASE + base + "/tasks/" + key + "/transitions", method="POST",
                      headers=headers, data=json.dumps(dict(transition="COMPLETE", version=version)).encode())
    with owner.open(request, timeout=16) as response:
        require(response.status in (200, 201), "Tranziție neconfirmată.")
        changed = json.load(response)["data"]
    fresh = qa.api._request(owner, base + "/tasks")["items"]
    completed, = [row for row in fresh if row["status"] == "completed"]
    require(changed["id"] == completed["id"] == key and changed["status"] == "completed"
            and changed["version"] == completed["version"] == version + 1 and completed["completedAt"]
            and len(fresh) == len(tasks)
            and {t["id"]: t for t in fresh if t["id"] != key} == {t["id"]: t for t in tasks if t["id"] != key},
            "Tranziția nu s-a limitat la sarcina de buget.")
    c.note("budget-task-completed", count=1)
    return fresh


def venue_catalog():
    nodes = w.wait_page("Furnizori", "Descoperă", "Categorie · Locație")
    tab, = [n for n in nodes if n.get("text") == "Descoperă"]
    filters, = [n for n in nodes if n.get("content-desc") == "Filtre · 1"]
    require(tab.get("selected") == "true" and filters.get("class") == "android.widget.ImageButton"
            and filters.get("clickable") == "true", "Catalogul nu are categoria unică de locații.")
    return filters


def venue_labels(*labels):
    # Read captions on the loaded page in its scroll viewport, not as tap targets.
    from android_profiles import _layout as ui
    from android_event_identity_profiles import _swipe

    pending = set(labels)
    for attempt in range(6):
        nodes = [n.attrib for n in c.local.snapshot() if n.get("package") == c.local.PKG]
        require(not any(n.get("text") == "Am înțeles" for n in nodes), "Aplicația a afișat o eroare.")
        scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
        left, top, right, bottom = ui.bounds(scroll)
        for node in nodes:
            label = node.get("text")
            if label not in pending or node.get("class") != "android.widget.TextView":
                continue
            x, y, r, b = ui.bounds(node)
            if left <= x < r <= right and top < y < b < bottom:
                require(node.get("enabled") == "true" and node.get("clickable") == "false",
                        "Eticheta recomandării nu este un text static.")
                c.note("venue-label", label=label, bounds=[x, y, r, b])
                pending.remove(label)
        if not pending:
            return
        if attempt == 5 or scroll.get("scrollable") != "true":
            break
        _swipe(scroll)
    raise AssertionError("Lipsesc etichetele vizibile pentru " + ", ".join(sorted(pending)))


def venue_recommendation(selected):
    venue_labels("URMĂTORUL PAS")
    actions = c.inspect_controls((selected["title"], "Vezi locații"))
    require(all(node.get("class") == "android.widget.Button" and
                node.get("enabled") == node.get("clickable") == "true" for node in actions.values()),
            "Titlul recomandării sau acțiunea pentru locații este inaccesibilă.")


def venue_shortcut(owner, base, tasks, selected):
    c.step("M017 · locații pentru sarcina recomandată")
    first = min((row for row in tasks if row["category"] == "venue"), key=lambda row: row["position"])
    require(selected == first and selected["status"] == "not_started", "Recomandare diferită de prima locație.")
    c.controls("Vezi locații")
    nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
    link, = [n for n in nodes if n.get("text") == "Vezi locații"]
    titles = {row["title"] for row in tasks}
    for parent in reversed(nodes):
        children = list(parent.iter("node"))
        texts = {n.get("text") for n in children}
        if link in children and selected["title"] in texts:
            require(texts.intersection(titles) == {selected["title"]}
                    and not texts.intersection({"URMĂTORUL PAS", "PLANUL TĂU", c.TITLE}),
                    "Acțiunea nu este în rândul recomandării.")
            break
    else:
        raise AssertionError("Acțiunea nu este asociată cu titlul real.")
    require(link.get("class") == "android.widget.Button"
            and link.get("enabled") == link.get("clickable") == "true", "Acțiune inaccesibilă.")
    c.capture("M017-venue")
    c.rotation.tap(link)
    c.rotation.tap(venue_catalog())
    filters = w.wait_page("Filtre", "Categorie", "Locație", "Oraș")
    require(any(n.get("class") == "android.widget.Spinner" and
                any(v.get("text") == "Locație" for v in n.iter("node")) for n in filters),
            "Categoria nu este selectată în formular.")
    c.capture("venue-filter")
    c.back()
    venue_catalog()
    c.back()
    w.home()
    venue_recommendation(selected)
    dashboard = qa.api._request(owner, base + "/dashboard")
    require(dashboard["nextBestAction"]["taskId"] == selected["id"]
            and dashboard["planning"]["completedTasks"] == 1, "Revenirea a schimbat recomandarea.")
    for suffix in ("vendor-favorites", "vendor-shortlists", "rfqs", "offers", "bookings"):
        require(qa.api._request(owner, base + "/" + suffix)["items"] == [], "Date comerciale neașteptate.")
    c.note("venue-filter", active=1, completed=1, requests=0)


def exercise(owner, invite=None):
    c.sign_in()
    base = prepare(owner, invite)
    if SUMMARY:
        runner.login.stop_localqa()
        c.launch()
        c.rotation.tap(runner.login.welcome())
        w.wait_page("Evenimentele mele", c.TITLE)
        c.click(c.TITLE)
        w.wait_page(c.TITLE, "Verifică detaliile")
        button, _ = c.intents.wait_for(c.local, "Button", "Verifică detaliile")
        c.rotation.tap(button)
        c.screen("Detaliile nunții")
        explicit = c.controls("Permite serviciului AI să folosească detaliile evenimentului pentru plan")
    else:
        w.restore()
        c.click("Propunerea de plan")
        c.screen("Propunerea de plan")
        explicit = c.controls("Permite folosirea detaliilor evenimentului de către serviciul AI de planificare, dacă este disponibil")
    require(explicit.get("class") == "android.widget.CheckBox" and explicit.get("checked") == "false",
            "Necesită opțiunea fără serviciu AI.")
    if TIMEOUT:
        import android_generation_timeout
        return android_generation_timeout.exercise(c, qa, owner, base)
    if READER:
        import android_generation_reader
        return android_generation_reader.exercise(c, qa, owner, base)
    if PROFILE:
        import android_generation_profiles
        return android_generation_profiles.exercise(c, qa, owner, base, PROFILE)
    if RECOVERY == "first":
        import android_recovery_first
        initial = android_recovery_first.before_generation(c, owner, base)
    c.step("M015 · generare prin reguli")
    c.click("Generează planul")
    if PROGRESS or VENUE:
        event, = qa.api._request(owner, "/workspaces")
        require(base == "/workspaces/" + event["id"], "Alt eveniment înaintea așteptării.")
        if event["title"] == "Ana & Mihai":
            c.TITLE = event["title"]
    deadline = monotonic() + 85
    captured = False
    while monotonic() < deadline:
        texts = {n.get("text") for n in c.local.snapshot() if n.get("package")==c.local.PKG}
        if "Cu ce începeți?" in texts:
            break
        if "Planul nu e gata" in texts:
            c.capture("M042-first-generation-error" if RECOVERY == "first" else "M042")
            raise RuntimeError("Plan negenerat.")
        if "Pregătim planul" in texts and not captured:
            c.capture("M015")
            captured = True
            if RESUME_WAIT:
                require("Ana & Mihai" in texts and "Înapoi acasă" in texts,
                        "Numele sau întoarcerea acasă lipsește.")
                c.local.shell("input", "keyevent", "KEYCODE_HOME")
                c.step("M015 · ieșire în timpul așteptării")
                sleep(2)
                require(b"mStopped=true" in c.local.shell("dumpsys", "activity", runner.login.roles.ENTRY),
                        "Activitatea nu a ajuns în fundal.")
                require(b"Status: ok" in c.local.shell("am", "start", "-W", *runner.login.roles.LAUNCH),
                        "Reluare eșuată.")
                c.step("M015 · reluare fără intervenție")
        sleep(.45)
    else:
        raise RuntimeError("Propunere întârziată.")
    if PROGRESS or VENUE:
        require(VENUE or captured, "Starea de generare nu a fost capturată.")
        event, = qa.api._request(owner, "/workspaces")
        require(base == "/workspaces/" + event["id"] and event["title"] == "Ana & Mihai",
                "Eveniment diferit după finalizare.")
        c.TITLE = event["title"]
    c.step("M016 · propunere înainte de aplicare")
    c.capture("M016")
    proposal, = qa.api._request(owner,base + "/plan-proposals")["items"]
    require(proposal["status"] == "ready_for_review" and not qa.api._request(owner,base + "/tasks")["items"],
            "Plan aplicat prematur.")
    if RECOVERY == "first":
        first = RecoveryCheck(owner, base, proposal)
        first.selection(c.screen("Cu ce începeți?"), "first")
        first.unchanged("first")
        android_recovery_first.saved_setup(c, owner, base, initial)
        c.note("first-proposal", estimates=1, budgets=0, proposals=1, tasks=0, unchanged=True)
        c.failure_logout()
        runner.login.qa.no_saved_session()
        return
    if PROPOSAL_TEST == "access" or RECOVERY in ("access", "access-offline"):
        return base, proposal
    if PROPOSAL_TEST:
        import android_proposal_profiles
        return android_proposal_profiles.exercise(c, qa, owner, base, proposal, PROPOSAL_TEST, runner.rotation)
    recovery = None
    if (RECOVERY in ("phone", "compact", "compact-retry", "tall", "landscape") or RECOVERY in RECOVERY_READ_ONLY
            or sys.argv[2:] == ["recovery"]):
        recovery = RecoveryCheck(owner, base, proposal)
        recovery.selection(c.screen("Cu ce începeți?"), "initial")
    # The venue journey must apply without restarting, to exercise the freshly renamed event.
    if not (LOSS or BACKGROUND or VENUE):
        w.restore()
        if RECOVERY == "compact-retry":
            import android_recovery_compact_retry
            android_recovery_compact_retry.exercise(c, recovery)
            c.failure_logout()
            runner.login.qa.no_saved_session()
            return
        if RECOVERY in ("phone", "compact", "tall", "landscape"):
            import android_recovery_profiles
            with android_recovery_profiles.open_offline(c, RECOVERY, runner.rotation):
                android_recovery_profiles.check(c, RECOVERY)
            recovery.unchanged("profile-back")
            c.note("recovery-profile", profile=RECOVERY, unchanged=True, tasks=0)
            c.failure_logout()
            runner.login.qa.no_saved_session()
            return
        if recovery:
            recover_proposal(owner, base, recovery)
            recovery.selection(c.screen("Cu ce începeți?"), "returned")
            recovery.unchanged("returned")
            if RECOVERY != "expiry":  # Expiry already records M042-expiry-return.
                c.capture("M042-returned-proposal")
            if RECOVERY == "discard":
                import android_recovery_discard
                android_recovery_discard.exercise(c, w, recovery)
        else:
            c.click("Propunerea de plan")
            c.screen("Cu ce începeți?")
            again, = qa.api._request(owner,base + "/plan-proposals")["items"]
            require(again["id"] == proposal["id"] and again["version"] == proposal["version"], "Propunere diferită.")
    if PROGRESS or RECOVERY in RECOVERY_READ_ONLY:
        require(not qa.api._request(owner,base + "/tasks")["items"], "Aplicare la repornire.")
        c.note("generation", proposals=1, unchanged=True, applied=False)
        c.failure_logout()
        runner.login.qa.no_saved_session()
        return
    if LOSS or BACKGROUND or sys.argv[2:] == ["selection"]:
        c.step("M016 · excludere, adăugare și reluare fără aplicare")
        route = base + "/plan-proposals/" + str(UUID(proposal["id"]))
        def all_tasks(parent):
            for row in parent.get("items", []):
                if row["type"] == "task":
                    yield row
                yield from all_tasks(row)
        original = list(all_tasks(qa.api._request(owner, route)))
        excluded = next(t for t in original if not t["required"] and t["included"])
        if excluded not in original[:4]:
            c.click(f"Vezi toate cele {len(original)} de sarcini")
        c.click(excluded["title"])
        c.click("Adaugă o sarcină")
        nodes = c.screen("Sarcină nouă")
        field, = c.rotation.fields(nodes)
        added = "RecuperareDecor"
        c.local.type_at(*c.intents.center(field), added)
        c.dialog_button("Confirmă")
        c.controls(added)
        c.capture("edited")
        expected = [t["title"] for t in original if t["included"] and t["id"] != excluded["id"]]
        selected = sorted(expected + [added])
        if BACKGROUND:
            c.step("M016 · revenire din fundal cu selecția nesalvată")
            c.local.shell("input","keyevent","KEYCODE_HOME")
            sleep(2)
            if CONFLICT:
                c.step("M016 · altă modificare salvată în timp ce telefonul este în fundal")
                other = excluded if OVERLAP else next(t for t in original[:4] if t["id"] != excluded["id"] and t["included"])
                remote_name = "VerificareContact"
                change = {"itemUpdates":[{"id": other["id"], "title": remote_name}]}
                req = Request(qa.api._BASE + route, method="PATCH", data=json.dumps(change).encode(),
                              headers={"Content-Type":"application/json","If-Match":str(proposal["version"]),
                                       "X-CSRF-Token":qa.workspace.csrf(owner)})
                with owner.open(req,timeout=12) as response:
                    require(response.status == 200, "Schimbare externă nereușită.")
                    saved = json.load(response)["data"]
                require(saved["version"] == proposal["version"] + 1 and
                        saved["status"] == "ready_for_review", "Versiune nouă neconfirmată.")
                if OVERLAP:
                    selected = [t["title"] for t in original if t["included"]]
                selected.remove(other["title"])
                selected = sorted(selected + [remote_name])
            c.local.shell("am","start","-W","-a","android.intent.action.MAIN",
                          "-c","android.intent.category.LAUNCHER","-f","0x10200000",
                          "-n", c.local.PKG + "/ro.sarbato.mobile.LaunchActivity")
            if CONFLICT:
                c.screen("Propunerea s-a schimbat")
                c.inspect_controls(("Modificările tale", "Modificări salvate",
                                    "Verifică separat" if OVERLAP else "Combină modificările"))
                labels = [n.get("text", "") for n in c.local.snapshot() if n.get("package")==c.local.PKG]
                require(all(any(t in label for label in labels) for t in (added, excluded["title"],remote_name)),
                        "Diferențele nu sunt vizibile.")
                c.capture("comparison")
                if OVERLAP:
                    require("Combină modificările" not in labels, "Combinare oferită pe aceeași sarcină.")
                    c.click("Deschide versiunea salvată")
                else:
                    c.click("Combină modificările")
            c.screen("Cu ce începeți?")
            require(list(all_tasks(qa.api._request(owner, route))) ==
                    (list(all_tasks(saved)) if CONFLICT else original), "Salvare prematură.")
            if CONFLICT:
                c.controls(remote_name)
            if OVERLAP:
                c.controls(f"Sarcini selectate · {len(selected)} din {len(original)}")
                c.capture("restored-server")
                require(not qa.api._request(owner,base + "/tasks")["items"], "Aplicare fără confirmare.")
                c.click("Decid mai târziu")
                w.home()
                w.restore()
                require(qa.api._request(owner,route) == saved and not qa.api._request(owner,base + "/tasks")["items"],
                        "Planul salvat a fost suprascris.")
                c.click("Schimbă evenimentul")
                w.wait_page("Evenimentele mele", c.TITLE)
                c.click("Deconectare")
                runner.login.welcome()
                runner.login.qa.no_saved_session()
                return
            c.controls(f"Sarcini selectate · {len(selected)} din {len(original)+1}")
            c.controls(added)
            c.capture("restored-local")
            c.back()
            c.screen("Renunți la modificări?")
            c.dialog_button("Anulează")
            c.controls(added)
            c.note("local-resume", selected=len(selected), total=len(original)+1)
            if ORDER:
                c.step("M016 · a doua sarcină după revenire")
                c.click("Adaugă o sarcină")
                field, = c.rotation.fields(c.screen("Sarcină nouă"))
                second = "VerificareDecor"
                c.local.type_at(*c.intents.center(field), second)
                c.dialog_button("Confirmă")
                c.controls(second)
                titles = [n.get("text") for n in c.local.snapshot()
                          if n.get("class") == "android.widget.CheckBox" and n.get("text") in (added, second)]
                require(titles == [added, second], "Ordine inversată după revenire.")
                c.capture("two-added")
                selected = sorted(selected + [second])
                c.click("Decid mai târziu")
                w.home()
                changed = qa.api._request(owner, route)
                ordered = sorted(all_tasks(changed), key=lambda t: t["position"])
                require([t["title"] for t in ordered if t["title"] in (added, second)] == [added, second]
                        and not qa.api._request(owner, base + "/tasks")["items"], "Ordine salvată incorect.")
                c.note("order", additions=2, preserved=True, applied=False)
                w.restore()
                c.click("Propunerea de plan")
                c.screen("Cu ce începeți?")
                c.controls(f"Sarcini selectate · {len(selected)} din {len(original)+2}")
        elif not LOSS:
            c.click("Decid mai târziu")
            w.home()
            require(not qa.api._request(owner, base + "/tasks")["items"], "Amânarea a creat sarcini.")
            changed = qa.api._request(owner, route)
            require(sorted(t["title"] for t in all_tasks(changed) if t["included"]) == selected,
                    "Selecția salvată diferă.")
            w.restore()
            c.click("Propunerea de plan")
            c.screen("Cu ce începeți?")
            c.controls(f"Sarcini selectate · {len(selected)} din {len(original)+1}")
    c.local.shell("input","keyevent","KEYCODE_MOVE_END")
    c.click("Aplică planul")
    if not VENUE:
        dialog = c.screen("Aplici planul?")
        if recovery:
            recovery.confirm(dialog, "before-cancel")
        c.dialog_button("Anulează")
        if recovery:
            recovery.unchanged("cancelled")
        else:
            require(not qa.api._request(owner,base + "/tasks")["items"], "Sarcini după anulare.")
        c.click("Aplică planul")
        if recovery:
            recovery.confirm(c.screen("Aplici planul?"), "before-apply")
    if LOSS:
        c.step("M016 · aplicare confirmată pe server, răspuns întrerupt")
        spec = spec_from_file_location("apply_loss", Path(__file__).with_name("android-apply-loss.py"))
        proxy = module_from_spec(spec)
        spec.loader.exec_module(proxy)
        with proxy.drop_apply_response(runner, base, proposal["id"]) as loss:
            c.dialog_button("Aplică planul")
            w.wait_page("Plan", c.TITLE)
        require(loss["dropped"] and loss["patches"] == 1 and loss["reconciled"] >= 1
                and loss["taskCount"] == len(selected), "Aplicare nereconciliată.")
    else:
        c.dialog_button("Aplică planul")
        w.wait_page("Plan",c.TITLE)

    def read_tasks():
        return recovery.read_tasks() if recovery else qa.api._request(owner,base + "/tasks")["items"]

    tasks = read_tasks()
    after, = qa.api._request(owner,base + "/plan-proposals")["items"]
    require(tasks and after["status"] == "applied" and after["id"] == proposal["id"], "Aplicare neconfirmată.")
    if recovery:
        recovery.applied(after, tasks, "confirmed")
    if LOSS or BACKGROUND or sys.argv[2:] == ["selection"]:
        require(sorted(t["title"] for t in tasks) == selected, "Planul diferă de selecția confirmată.")
    if LOSS or BACKGROUND:
        w.restore()
        require(qa.api._request(owner,base + "/tasks")["items"] == tasks, "Plan modificat după repornire.")
        c.capture("reopened")
        c.note("saved-selection", count=len(tasks), added=sum(t["title"] == added for t in tasks))
        w.assert_empty(owner, base)
        c.click("Schimbă evenimentul")
        w.wait_page("Evenimentele mele", c.TITLE)
        c.click("Deconectare")
        runner.login.welcome()
        runner.login.qa.no_saved_session()
        return
    if SUMMARY:
        saved = qa.api._request(owner,base + "/onboarding")
        require(saved["status"] == "ready" and all(saved["existingProgress"].get(k)
                for k in ("guestList","catering")), "Progresul inițial a fost pierdut.")
        followups = [t for t in tasks if t["title"].startswith("Verifică și reconfirmă")]
        require(any("lista inițială" in t["title"] for t in followups) and
                any(t["category"] == "food_drinks" for t in followups),
                "Sarcinile deja selectate nu au devenit verificări.")
        c.note("followups", count=len(followups))
    c.capture("applied")
    if VENUE:
        c.step("M017 · finalizare exclusivă a sarcinii de buget")
        tasks = complete_initial_budget(owner, base, tasks)
    w.restore()
    require(read_tasks() == tasks, "Sarcini diferite după repornire.")
    if recovery:
        require(qa.api._request(owner, base + "/plan-proposals")["items"] == [after],
                "M042 — propunerea aplicată s-a schimbat după repornire.")
        recovery.applied(after, tasks, "restarted")
    c.step("M017 · pasul recomandat după aplicare")
    dashboard = qa.api._request(owner,base + "/dashboard")
    action = dashboard["nextBestAction"]
    require(action["type"] == "task", "Recomandarea nu este o sarcină.")
    selected, = (task for task in tasks if task["id"] == action["taskId"])
    require(selected["title"] == action["title"] and dashboard["planning"]["totalTasks"] == len(tasks),
            "Recomandare sau număr de sarcini incorect.")
    c.screen("URMĂTORUL PAS")
    c.controls(action["title"])
    c.capture("M017")
    if VENUE:
        venue_shortcut(owner, base, tasks, selected)
        c.step("M017 · deschiderea sarcinii din titlu după revenirea din catalog")
    c.click(action["title"])
    c.screen("Sarcină")
    if VENUE:
        venue_labels(selected["title"])
    else:
        c.controls(selected["title"])
    c.capture("next-task")
    c.back()
    w.home()
    if VENUE:
        venue_recommendation(selected)
        current = qa.api._request(owner, base + "/dashboard")
        require(current["nextBestAction"]["taskId"] == selected["id"], "Altă recomandare după revenire.")
        due = current["planning"]["dueThisWeek"]
        late = current["planning"]["overdueTasks"]
        others = [task for task in current["urgentTasks"] if task["id"] != selected["id"]]
        labels = ["Următoarele 7 zile · o sarcină" if due == 1 else f"Următoarele 7 zile · {due} sarcini"]
        if late > 0:
            labels.append("O sarcină cu termen depășit" if late == 1 else f"{late} sarcini cu termen depășit")
        if others:
            labels.append("De urmărit")
        venue_labels(*labels)
        c.note("venue-home-totals", due=due, overdue=late, otherUrgent=len(others))
    require(read_tasks() == tasks, "Citirea a modificat planul.")
    w.enter_more()
    w.assert_empty(owner, base)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        if PROPOSAL_TEST == "access":
            import android_proposal_access
            android_proposal_access.run(runner, exercise)
        elif RECOVERY in ("access", "access-offline"):
            import android_recovery_access
            android_recovery_access.run(runner, exercise, offline=RECOVERY == "access-offline")
        else:
            runner.run(exercise)
        if RECOVERY:
            print("PASS M042 ·", RECOVERY, "fără aplicare.")
        elif PROPOSAL_TEST:
            print("PASS M016 ·", PROPOSAL_TEST, "fără aplicare.")
        elif TIMEOUT:
            print("PASS M015 · răspuns pierdut și revenire la aceeași propunere.")
        elif READER:
            print("PASS M015 · întoarcere prin tastatură cu TalkBack activ.")
        elif PROFILE:
            print("PASS M015 · profil", PROFILE, "și o singură propunere fără aplicare.")
        elif PROGRESS:
            print("PASS M015 · o singură propunere prin reguli, reluată fără aplicare.")
        elif OVERLAP:
            print("PASS M016 · modificări suprapuse, fără combinare sau aplicare implicită.")
        elif VENUE:
            print("PASS M017 · buget finalizat, următoarea sarcină de locație, catalog filtrat și revenire.")
        else:
            print("PASS propunere prin reguli, anulare, aplicare și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL plan", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
