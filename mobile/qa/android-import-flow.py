#!/usr/bin/env python3
"""M187–189. Import a synthetic CSV through DocumentsUI and private NestJS."""
from contextlib import contextmanager, nullcontext
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID, uuid4
import json
import os
import re
import shlex
import signal
import struct
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("import_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
HEIGHT = 1281
REPEAT = sys.argv[2:] == ["repeat"]
PAGE = "Importă participanți"
PICKERS = {"com.android.documentsui", "com.google.android.documentsui"}
DOWNLOADS = "content://media/external_primary/downloads"
CSV = (b"Prenume,Nume,Grup,ContactCSV\n"
       b"Ioana,Marin,Program,ioana@qa.test\n"
       b"Dan,Pop,AltGrup,dan@qa.test\n"
       b"Radu,Stan,Respins,incomplet\n")


def tap(node):
    x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
    require(node.get("package") in PICKERS | {c.local.PKG} and node.get("enabled") == "true"
            and 0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT, "Control inaccesibil.")
    c.local.tap((x + right) // 2, (y + bottom) // 2)


def capture(name):
    require(c.rotation.snapshot(), "Selectorul trebuie închis înainte de captură.")
    image = c.local.adb("exec-out", "screencap", "-p")
    require(image.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", image[16:24]) == (500, HEIGHT),
            "Captura nu corespunde originalului.")
    with (c.target / (name + ".png")).open("xb") as file:
        file.write(image)


def click(text):
    # The common helper scrolls above 1000 px. Use the complete tall viewport here.
    for _ in range(6):
        nodes = c.rotation.snapshot()
        for node in nodes:
            if node.get("text", "").strip() == text and node.get("enabled") == "true":
                _, top, _, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
                if bottom - top >= 20 and 40 <= (top + bottom) // 2 < HEIGHT - 40:
                    tap(node)
                    return
        if not nodes or any(n.get("text") == "Se verifică…" for n in nodes):
            sleep(.4)
            continue
        require(not any(n.get("text") in {"Am înțeles", "Recitește"} for n in nodes), "Import nereușit.")
        # A long directory popup is narrower than the form beneath it.
        x = "360" if text == "Importă lista" else "477"
        c.local.shell("input", "swipe", x, "950", x, "570", "480")
        sleep(.4)
    raise c.rotation.Failure("Control absent din fluxul importului.")


@contextmanager
def local_table():
    # One MediaStore row, never a directory or a wildcard. No picker dumps in the audit.
    workbook = sys.argv[2:] == ["xlsx"]
    name = "QA" + uuid4().hex[:16] + (".xlsx" if workbook else ".csv")
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if workbook else "text/csv"
    raw = CSV
    if workbook:
        raw = subprocess.check_output(["node", str(Path(__file__).with_name("android-test-workbook.cjs"))],
                                      input=CSV, timeout=16, env={"PATH": os.environ["PATH"]})
        require(raw.startswith(b"PK") and len(raw) < 100000, "Fișier XLSX de test nevalid.")
    def content(*args):
        return c.local.shell(shlex.join(["content", *args])).strip()

    def find():
        data = content("query", "--uri", DOWNLOADS, "--projection", "_id",
                       "--where", "_display_name='" + name + "'")
        if data == b"No result found.":
            return None
        match = re.fullmatch(rb"Row: 0 _id=(\d+)", data)
        require(match is not None, "Fișierul de test nu poate fi identificat unic.")
        return DOWNLOADS + "/" + match[1].decode("ascii")

    require(find() is None, "Numele fișierului este deja folosit.")
    uri = None
    try:
        # Defer termination until we know the exact URI needed by the cleanup.
        previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT})
        try:
            content("insert", "--uri", DOWNLOADS, "--bind", "_display_name:s:" + name,
                    "--bind", "mime_type:s:" + mime, "--bind", "relative_path:s:Download/")
            uri = find()
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
        require(uri is not None, "MediaStore nu a înregistrat fișierul.")
        subprocess.run(["adb", "-s", c.local.SERIAL, "shell", "-T", "content", "write", "--uri", uri],
                       input=raw, timeout=16, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        require(c.local.adb("exec-out", "content", "read", "--uri", uri) == raw,
                "Conținutul fișierului nu corespunde.")
        yield name
        if REPEAT:
            require(find() == uri and c.local.adb("exec-out", "content", "read", "--uri", uri) == CSV,
                    "Fișierul repetat nu mai corespunde originalului.")
    finally:
        current = find()
        if current is not None:
            require(current == uri, "Fișier înlocuit în timpul probei.")
            content("delete", "--uri", uri)
            require(find() is None, "Fișierul nu a fost curățat.")
            c.note("file-removed", format=Path(name).suffix)


def select_file(name):
    c.click("Alege fișierul")
    opened = False
    downloads = False
    deadline = monotonic() + 26
    while monotonic() < deadline:
        nodes = [n for n in c.local.snapshot() if n.get("package") in PICKERS and n.get("enabled") == "true"]
        files = [n for n in nodes if n.get("text") in {name, Path(name).stem}]
        if len(files) == 1:
            tap(files[0])
            return
        if not downloads:
            folder = next((n for n in nodes if n.get("text") in {"Downloads", "Descărcări"}
                           and n.get("resource-id") == "android:id/title"), None)
            if folder is not None and opened:
                tap(folder)
                downloads = True
            elif not opened:
                drawer = next((n for n in nodes if n.get("content-desc", "").casefold() in
                               {"show roots", "afișează rădăcinile", "show navigation drawer"}
                               or n.get("class") == "android.widget.ImageButton"
                               and n.get("bounds", "").startswith("[0,")), None)
                if drawer is not None:
                    tap(drawer)
                    opened = True
        sleep(.5)
    raise c.rotation.Failure("Fișier absent din selectorul Android.")


def await_mapping(name):
    deadline = monotonic() + 115
    previous = None
    unknown = 0
    while monotonic() < deadline:
        nodes = c.rotation.snapshot()
        texts = {n.get("text") for n in nodes}
        state = sorted(texts.intersection({name, PAGE, "Potrivește coloanele", "Verifică progresul",
            "Alege fișierul", "Am înțeles", "Recitește", "Se verifică…", "PLANUL TĂU", "Evenimentele mele",
            "ContactCSV", "3 rânduri", "Verificare", "Import încheiat", "Ultimul import", "Acces restricționat"}))
        if state != previous:
            c.note("mapping-state", markers=["csv" if label == name else label for label in state], count=len(nodes))
            previous = state
        unknown = unknown + 1 if not state and nodes else 0
        if unknown >= 4:
            # Only the localQa app with synthetic event data, never DocumentsUI.
            visible = {node.get("package") for node in c.local.snapshot() if node.get("package")}
            if visible == {c.local.PKG}:
                capture("mapping-unexpected")
            c.note("mapping-unknown", types=[n.get("class","").split(".")[-1] for n in nodes[:30]],
                   actions=[n.get("resource-id") for n in nodes if n.get("class") == "android.widget.Button"])
            raise c.rotation.Failure("Ecran neașteptat după alegerea fișierului.")
        if name in texts and "Potrivește coloanele" in texts:
            require("3 rânduri" in texts and "ContactCSV" in texts, "Mapare neașteptată.")
            return
        require(not texts.intersection({"Recitește", "Am înțeles", "AM ÎNȚELES", "Import indisponibil"})
                and not any((label or "").startswith("Nu am putut procesa") for label in texts),
                "Importul a fost respins.")
        if "Verifică progresul" in texts and "Se verifică…" not in texts:
            click("Verifică progresul")
        sleep(1)
    if nodes and PAGE in texts:
        capture("mapping-timeout")
    raise c.rotation.Failure("Workerul nu a confirmat prelucrarea fișierului.")


def seed(owner, base):
    def create(path, data):
        request = Request(qa.api._BASE + base + path, method="POST", data=json.dumps(data).encode(),
                          headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                                   "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(request, timeout=16) as response:
            require(response.status == 201, "Crearea datelor private a eșuat.")
            return str(UUID(json.load(response)["data"]["id"]))
    group = create("/households", dict(name="Initial", side="COMMON", preferredLanguage="ro"))
    person = create("/guests", dict(householdId=group, firstName="Dan", lastName="Matei",
                                    email="dan@qa.test", phone=None, side="COMMON", preferredLanguage="ro",
                                    isChild=False, isPlusOne=False, plusOneAllowed=False,
                                    needsTransport=False, needsAccommodation=False))
    return group, person


def committed_import(owner, base, name, first, imported):
    """Resolve the actual import via the workspace activity projection, never app preferences."""
    def get(path):
        return qa.api._request(owner, base + path)

    deadline = monotonic() + 40
    while True:
        activity = get("/activity?limit=50&category=guests")
        requested = [v for v in activity["items"] if v["action"] == "guest_import_requested"]
        completed = [v for v in activity["items"] if v["action"] == "guest_import_completed"]
        require(not activity["nextCursor"] and len(requested) <= 1 and len(completed) <= 1,
                "Istoric incomplet sau import duplicat.")
        if requested and completed:
            break
        require(monotonic() < deadline, "Importul nu a apărut în istoricul evenimentului.")
        sleep(1)
    key = str(UUID(completed[0]["entityId"]))
    path = "/guest-imports/" + key
    record = get(path)
    require(completed[0]["entityType"] == "GuestImport" and record["id"] == key
            and record["workspaceId"] == base.split("/")[-1] and record["sourceFileName"] == name
            and record["status"] == "completed" and record["mapping"]["email"] == "ContactCSV"
            and record["totalRows"] == 3 and record["committedRows"] == record["validRows"] == 2
            and record["duplicateRows"] == record["invalidRows"] == 1, "Alt import sau alte totaluri.")
    rows = get(path + "/rows")
    require(not rows["nextCursor"] and [v["rowNumber"] for v in rows["items"]] == [2, 3, 4]
            and [v["decision"] for v in rows["items"]] == ["create_new", "merge_with_existing", "skip"]
            and [v["resultGuestId"] for v in rows["items"]] == [imported, first, None]
            and rows["items"][1]["duplicateGuestId"] == first
            and rows["items"][2]["validationErrors"] == ["EMAIL_INVALID"],
            "Deciziile sau identitățile din raportul importului nu corespund.")
    return requested[0]["id"], completed[0]["id"], record, rows


def repeat_csv(owner, base, name, counts, verify, person, original):
    c.step("M187 · același CSV după confirmare și repornire")
    imported = original[1]["id"]
    before = committed_import(owner, base, name, person, imported)
    select_file(name)
    # Nest replays the creation response. The app must GET the current state
    # of that same import, not start mapping or ask for another commitment.
    nodes = w.wait_page(PAGE, name, "Import încheiat", "Rânduri importate · 2", "Raportul importului")
    forbidden = {"Potrivește coloanele", "Confirmă importul", "Schimbă coloanele", "Rezolvă problemele"}
    require(not forbidden.intersection(n.get("text") for n in nodes), "Importul încheiat a redevenit editabil.")
    capture("repeat-completed")
    click("Raportul importului")
    nodes = w.wait_page("Raportul importului", "Rânduri importate · 2", *counts)
    require(not forbidden.intersection(n.get("text") for n in nodes), "Raportul permite o nouă confirmare.")
    capture("repeat-report")
    c.back()
    w.wait_page(PAGE, name, "Import încheiat")
    c.back()
    nodes = w.wait_page(PAGE, "Ultimul import", "Alege fișierul")
    require(not any(n.get("text") == "Importuri anterioare pe acest telefon" for n in nodes),
            "Fișierul identic a creat încă un import în istoric.")
    click("Ultimul import")
    w.wait_page(PAGE, name, "Import încheiat", "Rânduri importate · 2")
    require(verify(True) == original and committed_import(owner, base, name, person, imported) == before,
            "Repetarea a schimbat persoane, grupuri, rânduri sau istoricul importului.")
    c.note("repeat-verified", uploads=2, completed=1, created=1, kept=1, skipped=1, recipients=0)


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    if "guest.import" not in grants:
        grants = runner.test_plan(owner, base, "PLUS")
    require({"guest.import", "guest.read", "guest.write", "guest.read_pii"} <= grants,
            "Drepturi incomplete pentru import.")
    w.restore()
    c.click("Participanți")
    c.screen("Cine participă?")
    c.click("Importă lista")
    w.wait_page(PAGE, "Alege fișierul")
    group, person = seed(owner, base)

    def verify(committed=False):
        def get(path):
            return qa.api._request(owner, base + path)
        records = get("/guests")
        groups = {v["id"]: v["name"] for v in get("/households")["items"]}
        expected = 2 if committed else 1
        require(len(groups) == records["summary"]["totalGuests"] == len(records["items"]) == expected
                and groups[group] == "Initial", "Număr incorect de grupuri sau persoane.")
        people = {v["id"]: get("/guests/" + str(UUID(v["id"]))) for v in records["items"]}
        original = people.pop(person)
        require(original["firstName"] == "Dan" and original["lastName"] == "Matei"
                and original["householdId"] == group and original["email"] == "dan@qa.test"
                and original["communication"] == [], "Dublura a modificat persoana existentă.")
        if committed:
            new, = people.values()
            require(new["firstName"] == "Ioana" and new["lastName"] == "Marin"
                    and new["email"] == "ioana@qa.test" and groups[new["householdId"]] == "Program"
                    and new["communication"] == [], "Importul nu corespunde deciziilor.")
        w.assert_empty(owner, base)
        c.note("readback", guests=expected, groups=expected)
        if committed:
            return original, new, groups

    c.step("M187 potrivire manuală a coloanei de contact")
    # Keep exactly the same MediaStore URI alive across both picker visits.
    # The runner's ExitStack closes it even on failures and SIGTERM.
    table = local_table()
    if REPEAT:
        table = nullcontext(runner.current_fixture[2].enter_context(table))
    with table as name:
        select_file(name)
        try:
            await_mapping(name)
        except c.rotation.Failure:
            user, handle, _ = runner.current_fixture
            if handle is owner:
                args = ["node", str(Path(__file__).with_name("android-import-status.cjs")),
                        str(UUID(user)), str(UUID(base.split("/")[-1])), c.TITLE, name]
                result = subprocess.run(args, timeout=18, env={"PATH": os.environ["PATH"]},
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                if result.returncode == 0:
                    c.note("import-job", **json.loads(result.stdout))
            raise
    click("Nu importa")
    click("Email")
    w.wait_page(PAGE, "ContactCSV", "Email")
    capture("M187")
    click("Verifică lista")
    c.screen("Schimbi coloanele?")
    c.dialog_button("Reverifică")
    c.step("M188 verificare înainte de import")
    nodes = w.wait_page("Verificare", "1 gata de import", "O posibilă dublură", "Adresă de email incompletă")
    require(not any(n.get("text") == "Confirmă importul" for n in nodes), "Confirmare înainte de rezolvare.")
    capture("M188")
    verify()
    click("Rezolvă problemele")
    c.step("M189 păstrarea persoanei existente și omiterea adresei invalide")
    w.wait_page("Posibilă dublură", "În listă", "Adresa de email coincide.", "Din fișier · rândul 3")
    capture("M189")
    click("Păstrează înregistrarea existentă")
    w.wait_page("Rândul 4", "Adresă de email incompletă")
    click("Omite rândul")
    counts = ("Persoane noi · 1", "Înregistrări existente păstrate · 1", "Rânduri omise · 1")
    w.wait_page("Verificare", "2 gata de import", *counts)
    capture("resolved")
    click("Confirmă importul")
    c.dialog_button("Anulează")
    w.wait_page("Verificare", "2 gata de import")
    verify()
    c.step("confirmare și recitire NestJS")
    click("Confirmă importul")
    if REPEAT:
        dialog = c.screen("Confirmă importul")
        require(any(all(label in n.get("text", "") for label in
                        (c.TITLE, name, *counts, "Importul nu trimite invitații.")) for n in dialog),
                "Rezumat incorect înainte de confirmarea importului.")
    c.dialog_button("Importă")
    w.wait_page(PAGE, name, "Import încheiat", "Rânduri importate · 2")
    click("Raportul importului")
    w.wait_page("Raportul importului", "Rânduri importate · 2", *counts)
    capture("report")
    original = verify(True)
    w.restore()
    c.click("Participanți")
    c.screen("Persoane", "Button")
    menu, = [n for n in c.rotation.snapshot() if n.get("content-desc") == "Filtrează și gestionează lista"]
    tap(menu)
    click("Importă lista")
    w.wait_page(PAGE, "Ultimul import")
    if REPEAT:
        repeat_csv(owner, base, name, counts, verify, person, original)
    else:
        click("Ultimul import")
        w.wait_page(PAGE, name, "Import încheiat", "Rânduri importate · 2")
        verify(True)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["xlsx"], ["repeat"]):
        sys.exit("android-import-flow.py OUTPUT [xlsx|repeat]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        # Keep the shared login safeguards and extend tap bounds only in this process.
        c.rotation.tap = tap
        runner.run(exercise, HEIGHT)
        print("PASS import", "XLSX" if sys.argv[2:] == ["xlsx"] else "CSV repetat" if REPEAT else "CSV",
              "· mapare, dublură, rând omis, anulare, raport și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL import", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
