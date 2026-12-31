#!/usr/bin/env python3
"""M055 · android-search-document-access.py OUTPUT · localQa 500×1055, fără capturi."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import select
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID
from xml.etree import ElementTree

sys.dont_write_bytecode = True
from android_resume_inflight import _relay

# Reuse the two new accounts, local PLUS setup, private PDF upload, digest
# verification and scoped cleanup. Replace the export step only, in this process.
spec = spec_from_file_location("document_fixture", Path(__file__).with_name("android-export-access.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
c, w, qa, require = fixture.c, fixture.w, fixture.qa, fixture.require
local, login, rotation = fixture.local, fixture.login, fixture.rotation
READ, FIELD, CLEAR = "document.read", "Caută în eveniment", "Șterge căutarea"
EMPTY = "Nu am găsit rezultate. Încearcă alt termen."
RESTORE = "Restaurează documentul"
BLOCKED = ("Descarcă documentul", "Previzualizează", "Încarcă o versiune nouă", "Arhivează documentul")


def hidden(nodes, *markers):
    require(nodes and not any(marker.casefold() in n.get(key, "").casefold() for n in nodes
            for key in ("text", "content-desc", "state-description", "hint") for marker in markers),
            "M055 — date sau comenzi rămase după schimbarea accesului ori a stării documentului.")


def field(nodes, term):
    editor, = rotation.fields(nodes)
    require(editor.get("text") == term and editor.get("enabled") == "true"
            and sum(n.get("content-desc") == CLEAR for n in nodes) == 1, "M055 — termen de căutare pierdut.")


def result(name, term, status):
    nodes = w.wait_page("Căutare", "DOCUMENTE", name, status)
    field(nodes, term)
    hidden(nodes, "Arhivat" if status == "Disponibil" else "Disponibil", "Reîncearcă căutarea")
    labels = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"]
    require(labels.count("DOCUMENTE") == labels.count(name) == labels.count(status) == 1
            and labels.index("DOCUMENTE") < labels.index(name) < labels.index(status),
            "M055 — rezultat duplicat ori în alt grup.")
    row, = [n for n in nodes if n.get("clickable") == "true"
            and {name, status} <= {child.get("text") for child in n.iter("node")}]
    left, top, right, bottom = map(int, re.findall(r"-?\d+", row.get("bounds", "")))
    require(row.get("enabled") == row.get("focusable") == "true" and min(right-left, bottom-top) >= 60
            and 0 <= left < right <= 500 and 0 <= top < bottom <= fixture.HEIGHT - 30,
            "M055 — rezultat inaccesibil sau decupat.")
    return row


def archived_detail(name, size):
    nodes = w.wait_page(name, fixture.FOLDER, fixture.PRIVATE, "Arhivat", f"Versiunea 1 · {size} octeți")
    seen = set()
    for _ in range(5):
        hidden(nodes, *BLOCKED, "Disponibil", "Căutare")
        seen.update(n.get("text") for n in nodes)
        if RESTORE in seen:
            break
        local.shell("input", "swipe", "482", "830", "482", "540", "600")
        c.sleep(.4)
        nodes = rotation.snapshot()
    require({"Arhivat", "Verifică starea", "Editează detaliile", RESTORE} <= seen,
            "M055 — fișa arhivată nu a fost verificată până la ultima comandă.")


def check(owner, partner, user, base, membership, messages, name, unchanged, key, late):
    require(not late and str(UUID(key)) == key and re.fullmatch(r"QA[0-9a-f]{16}\.pdf", name),
            "M055 — document de probă nerecunoscut.")
    workspace = str(UUID(base.split("/")[-1]))
    # Keep a partial query so the stale title cannot be confused with the input.
    term = name[:12]
    search = base + "/search?q=" + term
    scope = "?workspaceId=" + workspace
    listing = "/documents" + scope
    filtered = listing + "&search=" + term
    detail = "/documents/" + key + scope
    bootstrap = base + "/bootstrap"

    def effective():
        scope_data = qa.api._request(partner, bootstrap)
        actor = scope_data["membership"]
        directory = qa.api._request(owner, base + "/members")
        row, = [m for m in directory["members"] if m["id"] == membership]
        grants = set(actor["capabilities"])
        require(scope_data["workspace"]["id"] == workspace and scope_data["workspace"]["status"] == "active"
                and len(directory["members"]) == 2 and not directory["invitations"]
                and actor["id"] == membership and row["email"] == local.EMAIL and row["userId"] == user
                and row["role"] == actor["roleTemplate"] == fixture.team.ROLE and row["status"] == "active"
                and set(row["capabilities"]) == grants and {"workspace.read", "planning.read"} <= grants
                and qa.inbox(local.EMAIL) == messages, "M055 — altă apartenență sau drepturi neconfirmate.")
        return row["version"], grants

    def inspect(account, state):
        item, = qa.api._request(account, filtered)["items"]
        doc = qa.api._request(account, detail)
        require(all(row["workspaceId"] == workspace and row["id"] == key and row["createdById"] == user
                    and row["title"] == name and row["status"] == state and row["version"] == doc["version"]
                    for row in (item, doc)) and doc["classification"] == "WEDDING_PRIVATE"
                and not doc["grants"] and not doc["links"], "M055 — lista și fișa privată nu coincid.")
        return doc

    unchanged()
    version, grants = effective()
    require({READ, "document.write", "document.download"} <= grants
            and "document.write" in qa.api._request(owner, bootstrap)["membership"]["capabilities"]
            and not qa.api._request(partner, search)["items"], "M055 — acces sau termen inițial neizolat.")
    original = inspect(owner, "AVAILABLE")
    require(inspect(partner, "AVAILABLE") == original, "M055 — alt document la coorganizator.")
    file_version, = original["versions"]
    c.step("M055 · rezultatul disponibil la coorganizator")
    w.restore()
    w.enter_more()
    c.click(FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(FIELD, term)
    activity = rotation.activity()
    withheld = (name, "DOCUMENTE", "Arhivat", "Disponibil", fixture.PRIVATE, "Versiunea 1",
                "Verifică starea", RESTORE, "Editează detaliile", *BLOCKED)
    observed_layers = []
    with _relay(c, qa) as listener:
        def read(route, guard=False):
            if guard:
                # Hold each real request and inspect the layer under the dialog,
                # keeping all application text and XML in memory only.
                require(select.select([listener], [], [], 12)[0] and rotation.activity() == activity,
                        "M055 — revalidare absentă sau activitate recreată.")
                for attempt in range(2):
                    if attempt:
                        c.sleep(.3)
                    raw = local.adb("exec-out", "uiautomator dump --windows /dev/stdout | cat")
                    xml = re.search(rb"<displays\b.*?</displays>", raw, re.S)
                    require(xml, "M055 — ferestre inaccesibile.")
                    root = ElementTree.fromstring(xml[0])
                    nodes = [n for n in root.iter("node") if n.get("package") == local.PKG]
                    hidden(nodes, *withheld)
                    labels = {n.get("text") for n in nodes}
                    flags = dict(title="Căutare" in labels, dialog="Se verifică…" in labels,
                                 query=term in labels)
                    c.note("pending-layers", readIndex=len(observed_layers), attempt=attempt,
                           windows=len(list(root.iter("window"))), editors=len(rotation.fields(nodes)),
                           nodes=len(nodes), **flags)
                    if all(flags.values()):
                        break
                # Retain this strict check but let the independent archive and
                # revocation assertions run if Android hides the background tree.
                require(flags["dialog"], "M055 — lipsește dialogul de verificare.")
                observed_layers.append(all(flags.values()))
            qa.actions.exchange(listener, "GET", route[1:], 200)

        try:
            c.click("Caută")
            read(search)
            read(filtered)
            result(name, term, "Disponibil")
            qa.actions.quiet(listener)
            c.step("M055 · proprietarul arhivează documentul cu rezultatul încă deschis")
            require(inspect(owner, "AVAILABLE") == original, "M055 — document schimbat înaintea arhivării.")
            request = Request(qa.api._BASE + detail, method="PATCH", data=b'{"status":"ARCHIVED"}',
                              headers={"Content-Type": "application/json", "If-Match": str(original["version"]),
                                       "X-CSRF-Token": qa.workspace.csrf(owner)})
            with owner.open(request, timeout=16) as response:
                require(response.status == 200, "M055 — arhivare refuzată.")
                changed = json.load(response)["data"]
            archived = inspect(owner, "ARCHIVED")
            require(changed["id"] == key and changed["status"] == "ARCHIVED"
                    and changed["version"] == archived["version"] == original["version"] + 1
                    and archived["currentVersionId"] == file_version["id"] and archived["versions"] == [file_version]
                    and inspect(partner, "ARCHIVED") == archived and effective() == (version, grants),
                    "M055 — versiune de fișier sau acces modificat prin arhivare.")
            rotation.tap(result(name, term, "Disponibil"))
            read(bootstrap, guard=True)
            read(detail, guard=True)
            archived_detail(name, int(file_version["sizeBytes"]))
            qa.actions.quiet(listener)
            c.back()
            read(search)
            read(filtered)
            result(name, term, "Arhivat")
            qa.actions.quiet(listener)
            c.note("archived", freshDetail=True, staleStatus=False, refreshedList=True, downloads=0, previews=0)

            c.step("M055 · retragerea exclusivă a citirii documentelor înainte de apăsare")
            require(effective() == (version, grants), "M055 — alte drepturi înaintea retragerii.")
            updated = qa.api._request(owner, base + "/members/" + membership, method="PATCH",
                                      csrf=qa.workspace.csrf(owner), body={"version": version,
                                      "capabilityOverrides": [{"capability": READ, "effect": "deny"}]})
            expected = version + 1, grants - {READ}
            require(updated["id"] == membership and updated["userId"] == user
                    and (updated["version"], set(updated["capabilities"])) == expected and effective() == expected,
                    "M055 — au fost modificate alte drepturi.")
            # Only the independent fixture session probes service denials.
            for path in (listing, filtered, detail):
                with partner.open(Request(qa.api._BASE + path), timeout=12) as response:
                    problem = json.load(response)
                    require(response.status == 403 and problem.get("code") == "FORBIDDEN"
                            and "data" not in problem and name not in json.dumps(problem),
                            "M055 — serviciul nu a protejat documentul.")
            require(not qa.api._request(partner, search)["items"] and rotation.activity() == activity,
                    "M055 — alt rezultat sau altă activitate după retragere.")
            qa.actions.quiet(listener)
            c.note("service-denied", listStatus=403, filteredStatus=403, detailStatus=403, planning=True)
            rotation.tap(result(name, term, "Arhivat"))
            read(bootstrap, guard=True)
            read(search, guard=True)
            # The refreshed grants prohibit even a filtered document list.
            qa.actions.quiet(listener)
            nodes = w.wait_page("Căutare", EMPTY)
            hidden(nodes, *withheld, "Nu am putut verifica documentele", "Reîncearcă căutarea")
            field(nodes, term)
            require(rotation.activity() == activity, "M055 — căutare recreată după refuz.")
            qa.actions.quiet(listener)
            c.note("withdrawn", staleTitle=False, sameActivity=True, retainedTerm=True,
                   androidDocumentReads=0, downloads=0, writes=0)
            c.back()
            w.more()
            qa.actions.quiet(listener)
        except (Exception, SystemExit, KeyboardInterrupt):
            login.stop_localqa()
            raise

    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()
    require(effective() == expected and inspect(owner, "ARCHIVED") == archived,
            "M055 — acces sau document modificat înainte de curățare.")
    c.note("verified-before-cleanup", logout=True, eventRetained=True, fileUnchanged=True)
    require(len(observed_layers) == 4 and all(observed_layers),
            "M055 — dialogul și căutarea din spate nu apar simultan.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(local.SERIAL == "emulator-5580" and local.PKG == "ro.sarbato.mobile.localqa"
                and not qa.private_env() and qa.actions.rotation is rotation, "M055 — profil local incorect.")
        fixture.HEIGHT = 1055
        fixture.export = check
        fixture.run()
        print("PASS M055 · stare de arhivare actualizată, document ascuns după retragerea accesului.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
