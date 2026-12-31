#!/usr/bin/env python3
"""M061 · conferință, filtrul Nuntă, pagina a doua în peisaj și portret la 200%."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from android_profiles import _layout as ui, profile

spec = spec_from_file_location("catalog_flow", Path(__file__).with_name("android-catalog-flow.py"))
catalog = module_from_spec(spec)
spec.loader.exec_module(catalog)
c, w, qa, runner, require = catalog.c, catalog.w, catalog.qa, catalog.runner, catalog.require
HEIGHT = 1055
BASE = (f"500x{HEIGHT}", "200", "1.0", "no", False)
WEDDING, PREVIOUS, NEXT = "Nuntă", "Anterioarele", "Următoarele"
FEATURED = ("bujor", "amalfi", "livada", "perla")


def wedding_pages():
    rows = catalog.expected("wedding")
    rows.sort(key=lambda row: (row["event"] != "wedding",
                               FEATURED.index(row["id"]) if row["id"] in FEATURED else len(FEATURED)))
    names = [row["name"] for row in rows[:16]]
    require(len(rows) > 16 and len(set(names)) == 16 and names[:4] ==
            ["Fir de bujor", "Limoni di Amalfi", "Sub măslini", "Sidef"], "Selecția inițială diferă.")
    count = f"{len(rows)} modele" if len(rows) % 100 in range(1, 20) else f"{len(rows)} de modele"
    return count, names[:8], names[8:]


def capture(name, nodes, size):
    require(not any(marker in node.get(key, "") for node in nodes for key in ("text", "content-desc", "hint")
                    for marker in ("@", "token=", "://")), "Date neașteptate în bibliotecă.")
    ui.capture(c.target / f"M061-{name}.png", *size)


def portrait(count, names, name):
    nodes = w.wait_page(catalog.LIBRARY, WEDDING, catalog.ADVANCED, count)
    field, = c.rotation.fields(nodes)
    require(not field.get("text") and set(names[:2]) <= {n.get("text") for n in nodes},
            "Căutarea sau pagina din bibliotecă diferă.")
    for title in names[:2]:
        star, = [n for n in nodes if n.get("content-desc") == "Salvează " + title]
        x, y, right, bottom = ui.bounds(star.attrib)
        require(star.get("selected") == "false" and 0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT - 30
                and min(right - x, bottom - y) >= 60, "Marcaj incomplet sau selectat.")
    capture(name, nodes, (500, HEIGHT))


def recreated(previous, settings):
    require(ui.display() == settings, "Profil de afișare incorect.")
    current = c.rotation.activity()
    require(current[0] == previous[0] and current[1] != previous[1], "Activitatea nu s-a refăcut în același proces.")
    c.note("recreated", profile=settings, sameProcess=True)
    return current


def top_of_library():
    # Scroll restoration can place the header above the viewport. Never reopen the
    # library or select the filter again to make a lost selection appear to pass.
    for _ in range(18):
        nodes = c.rotation.snapshot()
        texts = {n.get("text") for n in nodes}
        if {"PLANUL TĂU", "Evenimentele mele", "Acces restricționat"} & texts:
            c.note("library-lost", home="PLANUL TĂU" in texts, events="Evenimentele mele" in texts)
            raise AssertionError("M061 a fost înlocuită la recreare.")
        scroll = ui.find([n.attrib for n in nodes], "ScrollView")
        back = next((n for n in nodes if n.get("content-desc") == "Înapoi"), None)
        if catalog.LIBRARY in texts and scroll and c.login.roles.inside(
                back.attrib if back is not None else None, ui.bounds(scroll)):
            if "Se încarcă modelele…" not in texts and any(
                    n.get("content-desc") == "Doar modele salvate" and n.get("enabled") == "true" for n in nodes):
                return nodes
            c.sleep(.35)
        elif scroll and scroll.get("scrollable") == "true":
            c.login.roles.swipe(scroll, toward_top=True)
        else:
            c.sleep(.35)
    raise AssertionError("Antetul bibliotecii nu a revenit.")


def large_grid(name, count, names, *, full):
    size = tuple(map(int, ui.display()[0].split("x")))
    nodes = top_of_library()
    required = {"Înapoi", "Doar modele salvate", catalog.SEARCH, WEDDING, "Aplică filtrele", catalog.ADVANCED}
    if full:
        required.update((PREVIOUS, NEXT))
    controls, titles, marks = set(), set(), set()
    total = False
    for index in range(23):
        scroll = ui.find([n.attrib for n in nodes], "ScrollView")
        require(scroll and scroll["scrollable"] == "true", "Bibliotecă nederulabilă.")
        viewport = left, top, right, bottom = ui.bounds(scroll)
        require(0 <= left < right <= size[0] and 0 <= top < bottom <= size[1], "Grilă în afara ecranului.")
        texts = {n.get("text") for n in nodes}
        require(not texts.intersection({"Conferință", "Modele salvate", "Reîncarcă previzualizările",
                                        "Reîncarcă modelele salvate", "Am înțeles"}), "Filtru pierdut sau eroare.")
        total |= count in texts
        visible = {}
        for node in nodes:
            kind = node.get("class").split(".")[-1]
            label = node.get("content-desc") or node.get("text", "")
            if kind == "EditText":
                require(not node.get("text"), "Căutarea s-a schimbat.")
                label = catalog.SEARCH
            if kind == "TextView" and label in names:
                if not c.login.roles.inside(node.attrib, viewport):
                    continue
                # The name is a child of the clickable tile, independent of the bookmark.
                cell, = [parent for parent in nodes if parent.get("clickable") == "true"
                         and parent is not node and node in parent.iter("node")]
                x, y, end, stop = ui.bounds(cell.attrib)
                require(cell.get("enabled") == cell.get("focusable") == "true" and left <= x < end <= right
                        and end - x >= ui.MIN_PX, "Model fără țintă proprie.")
                if stop - y >= ui.MIN_PX:
                    titles.add(label)
                continue
            if kind not in ("ImageButton", "Button", "EditText"):
                continue
            if not c.login.roles.inside(node.attrib, viewport):
                continue
            require(ui.reachable(node.attrib, viewport) and node.get("focusable") == "true",
                    "Comandă fără focus sau sub 48 dp.")
            if kind == "ImageButton" and label.startswith("Salvează "):
                title = label.removeprefix("Salvează ")
                require(title in names and node.get("selected") == "false", "Pagină sau favorit schimbat.")
                marks.add(title)
            else:
                require(label in required and node.get("selected") != "true", "Comandă necunoscută sau selectată.")
                controls.add(label)
            box = x, y, end, stop = ui.bounds(node.attrib)
            require(label not in visible and all(end <= x1 or x2 <= x or stop <= y1 or y2 <= y
                    for x1, y1, x2, y2 in visible.values()), "Comenzi suprapuse sau duplicate.")
            visible[label] = box
        for a, b in zip(names[::2], names[1::2]):
            first, second = (visible.get("Salvează " + title) for title in (a, b))
            if first or second:
                require(first and second and first[1] == second[1] and first[2] <= second[0],
                        "Marcaje nealiniate pe cele două coloane.")
        capture(f"{name}-{index:02d}", nodes, size)
        c.note("library-grid", profile=name, page=2, viewport=viewport, targets=visible,
               covers=len(titles), bookmarks=len(marks), totalSeen=total)
        expected = set(names if full else names[:2])
        if total and expected <= marks and expected <= titles and required <= controls:
            return
        if NEXT in controls:
            break
        c.login.roles.swipe(scroll)
        nodes = c.rotation.snapshot()
    c.note("missing", controls=sorted(required - controls), names=sorted(expected - titles),
           bookmarks=sorted(expected - marks), totalSeen=total)
    raise AssertionError("M061 — grila, denumirile sau comenzile nu sunt accesibile la 200%.")


def exercise(owner):
    require(ui.display() == BASE and ui.SERIAL == c.local.SERIAL and ui.PKG == c.local.PKG, "Profil inițial diferit.")
    count, first, second = wedding_pages()
    c.sign_in()
    base = catalog.create_event(owner, "conference")
    favorites = qa.api._request(owner, "/me/invitation-favorites")
    require(not favorites["templateIds"] and favorites["userId"] == runner.current_fixture[0], "Favorite inițiale diferite.")

    def unchanged():
        event, = qa.api._request(owner, "/workspaces")
        require(base == "/workspaces/" + event["id"] and event["eventType"] == "conference"
                and event["title"] == c.TITLE and qa.api._request(owner, "/me/invitation-favorites") == favorites,
                "Evenimentul sau favoritele s-au schimbat.")
        w.assert_empty(owner, base)

    c.step("M061 · conferință, filtrul Nuntă și pagina a doua")
    catalog.model.enter_studio()
    w.wait_page(catalog.LIBRARY, "Conferință", catalog.ADVANCED)
    c.click("Conferință")
    c.screen("Tipul evenimentului")
    option, = [n for n in c.rotation.snapshot() if n.get("class") == "android.widget.CheckedTextView"
               and n.get("text") == WEDDING]
    c.rotation.tap(option)
    portrait(count, first, "first")
    c.step("M061 · atelierul nu aplică un model și nu generează o invitație")
    c.click("Atelier de invitații · Pro")
    w.wait_page("Atelier de invitații", "Continuă manual",
                "Generarea grafică nu este disponibilă, inclusiv în pachetul Pro. Nu se consumă credite.")
    c.back()
    portrait(count, first, "after-workshop")
    unchanged()
    c.click(NEXT)
    portrait(count, second, "before")
    c.step("M061 · anularea filtrelor păstrează pagina a doua")
    c.click(catalog.ADVANCED)
    w.wait_page("Filtre", "Eveniment", "Temă", "Stil")
    c.back()
    portrait(count, second, "cancel")
    unchanged()
    original = c.rotation.activity()
    c.step("M061 · pagina a doua în peisaj la 200%")
    with profile("landscape"):
        landscape = recreated(original, ui.PROFILES["landscape"])
        large_grid("landscape", count, second, full=True)
        unchanged()
        require(c.rotation.activity() == landscape, "Recreare neașteptată în timpul derulării.")
        c.step("M061 · revenire în portret păstrând textul la 200%")
        ui.shell("wm", "size", "640x1136")
        c.sleep(2)
        tall = recreated(landscape, ("640x1136", *ui.PROFILES["landscape"][1:]))
        large_grid("portrait-200", count, second, full=False)
        unchanged()
    c.step("M061 · profil restabilit, pagina anterioară și deconectare")
    recreated(tall, BASE)
    top_of_library()
    portrait(count, second, "restored")
    c.click(PREVIOUS)
    portrait(count, first, "returned")
    c.back()
    c.read_label("PLANUL TĂU")
    unchanged()
    c.note("catalog-rotate", filter=WEDDING, page=2, returnedPage=1, favorites=0, invitations=0)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-catalog-rotate.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M061 · rotire, grilă, paginare și revenire")
    except (Exception, SystemExit) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M061", c.stage, type(exc).__name__, lines)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
