#!/usr/bin/env python3
"""M158. Restore a published revision into a new private draft without changing publication."""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("preflight", Path(__file__).with_name("android-preflight-flow.py"))
pre = module_from_spec(spec)
spec.loader.exec_module(pre)
runner, c, w, qa, require = pre.runner, pre.c, pre.w, pre.qa, pre.require
HEIGHT, SITE = 1056, pre.SITE
PAYLOAD = ("document", "settings", "language", "contentHash")
RESTORE = "Restaurează versiunea 1"


def history(number, capture):
    pre.editor()
    c.click("Istoricul versiunilor")
    nodes = w.wait_page("Istoric", f"Versiunea {number}")
    c.capture(capture, HEIGHT)
    c.inspect_controls(tuple(f"Versiunea {n}" for n in range(number, 0, -1)) + (RESTORE,), nodes)


def ask():
    c.click(RESTORE)
    nodes = c.screen("Înlocuiești schița?")
    require(any("Versiunea 1 va deveni schița curentă." in n.get("text", "")
                and "Versiunea publicată nu se schimbă." in n.get("text", "") for n in nodes),
            "Dialogul nu identifică versiunea și efectul restaurării.")


def exercise(owner):
    c.sign_in()
    c.step("M158 · nuntă privată fără destinatari")
    base, initial = pre.prepare(owner)
    if re.fullmatch(r"/tmp/sarbato-registration-[A-Za-z0-9]{6}/[a-z0-9-]+", str(c.target)):
        with c.target.with_suffix(".event").open("x", encoding="utf-8") as marker:
            marker.write(c.TITLE + "\n")

    def get(path):
        return qa.api._request(owner, base + path)

    def write(path, data, method="POST", version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        if version is not None:
            headers["If-Match"] = str(version)
        request = Request(qa.api._BASE + base + path, method=method, headers=headers,
                          data=json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Pregătirea invitației a eșuat.")
            return json.load(response)["data"]

    def isolated():
        require(not get("/invitation-recipients")["items"] and not get("/campaigns")["items"]
                and not get("/rsvp-dashboard")["items"], "Destinatari, campanii sau răspunsuri neașteptate.")

    isolated()
    form = write(pre.FORM, {"config": dict(
        deadline=None, languages=["ro"], attendanceEnabled=True, perEventAttendance=True, allowEdits=True,
        plusOneQuestion=False, menuSelection=False, allergyCollection=False, accessibilityCollection=False,
        transportQuestion=False, accommodationQuestion=False, guestMessage=False)}, "PUT")
    write(pre.FORM + "/publish", {}, version=form["version"])
    write(SITE + "/publish", {}, version=initial["version"])
    live = get(SITE)
    first = live["published"]
    require(live["id"] == initial["id"] and live["accessPolicy"] == "token_only"
            and first == live["draft"] and first["id"] == initial["draft"]["id"]
            and first["versionNumber"] == 1 and first["publishedAt"] and first["language"] == "ro",
            "Versiunea publicată diferă de v1.")
    document, settings = deepcopy(first["document"]), deepcopy(first["settings"])
    document["sections"][0]["content"]["names"] = "Atelier Local"
    settings["colors"]["accent"] = "#126547"
    second = write(SITE + "/draft", dict(
        slug=live["slug"], accessPolicy="TOKEN_ONLY", defaultLanguage="en", availableLanguages=["ro", "en"],
        document=document, settings=settings), "PUT", live["version"])
    draft = second["draft"]
    require(draft["document"] == document and draft["settings"] == settings and draft["language"] == "en"
            and all(draft[key] != first[key] for key in PAYLOAD), "Schița v2 nu diferă suficient.")

    def audit(expected, count):
        site = get(SITE)
        current = site["draft"]
        require(site == expected and site["status"] == "published" and site["published"] == first
                and all(site[k] == live[k] for k in ("id", "workspaceId", "slug", "accessPolicy", "publishedAt"))
                and site["version"] == live["version"] + count - 1 and current["versionNumber"] == count
                and current["publishedAt"] is None, "Publicarea sau versiunea schiței s-a schimbat.")
        if count == 3:
            # Restore copies version.language, independent of the site's defaultLanguage.
            require(all(current[k] == first[k] for k in PAYLOAD), "Restaurarea nu reproduce v1.")
        versions = get(SITE + "/versions")
        rows = versions["items"]
        require(not versions.get("nextCursor") and len(rows) == count and len({r["id"] for r in rows}) == count,
                "Istoricul nu conține versiunile distincte așteptate.")
        for n, (row, source) in enumerate(zip(reversed(rows), (first, draft, current)), 1):
            require(row["versionNumber"] == n and row["isCurrentDraft"] is (n == count)
                    and row["isPublished"] is (n == 1) and all(row[k] == v for k, v in source.items()),
                    "Istoric sau marcaje de versiune incorecte.")
        isolated()
        c.note("verified", versions=count, published=1, draft=count, restored=count == 3, recipients=0, campaigns=0)
        return versions

    c.step("M158 · anulare fără modificări")
    before = audit(second, 2)
    pre.model.enter_studio()
    history(2, "M158")
    ask()
    c.capture("M158-confirm", HEIGHT)
    c.dialog_button("Anulează")
    c.controls("Istoric")
    c.controls(RESTORE)
    require(audit(second, 2) == before, "Istoric modificat după anulare.")

    c.step("M158 · restaurare v1 în v3 cu v2 păstrată")
    ask()
    c.dialog_button("Restaurează")
    pre.editor()
    restored = get(SITE)
    after = audit(restored, 3)
    c.step("M158 · recitire după repornire")
    pre.model.enter_studio()
    history(3, "M158-restored")
    c.controls("Restaurează versiunea 2")
    require(audit(restored, 3) == after, "Istoric modificat după repornire.")
    c.back()
    pre.editor()
    c.back()
    c.controls("PLANUL TĂU")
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
        runner.run(exercise, HEIGHT)
        print("PASS M158 anulare, restaurare v3, istoric și publicare v1 păstrate.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M158", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
