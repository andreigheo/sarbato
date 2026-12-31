#!/usr/bin/env python3
"""M210. Retract a private, unsent RFQ with no vendor recipients."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_catalog", Path(__file__).with_name("android-vendors-flow.py"))
vendors = module_from_spec(spec)
spec.loader.exec_module(vendors)
runner, c, w, qa, require = vendors.runner, vendors.c, vendors.w, vendors.qa, vendors.require
HEIGHT = 1057
TITLE = "Filmarea conferinței"
INITIAL = "O singură sesiune."
REVISED = "Două sesiuni în aceeași zi."
REASON = "ProgramModificat"
IMPACT = "Cererea nu a fost trimisă. Destinatarii nu vor primi solicitarea."
STALE = "Cererea sau răspunsurile s-au modificat. Verifică din nou destinatarii."


def open_request(state, description):
    w.restore()
    vendors.icon(vendors.catalog(), "Acțiuni pentru furnizori")
    w.wait_page("Acțiuni", c.TITLE, "Cereri de ofertă")
    c.click("Cereri de ofertă")
    w.wait_page("Cereri de ofertă", c.TITLE)
    c.controls(state + " · Oferte 0")
    c.click(TITLE)
    w.wait_page(TITLE, state, description, "Destinatari · 0")


def confirm_dialog():
    c.click("Retrage cererea")
    nodes = c.screen("Retragi cererea?")
    expected = " ".join((TITLE, IMPACT, "Motiv · " + REASON))
    require(any(" ".join(n.get("text", "").split()) == expected for n in nodes),
            "Dialogul nu precizează cererea, impactul și motivul.")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    required = {"marketplace.read", "rfq.read", "rfq.write", "rfq.send", "offer.read", "booking.read"}
    if not required <= grants:
        grants = runner.test_plan(owner, base, "PLUS")
    require(required <= grants, "Acces comercial incomplet.")
    vendors.audit(owner, base)

    def get(path):
        return qa.api._request(owner, base + path)

    def write(path, data, version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if version is None:
            headers["Idempotency-Key"] = str(uuid4())
        else:
            headers["If-Match"] = str(version)
        request = Request(qa.api._BASE + base + path, method="POST" if version is None else "PATCH",
                          headers=headers, data=json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Schița de test nu s-a salvat.")
            return json.load(response)["data"]

    c.step("M210 schiță privată fără destinatari")
    deadline = datetime.now(timezone.utc) + timedelta(days=14)
    created = write("/rfqs", dict(title=TITLE, category="VIDEOGRAPHY", currency="RON",
                                  description=INITIAL, responseDeadline=deadline.isoformat(timespec="seconds")))
    key = str(UUID(created["id"]))
    route = "/rfqs/" + key
    initial_version = created["version"]

    def audit(description, version, cancelled=False):
        status = "CANCELLED" if cancelled else "DRAFT"
        listed, = get("/rfqs")["items"]
        detail = get(route)
        preview = get(route + "/recipient-preview")
        require(detail == listed and detail["id"] == key and detail["workspaceId"] == base.split("/")[-1]
                and detail["createdById"] == str(runner.current_fixture[0])
                and detail["version"] == version and detail["status"] == status
                and detail["title"] == TITLE and detail["description"] == description
                and detail["cancellationReason"] == (REASON if cancelled else None),
                "Starea, motivul sau versiunea cererii nu corespund.")
        require(detail["sentAt"] is None and detail["awardedOfferId"] is None
                and detail["recipients"] == [] and detail["progress"]["total"] == detail["offerCount"] == 0
                and preview["rfq"]["id"] == key and preview["rfq"]["version"] == version
                and not preview["items"] and preview["canSend"] is False
                and not get("/offers")["items"] and not get("/bookings")["items"],
                "Schița nu mai este izolată.")
        c.note("verified", status=status, version=version, recipients=0, offers=0)

    audit(INITIAL, initial_version)
    open_request("Schiță", INITIAL)
    c.step("M210 verificarea versiunii la retragere")
    c.fill("Motivul retragerii", REASON)
    write(route, {"description": REVISED}, initial_version)
    revised_version = initial_version + 1
    c.click("Retrage cererea")
    c.screen(STALE)
    c.capture("M210-conflict", HEIGHT)
    c.dialog_button("Am înțeles")
    w.wait_page(TITLE, "Schiță", REVISED, "Destinatari · 0")
    audit(REVISED, revised_version)

    c.step("M210 impactul afișat și anularea retragerii")
    c.fill("Motivul retragerii", REASON)
    confirm_dialog()
    c.capture("M210", HEIGHT)
    c.dialog_button("Anulează")
    require(c.controls("Motivul retragerii", editor=True).get("text") == REASON,
            "Anularea a șters motivul.")
    audit(REVISED, revised_version)

    c.step("M210 retragere confirmată o singură dată")
    confirm_dialog()
    c.dialog_button("Retrage")
    w.wait_page(TITLE, "Anulată", REVISED, "Destinatari · 0")
    audit(REVISED, revised_version + 1, True)
    c.capture("M210-cancelled", HEIGHT)

    c.step("M210 recitire după repornire")
    open_request("Anulată", REVISED)
    c.controls("Redeschide cererea")
    audit(REVISED, revised_version + 1, True)
    w.assert_empty(owner, base)
    w.restore()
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
        print("PASS retragere cerere, conflict de versiune, anulare, impact și recitire fără destinatari.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL retragere", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
