#!/usr/bin/env python3
"""M268–273. Only through android-isolated-db.sh --platform-operations-readonly OUTPUT."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("services", Path(__file__).with_name("android-platform-services-flow.py"))
services = module_from_spec(spec)
spec.loader.exec_module(services)
admin = services.admin
READ = {"platform.dashboard.read", "platform.feature_flag.read", "platform.release.read", "platform.privacy.read"}
INTEGRATIONS, FLAGS, RELEASES = "Integrări și servicii", "Funcții progresive", "Versiuni"
RETENTION, PRIVACY = "Retenție", "Cereri de confidențialitate"
BACKUPS, RESTORES = "Copii de siguranță", "Restaurări"
FLAG, VERSION, SCHEDULE = "system.maintenance_mode", "qa-local", "Program automat"
HISTORY = "Vezi istoricul"
BLOCKED = {"Modifică accesul", "Publică", "Lansează", "Aprobă", "Salvează", "Șterge", "Execută",
           "Pornește simularea", "Creează copie", "Verifică copia", "Restaurează", "Modifică programul"}


def verify(owner, user):
    def get(route):
        return admin.qa.api._request(owner, "/platform/" + route)

    require = admin.require
    me = admin.qa.api._request(owner, "/me")
    require(me["user"]["id"] == user and me["user"]["email"] == admin.local.EMAIL
            and set(me["globalCapabilities"]) == READ and me["contexts"]["platform"], "Alt profil de acces.")
    require(get("dashboard")["environment"] == "test", "Mediu neconfirmat.")
    status = get("system-status")
    systems = status["services"]
    require(status["environment"] == "test" and status["status"] == "DEGRADED" and not status["maintenance"]
            and systems["api"]["status"] == systems["database"]["status"] == "UP"
            and systems["worker"]["status"] == "STALE" and systems["worker"]["lastHeartbeat"] is None
            and status["providers"]["email"] == "console", "Servicii diferite în mediul de test.")
    flags = get("feature-flags")["items"]
    flag, = [item for item in flags if item["key"] == FLAG]
    require(all(item["environment"] == "test" for item in flags) and flag["killSwitch"] is True
            and flag["rules"] == [], "Funcția de referință nu corespunde.")
    release, = get("releases")["items"]
    require(release["releaseId"] == VERSION and release["environment"] == "test"
            and release["status"] == "DRAFT" and release["provenanceStatus"] == "UNKNOWN"
            and release["testEvidence"] == {"Probe": {"status": "FAILED"}}
            and release["securityScans"] == {} and release["migrations"] == [], "Versiune neașteptată.")
    retention = get("retention-runs")
    policy, = [row for row in retention["policies"] if row["key"] == "auth-sessions"]
    trial, = retention["items"]
    require(all(row["environment"] == "test" for row in retention["policies"])
            and policy["retentionDays"] == 30 and policy["archiveDays"] == 7
            and trial["policyId"] == policy["id"] and trial["policyVersion"] == policy["version"]
            and trial["mode"] == "DRY_RUN" and trial["status"] == "COMPLETED"
            and trial["scannedCount"] == 12 and trial["candidateCount"] == 2
            and trial["purgedCount"] == trial["archivedCount"] == 0
            and retention["holds"] == retention["deletions"] == get("data-subject-requests")["items"] == [],
            "Politici sau simulări diferite.")
    schedules = get("backup-schedules")["items"]
    daily, = [row for row in schedules if row["key"] == "daily-database"]
    require(all(row["environment"] == "test" for row in schedules)
            and daily["retentionDays"] == 14 and daily["backupType"] == "DATABASE", "Program diferit.")
    reports = {}
    for route, last, key in (("backups", "latestBackup", "verifications"), ("restores", "latestRestore", "validations")):
        row, = get(route)["items"]
        detail = get(route + "/" + str(UUID(row["id"])))
        result, = detail.pop(key)
        if route == "backups":
            require(row["backupType"] == "DATABASE" and detail.pop("artifacts") == [], "Artefact neașteptat.")
        else:
            require(row["backupRunId"] == status["latestBackup"]["id"], "Altă copie.")
        require(detail == row == status[last] and row["environment"] == "test" and row["status"] == "FAILED"
                and result["status"] == "FAILED" and result["checks"] == {"valid": False}, "Raport neașteptat.")
        reports[route] = row, result
    for route in ("feature-flags", "privacy", "backups", "restores"):
        history = get("operation-history/" + route)
        require(history["userId"] == user and history["environment"] == "test" and history["canAudit"] is False
                and history["permissions"] == [] and history["items"] == [], "Operație internă neașteptată.")
    # Keep data in memory only, and compare the complete records after navigation.
    return reports, flags, release, retention, schedules, status["providers"]


def page(title, *markers):
    nodes = admin.page(title, *markers)
    admin.require(not any(node.get("text") in BLOCKED for node in nodes), "Acțiune nepermisă.")
    return nodes


def controls(*labels):
    nodes = [node for node in admin.rotation.snapshot() if node.get("package") == admin.local.PKG]
    admin.c.inspect_controls(labels, nodes)


def dashboard():
    nodes = page("Administrare", "Acces intern", INTEGRATIONS)
    blocked = {"Utilizatori", "Spații", "Organizații", "Moderare", "Catalog", "Suport", "Incidente", "Alerte"}
    admin.require(not any(n.get("text") in blocked for n in nodes), "Secțiuni neașteptate.")


def integrations():
    c = admin.c
    c.click(INTEGRATIONS)
    page(INTEGRATIONS, admin.ENV)
    controls("Mediu de test", "Funcționare degradată", "Furnizori configurați", "Email", "Consolă locală",
             "Starea serviciilor", "API", "Bază de date", "Procesare", "Semnal întârziat",
             "Ultima copie", "Ultima restaurare")
    c.click("Ultima copie")
    page(BACKUPS, "Copie · DATABASE", "Eșuat", admin.ENV)
    c.back()
    page(INTEGRATIONS, admin.ENV)
    c.click(admin.REFRESH)
    page(INTEGRATIONS, admin.ENV)
    c.back()


def flags():
    c = admin.c
    c.click(FLAGS)
    page(FLAGS, admin.HISTORY)
    c.click(FLAG)
    page(FLAGS, FLAG, HISTORY)
    controls("Dezactivată implicit", "Oprire de urgență activă", "Nu există reguli de implementare progresivă.",
             "Acces doar pentru consultare.")
    admin.history(FLAGS, HISTORY)
    page(FLAGS, FLAG, HISTORY)
    c.back()
    page(FLAGS, admin.HISTORY)
    c.back()


def releases():
    c = admin.c
    c.click(RELEASES)
    page(RELEASES, VERSION)
    c.click(VERSION)
    page(RELEASES, VERSION, admin.ENV)
    controls("Teste", "Probe · Eșuat", "Verificări de securitate", "Migrări")
    c.click("Deschide raportul")
    page("Raport de versiune")
    controls("Probe · Eșuat")
    c.back()
    page(RELEASES, VERSION, admin.ENV)
    c.back()
    page(RELEASES, VERSION)
    c.back()


def retention():
    c = admin.c
    c.click(RETENTION)
    page(RETENTION, admin.HISTORY)
    admin.history(RETENTION, admin.HISTORY)
    page(RETENTION, admin.HISTORY)
    c.click("Excepții")
    page(RETENTION, "Excepții", admin.NONE)
    c.back()
    page(RETENTION, "Cereri")
    c.click("Politici")
    page(RETENTION, "Politici", admin.SEARCH)
    c.click("auth-sessions")
    page(RETENTION, "auth-sessions")
    controls("Retenție în zile · 30", "Arhivare în zile · 7")
    c.back()
    page(RETENTION, "Politici", admin.SEARCH)
    c.back()
    page(RETENTION, "Cereri")
    c.click("Ultima simulare")
    page(RETENTION, "sessions")
    controls("Mod · Simulare", "Examinate · 12", "Eligibile · 2", "Arhivate · 0", "Șterse · 0")
    c.back()
    page(RETENTION, admin.HISTORY)
    c.back()
    dashboard()
    c.click(PRIVACY)
    page(PRIVACY, admin.HISTORY, admin.NONE)
    admin.history(PRIVACY, admin.HISTORY)
    page(PRIVACY, admin.NONE)
    c.back()


def report_detail(title, label, duration):
    c = admin.c
    c.click(title)
    page(title, admin.HISTORY)
    if title == BACKUPS:
        c.click(SCHEDULE)
        nodes = page(SCHEDULE, "daily-database")
        admin.require(any({admin.ENV, "Zilnic la 02:00", "Retenție · 14 zile",
                           "Minimum de copii verificate · 2"}.issubset(node.get("text", "").splitlines())
                          for node in nodes), "Rezumatul programării diferă.")
        c.back()
        page(title, admin.HISTORY)
    c.click(label)
    page(title, label, HISTORY)
    controls("Durată · " + duration, "Verificări · 1", "Consultarea raportului nu pornește operațiuni.")
    c.click("Vezi raportul")
    page("Rezultate")
    controls("Validare · Nu")
    c.back()
    page(title, label, HISTORY)
    admin.history(title, HISTORY)
    page(title, label, HISTORY)
    c.back()
    page(title, admin.HISTORY)
    c.back()


def exercise(owner, user, workspace):
    admin.stage = "fixture"
    before = verify(owner, user)
    restore = "Restaurare · " + before[0]["restores"][0]["id"][:8]
    services.enter()
    dashboard()
    for frame, visit in (("M268", integrations), ("M269", flags), ("M270", releases), ("M271", retention),
                         ("M272", lambda: report_detail(BACKUPS, "Copie · DATABASE", "2 min 3 s")),
                         ("M273", lambda: report_detail(RESTORES, restore, "1 min 5 s"))):
        admin.stage = frame
        visit()
        dashboard()
        admin.completed.append(frame)
    admin.stage = "readback"
    admin.require(verify(owner, user) == before, "Date schimbate după consultare.")
    services.leave()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(2)
    admin.READ = READ
    admin.HEIGHT = 1054
    admin.exercise = exercise
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    target = Path(sys.argv[1])
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = dict(visual="UNVERIFIED_FLAG_SECURE", captures=0, completed=admin.completed, scope="read-only")
    try:
        admin.run()
        report.update(functional="PASS", adminActions=0)
        print("PASS M268–273 funcțional, fără capturi sau verdict vizual.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        report.update(functional="FAIL", stage=admin.stage, error=type(exc).__name__, lines=frames)
        print("FAIL administrare", admin.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (target / "audit.json").write_text(json.dumps(report, indent=2))
