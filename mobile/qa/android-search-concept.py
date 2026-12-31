#!/usr/bin/env python3
"""M055 · android-search-concept.py OUTPUT · o captură localQa, PostgreSQL și MinIO temporare."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import re
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

from PIL import Image

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name("android-search-" + name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


v, d = load("vendors"), load("document")
f, c, w, qa, runner, require = v.f, v.c, v.w, v.qa, v.runner, v.require
local, rotation, ui = v.local, v.rotation, v.ui
docs = d.docs
# The imported helpers normally have separate app sessions and event titles.
docs.c, docs.w = c, w
TERM, TASK, DUE, DOC = "Aria", "Compară ofertele Aria", "Avans Aria", "Contract Aria.pdf"
AMOUNT, BALANCE, PROCESSING = 100_000, "1.000,00 RON", "În verificare"
REMAINING = "Rest de plată · " + BALANCE
EXPECTED = (("SARCINI", TASK, "De făcut"), ("FURNIZORI", f.FIRST, f.REGION),
            ("PLĂȚI", DUE, "De plată", BALANCE), ("DOCUMENTE", DOC, PROCESSING))


def isolated_port():
    env = qa.private_env()
    require(len(env) == 5 and all(env.values()), "Lipsesc baza sau depozitul temporar.")
    port = int(env["SARBATO_QA_STORAGE_PORT"])
    require(10000 <= port <= 65535 and port != 59000
            and re.fullmatch("qa[a-f0-9]{16}", env["SARBATO_QA_STORAGE_USER"])
            and re.fullmatch("[a-f0-9]{40}", env["SARBATO_QA_STORAGE_KEY"]), "Depozit neizolat.")
    return f"tcp:{port}"


def upload(name, pdf):
    require(docs.PORT == isolated_port() and docs.PORT not in (rotation.DEVICE_PORT, f"tcp:{rotation.API[1]}"),
            "Port de stocare diferit sau deja folosit.")
    with docs.local_storage():
        docs.open_documents()
        c.screen("Nu am găsit documente.")
        with docs.download(name, "application/pdf", pdf):
            c.click("Încarcă document")
            docs.choose_file(name)
            deadline = monotonic() + 22
            while monotonic() < deadline:
                texts = {n.get("text") for n in rotation.snapshot()}
                if "Previzualizarea nu este disponibilă. Verifică fișierul ales înainte de salvare." in texts:
                    c.dialog_button("Am înțeles")
                    break
                if {"Document nou", name} <= texts:
                    break
                sleep(.4)
            private = "Clasificare privată · organizatori"
            nodes = w.wait_page("Document nou", name, "Tip · " + d.CATEGORY, private)
            toggle, = [n for n in nodes if n.get("text") == private]
            require(toggle.get("checked") == "true", "PDF fără clasificare privată.")
            # Keep the unique MediaStore name for verified removal. Change only the title.
            c.click("Titlu, descriere și dosar")
            field = c.controls("Titlu", editor=True)
            require(field.get("text") == name, "Titlu inițial diferit de fișierul de test.")
            rotation.tap(field)
            local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(name)))
            local.shell("input", "text", DOC.replace(" ", "%s"))
            if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
                c.back()
                sleep(.3)
            require(c.controls("Titlu", editor=True).get("text") == DOC, "Titlu de document incorect.")
            c.click("Ascunde detaliile")
            c.click("Salvează")
            w.wait_page(DOC, d.CATEGORY, d.PRIVATE, PROCESSING, name)
    c.note("synthetic-upload", mediaStoreRemoved=True, storageRouteRemoved=True, status="PROCESSING")


def document(owner, workspace, user, stack):
    name = "QA" + uuid4().hex[:16] + ".pdf"
    pdf = docs.sample_pdf()
    scope = "?workspaceId=" + workspace
    listing = "/documents" + scope
    filtered = listing + "&search=" + TERM

    def items(path):
        data = qa.api._request(owner, path)
        require(not data.get("nextCursor"), "Pagini suplimentare de documente.")
        return data["items"]

    def inspect():
        row, = items(listing)
        key = str(UUID(row["id"]))
        require(row["title"] == DOC and row["workspaceId"] == workspace and row["createdById"] == user,
                "Documentul nu aparține probei.")
        doc = qa.api._request(owner, "/documents/" + key + scope)
        version, = doc["versions"]
        require(doc["id"] == key and doc["workspaceId"] == workspace and doc["createdById"] == user
                and doc["title"] == DOC and doc["documentType"] == "OTHER"
                and doc["classification"] == "WEDDING_PRIVATE" and doc["vendorOrganizationId"] is None
                and not doc.get("folderId") and not doc["links"] and not doc["grants"]
                and doc["currentVersionId"] == version["id"] and version["versionNumber"] == 1
                and version["fileNameSnapshot"] == name and version["contentType"] == "application/pdf"
                and int(version["sizeBytes"]) == len(pdf) and version["contentHash"] == sha256(pdf).hexdigest(),
                "Identitatea, conținutul sau accesul la PDF diferă.")
        return row, doc

    def cleanup():
        if not items(listing):
            return
        _, doc = inspect()
        deleted = qa.api._request(owner, "/documents/" + doc["id"] + scope, method="DELETE",
                                  csrf=qa.workspace.csrf(owner))
        require(deleted["id"] == doc["id"] and deleted["status"] == "DELETED"
                and not items(listing) and not items(filtered), "PDF sintetic rămas în listă.")
        c.note("removed-synthetic-document")

    def audit():
        row, doc = inspect()
        match, = items(filtered)
        require(match["id"] == doc["id"] and match["title"] == DOC and match["workspaceId"] == workspace
                and match["status"] == doc["status"] == row["status"] == "PROCESSING",
                "Documentul nu este în verificare în ambele liste și în fișă.")
        return doc["id"], doc["currentVersionId"]

    require(not items(listing) and not items(filtered), "Document preexistent.")
    stack.callback(cleanup)
    try:
        upload(name, pdf)
    except (Exception, SystemExit, KeyboardInterrupt):
        for _ in range(4):
            packages = {n.get("package") for n in local.snapshot() if n.get("package")}
            if not packages or not packages <= docs.PICKERS:
                break
            c.back()
            sleep(.4)
        raise
    return audit


def planning(owner, base):
    read = lambda suffix: qa.api._request(owner, base + suffix)
    require(read("/budget")["plan"] is None and not read("/payment-schedules")["items"]
            and not read("/payments")["items"], "Buget sau plăți preexistente.")
    task = str(UUID(f.post(owner, base + "/tasks", dict(title=TASK))["id"]))
    data = dict(name="Buget conferință", targetTotalMinor=AMOUNT, contingencyPercent=0, status="ACTIVE")
    request = Request(qa.api._BASE + base + "/budget", method="PUT", data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 200 and base == "/workspaces/" + json.load(response)["data"]["workspaceId"],
                "Buget din alt eveniment.")
    category = f.post(owner, base + "/budget/categories", dict(name="Muzică", allocatedMinor=AMOUNT, position=0))
    item = f.post(owner, base + "/budget/items", dict(categoryId=category["id"], name="Sonorizare",
                  estimatedMinor=AMOUNT, committedMinor=AMOUNT))
    due = (datetime.now(timezone.utc) + timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    schedule = f.post(owner, base + "/payment-schedules", dict(budgetItemId=item["id"], name=DUE,
                      amountMinor=AMOUNT, currency="RON", dueAt=due, sequence=1))
    payment = str(UUID(schedule["id"]))

    def audit(ids):
        hits = read("/search?q=" + TERM)["items"]
        require([(r["type"], r["id"], r["title"], r["subtitle"], r["href"]) for r in hits] == [
            ("task", task, TASK, "not_started", "/plan?task=" + task),
            ("vendor", ids[f.FIRST], f.FIRST, "music", "/marketplace/" + f.FIRST.lower()),
            ("payment_schedule", payment, DUE, "Plată · upcoming", "/payments?schedule=" + payment)],
            "Rezultate API neașteptate sau în altă ordine.")
        budget = read("/budget")
        group, = budget["categories"]
        expense, = budget["items"]
        entry, = read("/payment-schedules")["items"]
        require(all(base == "/workspaces/" + r["workspaceId"] for r in (budget["plan"], group, expense, entry))
                and budget["plan"]["currency"] == entry["currency"] == "RON"
                and group["id"] == category["id"] == expense["categoryId"]
                and expense["id"] == item["id"] == entry["budgetItemId"]
                and entry["id"] == payment and entry["name"] == DUE and entry["status"] == "UPCOMING"
                and budget["summary"]["targetTotalMinor"] == group["allocatedMinor"] == expense["committedMinor"]
                == entry["amountMinor"] == AMOUNT and entry["paidMinor"] == expense["paidMinor"] == 0
                and not read("/payments")["items"], "Tranșă sau sold incorect.")

    return audit


def checked_tree():
    nodes = local.snapshot()
    allowed = {"", "Înapoi", "Căutare", v.FIELD, v.CLEAR, "×", TERM, "A", REMAINING,
               *(value for group in EXPECTED for value in group)}
    require(nodes and all(n.get("package") == local.PKG and all(n.get(k, "") in allowed for k in
            ("text", "content-desc", "hint", "hint-text", "error", "state-description")) for n in nodes),
            "Altă fereastră sau text nepermis. Captură refuzată.")

    def one(attr, value):
        node, = [n for n in nodes if n.get(attr) == value]
        return node

    bounds = lambda n: ui.bounds(n.attrib)
    field, = rotation.fields(nodes)
    clear, back = one("content-desc", v.CLEAR), one("content-desc", "Înapoi")
    viewport = bounds(one("class", "android.widget.ScrollView"))
    rows = [n for n in nodes if n.get("clickable") == "true" and n not in (field, clear, back)]
    require(viewport == (0, 0, 500, 1025) and field.get("text") == TERM and len(rows) == 4
            and bounds(one("text", "Căutare"))[3] <= bounds(field)[1], "Profil, termen sau număr de rânduri diferit.")
    for node in (field, clear, back, *rows):
        x, y, r, b = bounds(node)
        require(node.get("enabled") == node.get("focusable") == node.get("clickable") == "true"
                and 0 <= x < r <= 500 and 0 <= y < b < viewport[3] and min(r-x, b-y) >= 60,
                "Comandă decupată sau sub 48 dp.")
    boxes = {"field": bounds(field)}
    edge = max(bounds(field)[3], bounds(clear)[3])
    for row, (group, *labels) in zip(rows, EXPECTED):
        heading = bounds(one("text", group))
        left, top, right, bottom = bounds(row)
        require(edge <= heading[1] < heading[3] <= top and 0 <= heading[0] < heading[2] <= 500,
                "Grupuri suprapuse sau în altă ordine.")
        texts = [n.get("text") for n in row.iter("node") if n.get("text")]
        if group == "FURNIZORI" and texts[:1] == ["A"]:
            texts = texts[1:]
        require(texts == labels, "Titlu, stare sau sold asociat altui rezultat.")
        parts = [bounds(one("text", text)) for text in labels]
        require(all(left <= x < r <= right and top <= y < b <= bottom for x, y, r, b in parts)
                and parts[0][3] <= parts[1][1], "Conținut suprapus sau ieșit din rând.")
        if group == "PLĂȚI":
            require(one("content-desc", REMAINING).get("text") == BALANCE
                    and max(parts[0][2], parts[1][2]) <= parts[2][0], "Sold absent sau suprapus.")
        boxes[group] = dict(heading=heading, row=bounds(row), texts=parts)
        edge = bottom
    return boxes


def capture():
    w.wait_page("Căutare", *(value for group in EXPECTED for value in group))
    require(ui.display() == v.DISPLAY, "Profil de referință schimbat.")
    boxes = checked_tree()
    png = local.adb("exec-out", "screencap", "-p")
    require(checked_tree() == boxes, "Rezultate schimbate în timpul capturii.")
    with Image.open(BytesIO(png)) as image:
        require(image.format == "PNG" and image.size == (500, 1055), "Altă dimensiune.")
        image.verify()
    with (c.target / "M055.png").open("xb") as file:
        file.write(png)
    c.note("concept", boxes=boxes, term=TERM, balance=BALANCE, document=PROCESSING, photos=False)


def exercise(owner):
    require(ui.display() == v.DISPLAY and ui.PKG == local.PKG and ui.SERIAL == local.SERIAL,
            "Profil localQa diferit de referință.")
    c.step("M212 · PDF privat în depozitul temporar, înaintea creării furnizorilor")
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PLUS")
    user, handle, stack = runner.current_fixture
    workspace = str(UUID(base.split("/")[-1]))
    require(handle is owner and base == "/workspaces/" + workspace and
            {"planning.read", "task.read", "task.write", "budget.read", "budget.write", "payment.read",
             "payment.write", "marketplace.read", "document.read", "document.write", "document.upload",
             "document.delete"} <= grants and not qa.api._request(owner, base + "/search?q=" + TERM)["items"],
            "Identitate, acces sau termen inițial neconfirmat.")
    f.vendors.audit(owner, base)
    audit_doc = document(owner, workspace, user, stack)
    original = audit_doc()
    c.step("M055 · sarcină, tranșă viitoare și un singur furnizor potrivit din doi")
    audit_plan = planning(owner, base)
    ids = f.seed(owner, base)
    profiles = v.audit(owner, base, ids)
    audit_plan(ids)
    require(audit_doc() == original, "PDF schimbat după crearea furnizorilor.")
    runner.login.stop_localqa()
    c.launch()
    rotation.tap(runner.login.welcome())
    c.screen("Unde vrei să intri?")
    c.click("Evenimentele mele")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click(c.TITLE)
    w.home()
    w.enter_more()
    c.step("M055 · patru grupuri vizibile simultan")
    c.click(v.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(v.FIELD, TERM)
    c.click("Caută")
    capture()
    c.back()
    w.more()
    audit_plan(ids)
    require(audit_doc() == original and v.audit(owner, base, ids) == profiles, "Rezultate modificate.")
    c.click("Schimbă evenimentul")
    c.screen("Unde vrei să intri?")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    c.note("verified-before-cleanup", logout=True, paymentWrites=0, results=4, status="PROCESSING")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        docs.PORT = isolated_port()
        runner.run(exercise, 1055)
        events = [entry["event"] for entry in c.diagnostics]
        require(events.count("fixture-removed") == 2 and events.count("removed-synthetic-document") == 1
                and events.count("removed") == 1, "Curățare neconfirmată.")
        print("PASS M055 · patru rezultate sintetice, sold de 1.000,00 RON și PDF în verificare.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(frame.filename).name, frame.lineno) for frame in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
