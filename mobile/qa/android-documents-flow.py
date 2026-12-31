#!/usr/bin/env python3
"""Private M090, M212–213. Link one PDF, reopen its category and verify the exported ZIP."""
from contextlib import contextmanager
from datetime import date
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
from pathlib import Path
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID, uuid4
from zipfile import ZipFile
import json
import re
import shlex
import signal
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
from android_profiles import _layout as ui
from android_resume_inflight import _turn

spec = spec_from_file_location("document_seed", Path(__file__).with_name("android-budget-edit-flow.py"))
edit = module_from_spec(spec)
spec.loader.exec_module(edit)
runner, c, w, qa, require = edit.runner, edit.c, edit.w, edit.qa, edit.require
HEIGHT = 1056
PICKERS = {"com.android.documentsui", "com.google.android.documentsui"}
DOWNLOADS = "content://media/external_primary/downloads"
PORT = "tcp:59000"
FOLDER = "Facturi și chitanțe"
EXPENSE = "SunetLocal"


def sample_pdf():
    stream = f"BT /F1 14 Tf 30 180 Td (Sarbato QA {uuid4().hex[:12]}) Tj ET\n".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 360 240] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"endstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    content = b"%PDF-1.4\n"
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(len(content))
        content += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    start = len(content)
    content += b"xref\n0 6\n0000000000 65535 f \n"
    for offset in offsets:
        content += b"%010d 00000 n \n" % offset
    return content + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % start


@contextmanager
def local_storage():
    # Nest signs the loopback MinIO URL. Do not rewrite signatures or use another mapping.
    def routes():
        return [r.split()[-2:] for r in c.local.adb("reverse", "--list").decode().splitlines()
                if len(r.split()) >= 2 and r.split()[-2] == PORT]
    require(not routes(), "Există deja o mapare pentru stocare.")
    c.local.adb("reverse", "--no-rebind", PORT, PORT)
    try:
        require(routes() == [[PORT, PORT]], "Mapare locală neconfirmată.")
        yield
    finally:
        require(routes() == [[PORT, PORT]], "Maparea nu mai aparține testului.")
        c.local.adb("reverse", "--remove", PORT)
        require(not routes(), "Mapare rămasă după test.")


def read_uri(uri):
    return c.local.adb("exec-out", "content", "read", "--uri", uri)


@contextmanager
def download(name, mime, initial):
    # The source PDF is created in Downloads before opening the picker.
    require(re.fullmatch(r"QA[0-9a-f]{16}\.(pdf|zip)", name), "Nume de test invalid.")

    def content(*args):
        return c.local.shell(shlex.join(["content", *args])).strip()

    def find():
        data = content("query", "--uri", DOWNLOADS, "--projection", "_id",
                       "--where", "_display_name='" + name + "'")
        if data == b"No result found.":
            return None
        match = re.fullmatch(rb"Row: 0 _id=(\d+)", data)
        require(match is not None, "Fișierul nu poate fi identificat unic.")
        return DOWNLOADS + "/" + match[1].decode("ascii")

    require(find() is None, "Nume deja utilizat.")
    uri = None
    try:
        previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT})
        try:
            content("insert", "--uri", DOWNLOADS, "--bind", "_display_name:s:" + name,
                    "--bind", "mime_type:s:" + mime, "--bind", "relative_path:s:Download/")
            uri = find()
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
        require(uri is not None, "MediaStore nu a înregistrat fișierul.")
        subprocess.run(["adb", "-s", c.local.SERIAL, "shell", "-T", "content", "write", "--uri", uri],
                       input=initial, timeout=16, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        require(read_uri(uri) == initial, "Conținut inițial diferit.")
        yield uri
    finally:
        current = find()
        if current is not None:
            require(current == uri, "Fișierul a fost înlocuit în afara probei.")
            content("delete", "--uri", uri)
            require(find() is None, "Fișier rămas pe dispozitiv.")
            c.note("removed", mime=mime)


def picker():
    return [n for n in c.local.snapshot() if n.get("package") in PICKERS and n.get("enabled") == "true"]


def choose_file(name):
    opened = False
    downloads = False
    deadline = monotonic() + 30
    while monotonic() < deadline:
        nodes = picker()
        files = [n for n in nodes if n.get("text") == name and n.get("class") == "android.widget.TextView"]
        if len(files) == 1:
            c.rotation.tap(files[0])
            return
        if not downloads:
            folder = next((n for n in nodes if n.get("text") in {"Downloads", "Descărcări"}
                           and n.get("resource-id") == "android:id/title"), None)
            if folder is not None and opened:
                c.rotation.tap(folder)
                downloads = True
            elif not opened:
                drawer = next((n for n in nodes if n.get("content-desc", "").casefold() in
                               {"show roots", "afișează rădăcinile", "show navigation drawer"}
                               or n.get("class") == "android.widget.ImageButton"
                               and n.get("bounds", "").startswith("[0,")), None)
                if drawer is not None:
                    c.rotation.tap(drawer)
                    opened = True
        sleep(.4)
    raise c.rotation.Failure("Fișierul sintetic lipsește din selector.")


def archive_uri(name):
    require(re.fullmatch(r"QA[0-9a-f]{16}\.zip", name), "Nume ZIP invalid.")
    data = c.local.shell(shlex.join(["content", "query", "--uri", DOWNLOADS, "--projection", "_id",
                                    "--where", "_display_name='" + name + "'"])).strip()
    if data == b"No result found.":
        return None
    match = re.fullmatch(rb"Row: 0 _id=(\d+)", data)
    require(match is not None, "Arhivă neidentificată unic.")
    return DOWNLOADS + "/" + match[1].decode("ascii")


@contextmanager
def save_archive(name):
    # Create a unique new file. Never approve a system replacement dialog.
    require(archive_uri(name) is None, "Destinație deja ocupată.")
    deadline = monotonic() + 35
    opened = selected = edited = False
    while monotonic() < deadline:
        nodes = picker()
        if not opened:
            drawer = next((n for n in nodes if n.get("class") == "android.widget.ImageButton"
                           and n.get("bounds", "").startswith("[0,")), None)
            if drawer is not None:
                c.rotation.tap(drawer)
                opened = True
        elif not selected:
            folder = next((n for n in nodes if n.get("text") in {"Downloads", "Descărcări"}
                           and n.get("resource-id") == "android:id/title"), None)
            if folder is not None:
                c.rotation.tap(folder)
                selected = True
        else:
            fields = [n for n in nodes if n.get("class") == "android.widget.EditText"]
            if len(fields) == 1 and not edited and fields[0].get("text") in {"Documente.zip", "Documente"}:
                c.rotation.tap(fields[0])
                c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(fields[0].get("text"))))
                c.local.shell("input", "text", name)
                if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
                    c.local.shell("input", "keyevent", "KEYCODE_BACK")
                edited = True
            elif edited and len(fields) == 1 and fields[0].get("text") == name:
                buttons = [n for n in nodes if n.get("class") == "android.widget.Button"
                           and n.get("text", "").casefold() in {"save", "salvează"}]
                if len(buttons) == 1:
                    require(archive_uri(name) is None, "Destinație modificată.")
                    c.rotation.tap(buttons[0])
                    break
        sleep(.4)
    else:
        c.note("archive-picker", opened=opened, selected=selected, edited=edited)
        raise c.rotation.Failure("Selectorul nu a confirmat destinația.")
    try:
        w.wait_page("Descărcare", "Fișierul a fost salvat.")
        uri = archive_uri(name)
        require(uri is not None, "Arhiva lipsește.")
        yield uri
    finally:
        uri = archive_uri(name)
        if uri is not None:
            c.local.shell("content", "delete", "--uri", uri)
            require(archive_uri(name) is None, "Arhivă rămasă pe dispozitiv.")
            c.note("removed", mime="application/zip")


def seed(owner, base):
    _, line = edit.seed(owner, base, with_payment=False)
    payload = dict(description=EXPENSE, amountMinor=32000, budgetItemId=line,
                   expenseDate=date.today().isoformat(), status="PLANNED")
    req = Request(qa.api._BASE + base + "/expenses", method="POST", data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                           "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(req, timeout=16) as response:
        require(response.status == 201, "Cheltuială neconfirmată.")
        expense = json.load(response)["data"]
    require(expense["status"] == "PLANNED" and base == "/workspaces/" + expense["workspaceId"],
            "Cheltuială neașteptată.")
    return str(UUID(expense["id"]))


def open_documents():
    w.restore()
    w.enter_more()
    c.click("Documente")
    w.wait_page("Documente", "Încarcă document")


def populated_library(name, *, inside=False):
    # M090 groups receipts by documentType. A category is not a custom folderId.
    markers = () if inside else ("Dosare", FOLDER, "1 document")
    nodes = w.wait_page(FOLDER if inside else "Documente", *markers, "Recente", name,
                        "Disponibil", "Exportă documente")
    labels = [n.get("text") for n in nodes]
    require(labels.count(name) == labels.count("Disponibil") == 1 and "Nu am găsit documente." not in labels
            and (not inside or {"Dosare", "1 document"}.isdisjoint(labels)),
            "M090 — conținut duplicat, gol sau dosar nedeschis.")

    def row(title, detail):
        # Match both captions on the same tappable row, not two unrelated TextViews.
        item, = [node for node in nodes if node.get("clickable") == "true"
                 and {title, detail} <= {child.get("text") for child in node.iter("node")}]
        x, y, right, bottom = map(int, re.findall(r"-?\d+", item.get("bounds")))
        require(item.get("enabled") == item.get("focusable") == "true" and min(right-x, bottom-y) >= 60
                and 0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT - 30,
                "M090 — rând indisponibil, decupat sau sub 48 dp.")
        return item

    row(name, "Disponibil")
    if not inside:
        return row(FOLDER, "1 document")


def export_selection(count):
    # This is a read-only live region. Measure the label itself and require the
    # separate download control to be entirely visible and at least 48 dp.
    label = f"Documente selectate · {count} din 1"
    nodes = w.wait_page("Export", label, "Descarcă arhiva")
    status, = [n for n in nodes if n.get("text") == label and n.get("class") == "android.widget.TextView"]
    action, = [n for n in nodes if n.get("text") == "Descarcă arhiva" and n.get("class") == "android.widget.Button"]
    sx, sy, sr, sb = map(int, re.findall(r"-?\d+", status.get("bounds")))
    x, y, r, b = map(int, re.findall(r"-?\d+", action.get("bounds")))
    c.note("export-selection", count=count, status=[sx, sy, sr, sb], action=[x, y, r, b])
    require(0 <= sx < sr <= 500 and 0 <= x < r <= 500 and 0 <= sy < sb <= y < b <= HEIGHT - 30
            and sb-sy >= 15 and min(r-x,b-y) >= 60 and action.get("enabled") == ("true" if count else "false"),
            "M213 — total sau buton decupat, suprapus ori cu stare greșită.")


def rotate_import(name, documents):
    profile = ("500x1056", "200", "1.0", "no", False)
    require(ui.display() == profile, "M212 — profil inițial diferit.")
    before = c.rotation.activity()
    try:
        wide = _turn(c, before, "1056x500")
        w.wait_page("Document nou", name)
        ui.capture(c.target / "M212-linked-landscape.png", 1056, 500)
        restored = _turn(c, wide, profile[0])
        rows = w.wait_page("Document nou", name, "Tip · " + FOLDER, "Clasificare privată · organizatori")
        private, = [n for n in rows if n.get("text") == "Clasificare privată · organizatori"]
        require(private.get("checked") == "true" and c.rotation.activity() == restored and not documents()
                and any(n.get("text", "").startswith("Legat de · " + EXPENSE) for n in rows),
                "M212 — legătura sau clasificarea s-a pierdut la rotire ori salvare prematură.")
        c.capture("M212-linked-portrait", HEIGHT)
        c.note("import-return", rotations=2, linked=True, private=True, uploaded=False)
    finally:
        if ui.display()[0] != profile[0]:
            ui.shell("wm", "size", profile[0])
            sleep(2)
        require(ui.display() == profile, "M212 — profilul inițial nu a revenit.")


def rotate_destination():
    profile = ("500x1056", "200", "1.0", "no", False)
    require(ui.display() == profile, "M213 — profil inițial diferit.")
    try:
        for size in (profile[0], "1056x500", profile[0]):
            if ui.display()[0] != size:
                ui.shell("wm", "size", size)
                sleep(1)
            deadline = monotonic() + 16
            while monotonic() < deadline:
                fields = [n for n in picker() if n.get("class") == "android.widget.EditText"]
                if len(fields) == 1 and fields[0].get("text") in {"Documente.zip", "Documente"}:
                    require(ui.display() == (size, *profile[1:]), "M213 — dimensiuni incorecte în selector.")
                    c.note("archive-destination", size=size)
                    break
                sleep(.4)
            else:
                raise c.rotation.Failure("M213 — destinația ZIP nu a rămas în selector.")
    finally:
        if ui.display()[0] != profile[0]:
            ui.shell("wm", "size", profile[0])
            sleep(2)
        require(ui.display() == profile, "M213 — profilul inițial nu a revenit.")


def cancel_archive_destination():
    c.click("Descarcă arhiva")
    c.screen("Descarci arhiva?")
    c.dialog_button("Descarcă")
    deadline = monotonic() + 16
    while monotonic() < deadline:
        fields = [n for n in picker() if n.get("class") == "android.widget.EditText"]
        if len(fields) == 1 and fields[0].get("text") in {"Documente.zip", "Documente"}:
            break
        sleep(.3)
    else:
        raise c.rotation.Failure("M213 — selectorul de destinație nu a apărut.")
    for _ in range(4):
        packages = {n.get("package") for n in c.local.snapshot() if n.get("package")}
        if packages == {c.local.PKG}:
            return
        require(packages and packages <= PICKERS, "M213 — fereastră neașteptată la anulare.")
        c.local.shell("input", "keyevent", "KEYCODE_BACK")
        sleep(.45)
    raise c.rotation.Failure("M213 — selectorul nu a revenit la aplicație.")


def exercise(owner):
    try:
        verify_document(owner)
    except Exception:
        # Cancel only a picker opened by this isolated run before the runner
        # attempts logout. Otherwise DocumentsUI can obscure the welcome page.
        for _ in range(4):
            packages = {n.get("package") for n in c.local.snapshot() if n.get("package")}
            if not packages or not packages <= PICKERS:
                break
            c.back()
            sleep(.4)
        raise


def verify_document(owner):
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PLUS")
    require({"budget.write", "budget.read", "expense.write", "expense.read", "document.read",
             "document.write", "document.upload", "document.download", "document.delete"} <= grants,
            "Drepturi incomplete pentru documente.")
    workspace = str(UUID(base.split("/")[-1]))
    scope = "?workspaceId=" + workspace
    expense = seed(owner, base)
    name = "QA" + uuid4().hex[:16] + ".pdf"
    pdf = sample_pdf()
    digest = sha256(pdf).hexdigest()

    def documents():
        return qa.api._request(owner, "/documents" + scope)["items"]

    def inspect():
        item, = documents()
        doc_id = str(UUID(item["id"]))
        doc = qa.api._request(owner, "/documents/" + doc_id + scope)
        version, = doc["versions"]
        link, = doc["links"]
        require(doc["workspaceId"] == workspace and doc["id"] == doc_id and doc["title"] == name
                and doc["createdById"] == str(runner.current_fixture[0]) and doc["vendorOrganizationId"] is None
                and doc["documentType"] == "EXPENSE_RECEIPT" and doc["classification"] == "WEDDING_PRIVATE"
                and not doc["grants"] and doc["currentVersionId"] == version["id"]
                and version["contentType"] == "application/pdf" and version["contentHash"] == digest
                and int(version["sizeBytes"]) == len(pdf) and version["fileNameSnapshot"] == name
                and version["versionNumber"] == 1 and link["workspaceId"] == workspace
                and link["resourceType"] == "EXPENSE" and link["resourceId"] == expense,
                "Documentul, accesul sau asocierea nu corespund.")
        return doc_id, version["id"], doc["status"]

    def cleanup():
        if not documents():
            return
        key, _, _ = inspect()
        removed = qa.api._request(owner, "/documents/" + key + scope, method="DELETE", csrf=qa.workspace.csrf(owner))
        require(removed["id"] == key and removed["status"] == "DELETED" and not documents(),
                "Ștergerea documentului sintetic nu s-a confirmat.")
        c.note("document-removed")

    require(not documents(), "Dosar neizolat.")
    runner.current_fixture[2].callback(cleanup)
    with local_storage():
        c.step("M212 selectarea PDF și legarea de cheltuiala planificată")
        open_documents()
        c.screen("Nu am găsit documente.")
        with download(name, "application/pdf", pdf):
            c.click("Încarcă document")
            choose_file(name)
            deadline = monotonic() + 20
            while monotonic() < deadline:
                nodes = c.rotation.snapshot()
                labels = {n.get("text") for n in nodes}
                if "Previzualizarea nu este disponibilă. Verifică fișierul ales înainte de salvare." in labels:
                    c.note("preview-unavailable")
                    c.dialog_button("Am înțeles")
                    break
                if "Document nou" in labels and name in labels:
                    break
                sleep(.4)
            w.wait_page("Document nou", name)
            c.click("Leagă de o înregistrare")
            c.click("Cheltuială")
            c.screen("Cheltuială")
            row, = [n for n in c.rotation.snapshot() if n.get("text", "").startswith(EXPENSE + " · ")]
            c.capture("M212-target", HEIGHT)
            c.rotation.tap(row)
            c.controls("Tip · " + FOLDER)
            require(any(n.get("text", "").startswith("Legat de · " + EXPENSE) for n in c.rotation.snapshot())
                    and not documents(), "Asociere neconfirmată sau salvare prematură.")
            c.capture("M212", HEIGHT)
            c.step("M212 rotirea cu PDF importat și cheltuială asociată înainte de salvare")
            rotate_import(name, documents)
            c.click("Salvează")
            try:
                w.wait_page(name, FOLDER, "Document privat al organizatorilor", "Deschide cheltuiala")
            except c.rotation.Failure:
                visible = {n.get("package") for n in c.local.snapshot() if n.get("package")}
                if visible == {c.local.PKG}:
                    c.capture("document-unexpected", HEIGHT)
                c.note("document-state", count=len(documents()))
                raise
            deadline = monotonic() + 120
            while True:
                expected = inspect()
                if expected[2] == "AVAILABLE":
                    break
                require(expected[2] == "PROCESSING" and monotonic() < deadline, "Document indisponibil.")
                sleep(2)
            if not any(n.get("text") == "Disponibil" for n in c.rotation.snapshot()):
                c.click("Verifică starea")
            w.wait_page(name, "Disponibil", "Deschide cheltuiala")
            c.capture("M212-linked", HEIGHT)
            c.click("Deschide cheltuiala")
            w.wait_page("Cheltuială", edit.LINE, EXPENSE)

        c.step("M090 lista populată după repornire, dosarul și revenirea")
        open_documents()
        require(inspect() == expected, "Versiune schimbată la repornire.")
        folder = populated_library(name)
        c.capture("M090", HEIGHT)
        c.rotation.tap(folder)
        populated_library(name, inside=True)
        c.capture("M090-folder", HEIGHT)
        c.back()
        populated_library(name)
        require(inspect() == expected, "Document modificat la revenirea din dosar.")
        c.note("library-verified", folder=FOLDER, documents=1, status="AVAILABLE", returned=True)

        c.step("M213 selecție, anulare și verificarea arhivei după repornire")
        c.click("Exportă documente")
        w.wait_page("Export", FOLDER + " · 1", "Toate datele")
        c.capture("M213-empty-selection", HEIGHT)
        export_selection(0)
        c.click(FOLDER + " · 1")
        c.click("Alege individual · " + FOLDER)
        rows = w.wait_page("Export", "Ascunde · " + FOLDER)
        chosen, = [n for n in rows if n.get("text", "").startswith(name + " · ")]
        require(chosen.get("checked") == "true", "Fișier neluat în selecție.")
        c.capture("M213", HEIGHT)
        export_selection(1)
        c.click("Descarcă arhiva")
        c.screen("Descarci arhiva?")
        c.dialog_button("Anulează")
        export_selection(1)
        c.step("M213 anularea destinației păstrează selecția după verificarea accesului")
        cancel_archive_destination()
        rows = w.wait_page("Export", "Ascunde · " + FOLDER, "Toate datele")
        chosen, = [n for n in rows if n.get("text", "").startswith(name + " · ")]
        require(chosen.get("checked") == "true" and inspect() == expected,
                "M213 — documentul sau selecția nu s-a păstrat.")
        export_selection(1)
        c.capture("M213-cancelled", HEIGHT)
        c.note("archive-picker-return", selected=1, unchanged=True)
        output = "QA" + uuid4().hex[:16] + ".zip"
        c.click("Descarcă arhiva")
        c.dialog_button("Descarcă")
        c.step("M213 două rotiri cu selectorul ZIP deschis înainte de confirmare")
        rotate_destination()
        with save_archive(output) as uri:
            with ZipFile(BytesIO(read_uri(uri))) as archive:
                entry, = archive.infolist()
                require(entry.filename == FOLDER + "/1-" + name and entry.file_size == len(pdf)
                        and archive.read(entry) == pdf, "Conținut ZIP incorect.")
            c.capture("M213-saved", HEIGHT)
            c.note("archive-verified", entries=1, size=len(pdf))
        require(inspect() == expected and not qa.api._request(owner, base + "/payments")["items"],
                "Exportul a modificat documentul sau a înregistrat o plată.")
        w.assert_empty(owner, base)
        cleanup()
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
        print("PASS document privat, asociere, export ZIP, integritate și curățare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL documente", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
