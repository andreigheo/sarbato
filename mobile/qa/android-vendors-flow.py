#!/usr/bin/env python3
"""Private G13 catalog search and empty shortlists. Never publish or contact a vendor."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("vendors_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
rotation, local = runner.rotation, runner.local
ORIGINAL, RENAMED = "ListaScena", "ListaLumini"
QUERY = "FurnizorTest" + uuid4().hex[:16]
EMPTY_LISTS = "Nu ai liste scurte în acest eveniment."
EMPTY_FAVORITES = "Nu ai adăugat furnizori la favorite."
NO_RESULTS = "Nu am găsit furnizori."


def audit(owner, base, title=None, category=None):
    account, = qa.api._request(owner, "/workspaces")
    require(qa.api._request(owner, "/vendor-organizations")["items"] == [], "Organizație de furnizor neașteptată.")
    require(base == "/workspaces/" + str(UUID(account["id"])) and account["title"] == c.TITLE
            and account["eventType"] == "conference" and account["role"] == "couple_owner"
            and account["status"] == "active", "Eveniment neașteptat.")
    for suffix in ("vendor-favorites", "rfqs", "offers", "bookings"):
        require(qa.api._request(owner, base + "/" + suffix)["items"] == [], "Date comerciale neașteptate.")
    lists = qa.api._request(owner, base + "/vendor-shortlists")["items"]
    if title is None:
        require(lists == [], "Lista nu este goală.")
        c.note("verified", lists=0, favorites=0, requests=0)
        return None
    row, = lists
    require(row["workspaceId"] == account["id"] and row["createdById"] == str(runner.current_fixture[0])
            and row["name"] == title and row["category"] == category and row["vendors"] == []
            and row["version"] >= 1, "Lista privată diferă de valorile salvate.")
    c.note("verified", lists=1, category=category, version=row["version"], vendors=0, requests=0)
    return str(UUID(row["id"])), row["version"]


def catalog():
    w.enter_more()
    c.click("Furnizori")
    # Ignore all results on the default page. Only the search box and navigation
    # are used here. Never record the unfiltered catalog or select any profile.
    return w.wait_page("Furnizori", "Caută furnizori", "Favorite", "Liste")


def icon(nodes, label):
    control, = [n for n in nodes if n.get("content-desc") == label
                and n.get("clickable") == "true" and n.get("enabled") == "true"]
    rotation.tap(control)


def empty_catalog(owner):
    c.step("M079 · căutare unică și filtru fără rezultate")
    for suffix in ("", "&city=" + QUERY):
        result = qa.api._request(owner, "/marketplace/vendors?search=" + QUERY + suffix)
        require(result["items"] == [] and not result.get("nextCursor"), "Căutarea nu este izolată.")
    search, = rotation.fields(catalog())
    require(search.get("text") == "Caută furnizori", "Câmp de căutare neașteptat.")
    local.type_at(*c.intents.center(search), QUERY)
    nodes = w.wait_page("Furnizori", QUERY)
    icon(nodes, "Caută")
    nodes = w.wait_page("Furnizori", QUERY, NO_RESULTS, "Șterge filtrele")
    icon(nodes, "Filtre · 0")
    w.wait_page("Filtre", "Categorie", "Oraș")
    c.fill("Oraș", QUERY)
    c.click("Aplică filtrele")
    nodes = w.wait_page("Furnizori", QUERY, NO_RESULTS, "Șterge filtrele")
    require(any(n.get("content-desc") == "Filtre · 1" for n in nodes), "Filtrul nu s-a aplicat.")
    c.capture("M079")
    c.step("M080 · favorite private goale și păstrarea filtrelor din catalog")
    c.click("Favorite")
    w.wait_page("Favorite", "Caută furnizori", EMPTY_FAVORITES, "Descoperă")
    c.capture("M080")
    c.click("Descoperă")
    nodes = w.wait_page("Furnizori", QUERY, NO_RESULTS, "Șterge filtrele")
    icon(nodes, "Filtre · 1")
    w.wait_page("Filtre", "Oraș", QUERY)
    require(c.controls("Oraș", editor=True).get("text") == QUERY, "Filtrul nu a fost păstrat.")
    c.back()
    w.wait_page("Furnizori", QUERY, NO_RESULTS)
    c.click("Liste")
    w.wait_page("Liste scurte", c.TITLE, EMPTY_LISTS, "Creează lista")


def category(label):
    nodes = rotation.snapshot()
    spinner, = [n for n in nodes if n.get("class") == "android.widget.Spinner"]
    rotation.tap(spinner)
    c.click(label)
    c.controls(label)


def details(name):
    c.click(name)
    w.wait_page("Lista mea", name, "Adaugă din favorite", "Editează lista")


def edit(name):
    c.click("Editează lista")
    w.wait_page("Editează lista", "Numele listei", name, "Șterge lista")
    field = c.controls("Numele listei", editor=True)
    require(field.get("text") == name, "Lista selectată este greșită.")
    return field


def exercise(owner):
    c.sign_in()
    require(not qa.api._request(owner, "/workspaces"), "Contul de test nu este gol.")
    base, grants = w.prepare(owner)
    required = {"marketplace.read", "marketplace.shortlist", "rfq.read", "offer.read", "booking.read"}
    if not required <= grants:
        grants = runner.test_plan(owner, base, "PLUS")
    require(required <= grants, "Acces comercial incomplet.")
    audit(owner, base)
    w.restore()
    empty_catalog(owner)

    c.step("M081 · listă privată fără furnizori")
    c.fill("Numele listei noi", ORIGINAL)
    category("Fotografie")
    c.click("Creează lista")
    w.wait_page("Liste scurte", ORIGINAL, "Fotografie · Furnizori · 0")
    initial = audit(owner, base, ORIGINAL, "PHOTOGRAPHY")
    details(ORIGINAL)
    c.capture("M081")
    c.click("Adaugă din favorite")
    w.wait_page("Adaugă din favorite", ORIGINAL, "Nu ai alte profiluri disponibile în favorite.")
    c.back()
    w.wait_page("Lista mea", ORIGINAL, "Editează lista")

    c.step("M081 · schimbarea categoriei și a denumirii")
    field = edit(ORIGINAL)
    local.tap(*c.intents.center(field))
    local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(ORIGINAL)))
    c.fill("Numele listei", RENAMED)
    category("Video")
    c.click("Redenumește")
    w.wait_page("Lista mea", RENAMED, "Editează lista")
    updated = audit(owner, base, RENAMED, "VIDEOGRAPHY")
    require(updated == (initial[0], initial[1] + 1), "Actualizarea nu corespunde unei singure scrieri.")

    c.step("M081 · recitire independentă după repornire și anularea ștergerii")
    w.restore()
    catalog()
    c.click("Liste")
    w.wait_page("Liste scurte", RENAMED, "Video · Furnizori · 0")
    require(audit(owner, base, RENAMED, "VIDEOGRAPHY") == updated, "Lista s-a schimbat după repornire.")
    c.capture("M081-restored")
    details(RENAMED)
    edit(RENAMED)
    c.click("Șterge lista")
    c.dialog_button("Anulează")
    w.wait_page("Editează lista", RENAMED, "Șterge lista")
    require(audit(owner, base, RENAMED, "VIDEOGRAPHY") == updated, "Ștergere fără confirmare.")
    c.click("Șterge lista")
    c.dialog_button("Șterge")
    w.wait_page("Liste scurte", EMPTY_LISTS)
    audit(owner, base)

    c.step("M081 · ștergere persistentă fără cereri, oferte, rezervări sau invitații")
    w.restore()
    catalog()
    c.click("Liste")
    w.wait_page("Liste scurte", EMPTY_LISTS)
    audit(owner, base)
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
        runner.run(exercise)
        print("PASS filtre fără rezultate, favorite goale și liste private după repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL furnizori", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
