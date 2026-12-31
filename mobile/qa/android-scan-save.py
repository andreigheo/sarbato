#!/usr/bin/env python3
"""M211 · rotate during a real PDF upload. Only with disposable PostgreSQL and MinIO."""
from contextlib import contextmanager
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import sys
from time import monotonic
import traceback
from urllib.parse import urlsplit
from uuid import UUID

sys.dont_write_bytecode = True
from android_profiles import _layout as ui
from android_resume_inflight import _turn


def load(name, file):
    spec = spec_from_file_location(name, Path(__file__).with_name(file))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scan = load("scan", "android-scan-flow.py")
docs = load("documents", "android-documents-flow.py")
runner, c, w, qa, require = scan.runner, scan.c, scan.w, scan.qa, scan.require
docs.c, docs.w = c, w
HEIGHT = 1056
BASE = ("500x1056", "200", "1.0", "no", False)
TITLE = "Document scanat"
FILE = "Document-scanat.pdf"
PRIVATE = "Document privat al organizatorilor"
PROCESSING = "În verificare"


def storage():
    env = qa.private_env()
    require(len(env) == 5, "Sunt necesare baza și stocarea temporare.")
    port = int(env["SARBATO_QA_STORAGE_PORT"])
    user = env["SARBATO_QA_STORAGE_USER"]
    require(10000 <= port <= 65535 and port != 59000 and re.fullmatch("qa[a-f0-9]{16}", user)
            and re.fullmatch("[a-f0-9]{40}", env["SARBATO_QA_STORAGE_KEY"]), "Stocare neizolată.")
    return port, "android-" + user


@contextmanager
def storage_gate():
    # Keep NestJS connected directly. Only the signed upload to this test's
    # ephemeral MinIO port passes through the gate, never API session cookies.
    host, api = c.rotation.API
    port, _ = storage()
    require(host == "127.0.0.1" and api not in (port, 4000) and qa.api._BASE == f"http://{host}:{api}/api/v1"
            and ui.display() == BASE and c.local.SERIAL == ui.SERIAL and c.local.PKG == ui.PKG,
            "Instanță sau profil neconfirmat.")
    device = f"tcp:{port}"

    def routes():
        return {tuple(row.split()[-2:]) for row in c.local.adb("reverse", "--list").decode().splitlines() if row}

    initial = {(c.rotation.DEVICE_PORT, f"tcp:{api}")}
    require(routes() == initial, "Alte conexiuni active.")
    with socket.create_server((host, 0), backlog=3) as listener:
        listener.settimeout(24)
        ours = (device, f"tcp:{listener.getsockname()[1]}")
        try:
            c.local.adb("reverse", "--no-rebind", *ours)
            require(routes() == initial | {ours}, "Conexiunea pentru stocare nu s-a deschis.")
            yield listener
        finally:
            if ours in routes():
                c.local.adb("reverse", "--remove", device)
            require(routes() == initial, "Conexiunile inițiale nu au fost restabilite.")


def forward_pdf(client, workspace):
    port, bucket = storage()
    client.settimeout(10)
    with client.makefile("rb") as stream:
        line = stream.readline(8192)
        method, target, version = line.decode("ascii").split()
        address = urlsplit(target)
        prefix = f"/{bucket}/private/workspaces/{workspace}/"
        require(method == "PUT" and version == "HTTP/1.1" and line.endswith(b"\r\n")
                and not address.scheme and not address.netloc and address.path.startswith(prefix)
                and "X-Amz-Signature=" in address.query, "Destinație diferită de încărcarea privată.")
        day, key = address.path[len(prefix):].split("/")
        require(re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) and str(UUID(key)) == key, "Cheie neașteptată.")
        headers = {}
        raw = bytearray(line)
        while True:
            field = stream.readline(8192)
            require(field.endswith(b"\r\n") and len(raw) + len(field) <= 32768, "Antet incomplet.")
            if field == b"\r\n":
                break
            name, value = field.split(b":", 1)
            name = name.lower()
            require(name not in headers and name not in (b"cookie", b"authorization", b"transfer-encoding",
                    b"proxy-authorization", b"x-csrf-token"), "Antet nepermis pentru stocare.")
            headers[name] = value.strip()
            if name != b"connection":
                raw.extend(field)
        size = int(headers[b"content-length"])
        require(headers[b"host"] == f"127.0.0.1:{port}".encode() and headers[b"content-type"] == b"application/pdf"
                and 0 < size <= 25 * 1024 * 1024, "Fișier sau gazdă neașteptată.")
        pdf = stream.read(size)
        require(len(pdf) == size and pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF"),
                "Conținut PDF incomplet.")
    # Preserve the signed target and every byte of the body and response.
    with socket.create_connection(("127.0.0.1", port), timeout=10) as upstream:
        upstream.sendall(raw + b"Connection: close\r\n\r\n")
        upstream.sendall(pdf)
        reply = bytearray()
        while chunk := upstream.recv(8192):
            reply.extend(chunk)
            require(len(reply) <= 65536, "Confirmare prea mare.")
    require(reply.startswith(b"HTTP/1.1 200 ") and b"\r\n\r\n" in reply, "MinIO nu a confirmat scrierea.")
    return reply, (key, size, sha256(pdf).hexdigest())


def waiting(activity, name, width, height):
    # The progress dialog can obscure the underlying ScanSave message.
    deadline = monotonic() + 8
    while monotonic() < deadline:
        nodes = c.local.snapshot()
        labels = {n.get("text") for n in nodes}
        if {"Verificăm salvarea scanării.", "Se verifică…"} & labels:
            require({n.get("package") for n in nodes if n.get("package")} == {c.local.PKG}
                    and c.rotation.activity() == activity and not c.rotation.fields(nodes)
                    and not labels.intersection({"Document nou", "Salvează", TITLE, "Salvare neconfirmată"})
                    and all(n.get("content-desc") != "Previzualizarea scanării PDF" for n in nodes),
                    "Formular reapărut sau alt ecran în timpul salvării.")
            ui.capture(c.target / f"M211-save-{name}.png", width, height)
            c.note("scan-save-wait", orientation=name, editorHidden=True)
            return
        c.sleep(.25)
    raise c.rotation.Failure("Salvarea nu a fost reluată în așteptare.")


def save_once(listener, workspace, documents):
    original = c.rotation.activity()
    qa.actions.quiet(listener)
    c.click("Salvează")
    client, _ = listener.accept()
    with client:
        started = monotonic()
        reply, evidence = forward_pdf(client, workspace)
        require(not documents(), "Document înregistrat înainte de confirmarea transferului.")
        try:
            landscape = _turn(c, original, "1056x500")
            waiting(landscape, "landscape", HEIGHT, 500)
            portrait = _turn(c, landscape, BASE[0])
            waiting(portrait, "portrait", 500, HEIGHT)
            require(not documents() and monotonic() - started < 39
                    and not select.select([client, listener], [], [], 0)[0],
                    "Conexiune întreruptă, document prematur sau a doua încărcare.")
            client.sendall(reply)
            c.note("scan-put-released", status=200, rotations=2, presses=1,
                   elapsedMs=round((monotonic() - started) * 1000), bytes=evidence[1])
        finally:
            if ui.display()[0] != BASE[0]:
                ui.shell("wm", "size", BASE[0])
                c.sleep(2)
            require(ui.display() == BASE, "Profilul de referință nu a revenit.")
    return evidence


# Count even incomplete uploads. Only the disposable cluster identified by
# android-isolated-db.sh is permitted. No changes to the database or scan status.
READBACK = r"""
const config = require("../../mobile/qa/android-isolated-config.cjs");
const {DatabaseService} = require("./dist/common/database.service.js");
const [userId,workspaceId,title,objectId,size,digest,documentId,versionId] =
    JSON.parse(require("node:fs").readFileSync(0,"utf8"));
const db = new DatabaseService(config());
async function check() {
    await db.onModuleInit();
    try {
        await config.verify(db);
        await db.withContext({userId,workspaceId}, async tx => {
            await tx.workspace.findFirstOrThrow({where:{id:workspaceId,title,createdById:userId,
                status:"ACTIVE",deletedAt:null,createdAt:{gte:new Date(Date.now()-900000)}}});
            const where = {workspaceId};
            const uploads = await tx.fileUploadSession.findMany({where});
            const objects = await tx.storedObject.findMany({where});
            const versions = await tx.documentVersion.findMany({where});
            if (uploads.length!==1 || objects.length!==1 || versions.length!==1 ||
                await tx.vaultDocument.count({where})!==1) throw Error();
            const [u,o,v] = [uploads[0],objects[0],versions[0]];
            if (u.userId!==userId || u.status!=="COMPLETED" || u.storageObjectId!==objectId ||
                u.expectedChecksum!==digest || u.purpose!=="GENERAL_COMMERCIAL_DOCUMENT" ||
                o.id!==objectId || o.createdByUserId!==userId || o.checksumSha256!==digest ||
                Number(o.sizeBytes)!==size || o.status!=="VERIFYING" || o.scanStatus!=="PENDING" ||
                v.storedObjectId!==objectId || v.contentHash!==digest || v.documentId!==documentId ||
                v.id!==versionId || v.versionNumber!==1) throw Error();
        });
    } finally { await db.onModuleDestroy(); }
    process.stdout.write("ok");
}
check().catch(()=>process.exit(2));
"""


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PLUS")
    require({"document.read", "document.write", "document.upload", "document.delete"} <= grants,
            "Drepturi incomplete pentru documentul privat.")
    user, handle, stack = runner.current_fixture
    workspace = str(UUID(base.split("/")[-1]))
    require(handle is owner and base == "/workspaces/" + workspace, "Eveniment sintetic neconfirmat.")
    scope = "?workspaceId=" + workspace

    def documents():
        return qa.api._request(owner, "/documents" + scope)["items"]

    def inspect():
        item, = documents()
        key = str(UUID(item["id"]))
        doc = qa.api._request(owner, "/documents/" + key + scope)
        version, = doc["versions"]
        require(doc["id"] == key and doc["workspaceId"] == workspace and doc["createdById"] == user
                and doc["title"] == TITLE and doc["documentType"] == "OTHER" and doc["status"] == "PROCESSING"
                and doc["classification"] == "WEDDING_PRIVATE" and doc["vendorOrganizationId"] is None
                and not doc.get("folderId") and not doc["grants"] and not doc["links"]
                and doc["currentVersionId"] == version["id"] and version["versionNumber"] == 1
                and version["fileNameSnapshot"] == FILE and version["contentType"] == "application/pdf",
                "Identitatea, clasificarea sau versiunea documentului diferă.")
        return key, version

    def cleanup():
        if not documents():
            return
        key, _ = inspect()
        removed = qa.api._request(owner, "/documents/" + key + scope, method="DELETE", csrf=qa.workspace.csrf(owner))
        require(removed["id"] == key and removed["status"] == "DELETED" and not documents(),
                "Ștergerea documentului sintetic nu s-a confirmat.")
        c.note("scan-document-removed")

    require(not documents(), "Documente preexistente.")
    stack.callback(cleanup)
    docs.open_documents()
    c.screen("Nu am găsit documente.")
    c.step("M211 · scanare sintetică și PDF privat înainte de salvare")
    image = scan.make_png()
    scan.media.make_png = lambda: image
    with scan.media.local_png() as name:
        uri = scan.source_uri(name, image)
        try:
            scan.choose(name)
            scan.crop()
            c.click("Folosește scanarea")
            w.wait_page("Document nou", FILE)
            scan.check_pdf("M211-save-ready", "Previzualizarea scanării PDF", 18)
            require(c.controls("Clasificare privată · organizatori").get("checked") == "true"
                    and not documents(), "Document deja salvat sau acces neașteptat.")
            c.step("M211 · o singură salvare, rotire și revenire înaintea confirmării")
            with storage_gate() as listener:
                evidence = save_once(listener, workspace, documents)
                _, size, digest = evidence
                info = f"Versiunea 1 · {size} octeți"
                w.wait_page(TITLE, PRIVATE, PROCESSING, FILE, info)
                c.capture("M211-save-confirmed", HEIGHT)
                key, version = inspect()
                require(version["contentHash"] == digest and int(version["sizeBytes"]) == size,
                        "PDF-ul transmis și versiunea salvată diferă.")
                qa.actions.quiet(listener)
                c.step("M211 · recitirea documentului și a singurei versiuni după repornire")
                docs.open_documents()
                rows = w.wait_page("Documente", "Recente", TITLE, PROCESSING)
                require(sum(n.get("text") == TITLE for n in rows) == 1, "Document lipsă sau dublat.")
                c.capture("M090-scan-saved", HEIGHT)
                c.click(TITLE)
                w.wait_page(TITLE, PRIVATE, PROCESSING, FILE, info)
                c.capture("M211-save-reopened", HEIGHT)
                require(inspect() == (key, version), "Document schimbat după repornire.")
                result = subprocess.run(["node", "-e", READBACK], cwd=Path(__file__).resolve().parents[2] / "apps/api",
                                        env={"PATH": os.environ["PATH"], **qa.database_env()}, timeout=20,
                                        input=json.dumps([user, workspace, c.TITLE, *evidence, key, version["id"]]).encode(),
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                require(result.returncode == 0 and result.stdout == b"ok", "Unicitatea transferului nu s-a confirmat.")
                qa.actions.quiet(listener)
                c.note("scan-save-verified", uploads=1, objects=1, documents=1, versions=1,
                       sameHash=True, reloaded=True, status="PROCESSING", antivirus="PENDING")
            scan.source_uri(name, image, uri)
        finally:
            scan.close_picker()
    cleanup()
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-scan-save.py OUT")
    storage()
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M211 · o încărcare PDF, două rotiri, o versiune recitită. Verificarea antivirus este în așteptare.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M211", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
