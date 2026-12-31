#!/usr/bin/env python3
"""Catalog filters, latency or per-event draft. Usage: OUTPUT [filters|loading|baptism|birthday|conference]."""
from contextlib import contextmanager
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
from tempfile import TemporaryDirectory
import traceback
from unicodedata import combining, normalize
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("catalog_model", Path(__file__).with_name("android-model-flow.py"))
model = module_from_spec(spec)
spec.loader.exec_module(model)
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
assets = Path(__file__).resolve().parents[1] / "android/src/main/assets"
CATALOG = json.loads((assets / "catalog.json").read_text())
INDEX = json.loads((assets / "catalog-tags.json").read_text())
TAGS = INDEX["tags"]
TYPE = {"all": "Toate evenimentele", "conference": "Conferință", "birthday": "Aniversare personală",
        "anniversary": "Aniversare", "baptism": "Botez"}
EDITORS = {"baptism": ("M241", "aerostat", "balonul"),
           "birthday": ("M242", "confetti", "cireasa"),
           "conference": ("M243", "plan", "orasul")}
STYLE, COLOR, THEME = "elegant", "bej", "congrese"
SEARCH, ADVANCED = "Caută un model", "Temă, stil și culoare"
EMPTY = "Nu am găsit modele pentru aceste filtre."
MISS = "OrhideeAlbastraQA"
LIBRARY = "Biblioteca de modele"


def fold(value):
    return "".join(ch for ch in normalize("NFD", value.casefold()) if not combining(ch))


def expected(kind, style=None, color=None, theme=None, query=""):
    found = []
    for row in CATALOG:
        tag = TAGS[row["id"]]
        if kind != "all" and row["event"] not in (kind, "all"):
            continue
        if style and style not in tag["styles"] or color and color not in tag["colors"]:
            continue
        if theme and theme != tag["category"]:
            continue
        text = fold(row["name"] + " " + row["description"])
        if all(word in text for word in fold(query).split()):
            found.append(row)
    # Event-specific covers precede the general-purpose templates.
    return sorted(found, key=lambda row: row["event"] != kind)


def check(kind, frame=None, *, offset=0, **filters):
    rows = expected(kind, **filters)
    size = len(rows)
    count = EMPTY if not rows else "Un model" if size == 1 else (
        f"{size} modele" if size % 100 in range(1, 20) else f"{size} de modele")
    try:
        nodes = w.wait_page(LIBRARY, TYPE[kind], ADVANCED, count)
    except c.rotation.Failure:
        nodes = c.rotation.snapshot()
        if any(n.get("text") == LIBRARY for n in nodes):
            model.capture("catalog-mismatch")
        raise
    field, = c.rotation.fields(nodes)
    require(field.get("text", "") == filters.get("query", ""), "Căutarea nu corespunde.")
    if frame:
        model.capture(frame)
    # Verify both the total and the actual models, including all matches
    # for the combined filters. The reset page uses curated cover ordering.
    if kind != "all":
        for row in rows[offset:offset + (8 if size <= 8 else 2)]:
            c.controls(row["name"])
    elif not filters:
        c.controls("Nocturne")
    c.note("catalog-checked", kind=kind, count=size, offset=offset)
    return rows


def event_type(current, target):
    c.click(TYPE[current])
    c.screen("Tipul evenimentului")
    option, = [node for node in c.rotation.snapshot()
               if node.get("class") == "android.widget.CheckedTextView" and node.get("text") == TYPE[target]]
    c.rotation.tap(option)
    w.wait_page(LIBRARY, TYPE[target], ADVANCED)


def panel(kind, style=None, color=None, theme=None):
    c.click(ADVANCED)
    color_name = INDEX["coverColors"][color][0] if color else "Toate"
    w.wait_page("Filtre", "Eveniment", "Temă", "Stil")
    for value in (TYPE[kind], INDEX["subcategories"][theme][1] if theme else "Toate temele",
                  INDEX["styleLabels"][style] if style else "Toate stilurile", "Culoare · " + color_name):
        c.controls(value)


def choose(label, current, choice):
    c.controls(label)
    nodes = c.rotation.snapshot()
    index, = [i for i, n in enumerate(nodes) if n.get("text") == label]
    spinner = next(n for n in nodes[index + 1:] if n.get("class") == "android.widget.Spinner")
    c.rotation.tap(spinner)
    deadline = c.monotonic() + 12
    while c.monotonic() < deadline:
        options = [n for n in c.rotation.snapshot() if n.get("text") in (current, choice)]
        if {n.get("text") for n in options} == {current, choice}:
            row, = [n for n in options if n.get("text") == choice]
            c.rotation.tap(row)
            c.controls(choice)
            return
        c.sleep(.25)
    raise c.rotation.Failure("Opțiunea de filtrare lipsește.")


def swatch(selected):
    color = INDEX["coverColors"][COLOR][0]
    c.controls("Culoare · " + (color if selected else "Toate"))
    chip, = [n for n in c.rotation.snapshot() if n.get("class") == "android.widget.Button"
             and n.get("content-desc") == color]
    require(chip.get("selected") == str(selected).lower() and chip.get("text", "") == ("✓" if selected else ""),
            "Starea culorii nu este accesibilă.")
    return chip


def filters():
    if sys.argv[2:] == ["combined"]:
        check("conference", "conference")
    else:
        c.step("catalog după tip și paginare")
        check("conference", "conference")
        c.click("Următoarele")
        check("conference", "conference-next", offset=8)
        c.click("Anterioarele")
        check("conference")
        previous = "conference"
        for kind in ("baptism", "birthday", "anniversary", "conference"):
            event_type(previous, kind)
            check(kind, kind + "-catalog")
            previous = kind

    c.step("M115 · stil, culoare și tip de eveniment")
    criteria = dict(style=STYLE, color=COLOR)
    panel("conference")
    choose("Stil", "Toate stilurile", INDEX["styleLabels"][STYLE])
    c.rotation.tap(swatch(False))
    c.rotation.tap(swatch(True))
    c.rotation.tap(swatch(False))
    swatch(True)
    model.capture("M115")
    c.click("Aplică filtrele")
    rows = check("conference", "M115-combined", **criteria)
    require(1 < len(rows) <= 8 and all(len(rows) < len(alternative) for alternative in (
        expected("conference", style=STYLE), expected("conference", color=COLOR), expected("all", **criteria))),
        "Etichetele selectate nu disting filtrele.")

    c.step("tema conferinței, verificarea modelului și revenire")
    panel("conference", **criteria)
    swatch(True)
    choose("Temă", "Toate temele", INDEX["subcategories"][THEME][1])
    c.click("Aplică filtrele")
    criteria["theme"] = THEME
    row, = check("conference", "M115-theme", **criteria)
    c.click(row["name"])
    c.screen(row["name"])
    c.controls("Vezi invitația cu acest model")
    c.back()
    check("conference", **criteria)
    c.step("M245 · căutare păstrată și recuperare după zero rezultate")
    c.fill(SEARCH, MISS)
    c.click("Aplică filtrele")
    require(not check("conference", "M245", query=MISS, **criteria), "Interogarea ar trebui să nu aibă rezultate.")
    panel("conference", **criteria)
    swatch(True)
    c.back()
    check("conference", query=MISS, **criteria)
    # Remove just the first (fully visible) chip. Keep the search, category and color.
    nodes = c.rotation.snapshot()
    label = "Elimină filtrul " + INDEX["styleLabels"][STYLE]
    chip, = [node for node in nodes if node.get("content-desc") == label]
    require(chip.get("enabled") == chip.get("clickable") == "true", "Filtru indisponibil.")
    c.rotation.tap(chip)
    criteria.pop("style")
    require(not check("conference", "M245-remove", query=MISS, **criteria), "Căutarea s-a pierdut.")
    panel("conference", **criteria)
    swatch(True)
    c.back()
    check("conference", query=MISS, **criteria)
    c.click("Șterge filtrele")
    check("all", "M245-reset")
    panel("all")
    swatch(False)
    c.rotation.tap(swatch(False))
    swatch(True)
    c.click("Resetează")
    check("all", "M115-reset")
    c.back()


def create_event(owner, kind):
    require(not qa.api._request(owner, "/workspaces"), "Contul nu este gol.")
    request = Request(qa.api._BASE + "/workspaces", method="POST",
                      data=json.dumps(dict(title=c.TITLE, eventType=kind)).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=12) as response:
        require(response.status == 201, "Evenimentul nu a fost creat.")
        event = json.load(response)["data"]
    require(event["title"] == c.TITLE and event["eventType"] == kind and event["role"] == "couple_owner"
            and event["status"] == "active", "Tipul sau rolul nu corespunde.")
    if c.target.parent.parent == Path("/tmp") and c.target.parent.name.startswith("sarbato-registration-"):
        with (c.target.parent / (c.target.name + ".event")).open("x") as marker:
            marker.write(c.TITLE + "\n")
    return "/workspaces/" + str(UUID(event["id"]))


def editor(owner, base, kind):
    frame, template, query = EDITORS[kind]
    c.step(frame + " · căutare fără diacritice și aplicare model")
    check(kind, frame + "-catalog")
    c.fill(SEARCH, query)
    c.click("Aplică filtrele")
    results = check(kind, query=query)
    target, = [row for row in results[:8] if row["id"] == template and row["event"] == kind]
    c.click(target["name"])
    c.controls("Folosește acest model")
    c.click("Folosește acest model")
    c.screen("Modificări nesalvate")
    model.capture(frame)
    c.controls("Secțiuni")
    c.controls(target["name"])
    c.click("Previzualizează")
    c.screen("Previzualizare")
    c.controls(TYPE[kind])
    c.controls(c.TITLE)
    model.capture(frame + "-preview")
    c.back()
    c.screen("Modificări nesalvate")
    w.assert_empty(owner, base)
    c.click("Salvează schița")
    c.screen("Schiță salvată")
    saved = model.draft(owner, base, 1)
    cover, = saved["draft"]["document"]["sections"]
    require(saved["draft"]["settings"]["template"] == template and cover["type"] == "hero"
            and cover["content"]["names"] == c.TITLE and cover["content"]["eyebrow"] == TYPE[kind],
            "Modelul sau eticheta evenimentului nu s-au păstrat.")
    model.enter_studio()
    c.screen("Schiță salvată")
    c.controls(target["name"])
    require(model.draft(owner, base, 1) == saved, "Schița s-a schimbat după repornire.")
    c.back()


def loading(gate):
    def wait(index, marker, seconds):
        end = c.monotonic() + seconds
        while c.monotonic() < end:
            require(not any((gate / f"{index}-{m}").exists() for m in ("failed", "timeout")),
                    "Citirea favoritelor a eșuat sau a depășit limita.")
            if (gate / f"{index}-{marker}").exists():
                return
            c.sleep(.05)
        raise c.rotation.Failure("Cererea de favorite nu a fost confirmată.")

    def pending(index):
        wait(index, "waiting", 18)
        nodes = w.wait_page(LIBRARY, TYPE["conference"], "Se încarcă modelele…")
        field, = c.rotation.fields(nodes)
        bookmark, = [n for n in nodes if n.get("content-desc") == "Doar modele salvate"]
        back, = [n for n in nodes if n.get("content-desc") == "Înapoi"]
        require(field.get("enabled") == bookmark.get("enabled") == "false"
                and back.get("enabled") == back.get("clickable") == "true"
                and not any(n.get("text") in (ADVANCED, EMPTY, "Aplică filtrele") for n in nodes),
                "Controale active sau rezultate afișate prematur.")
        c.note("favorites-pending", index=index)

    def release(index):
        (gate / f"{index}-release").touch(exist_ok=False)
        wait(index, "ok", 6)
        c.note("favorites-read", index=index, status=200)

    c.step("M244 · Înapoi în timpul citirii favoritelor")
    pending(1)
    model.capture("M244")
    c.back()
    c.controls("PLANUL TĂU")
    release(1)
    c.sleep(.6)
    home = c.rotation.snapshot()
    require(any(n.get("text") == "PLANUL TĂU" for n in home)
            and not any(n.get("text") in (LIBRARY, "Am înțeles") for n in home),
            "Răspunsul întârziat a înlocuit pagina curentă.")
    model.capture("M244-back")
    c.step("M244 · revenire și încărcare completă")
    w.enter_more()
    c.click("Studio de invitații")
    pending(2)
    release(2)
    nodes = w.wait_page(LIBRARY, ADVANCED, TYPE["conference"])
    field, = c.rotation.fields(nodes)
    bookmark, = [n for n in nodes if n.get("content-desc") == "Doar modele salvate"]
    require(field.get("enabled") == bookmark.get("enabled") == "true"
            and not any(n.get("text") == "Reîncarcă modelele salvate" for n in nodes),
            "Catalogul nu a revenit la starea interactivă.")
    check("conference", "M244-ready")
    c.back()


def run_loading():
    # Scope the extra environment entry to the child's Popen only. In
    # particular, do not change the runner's storage or account selection.
    private_api = qa.private_api
    with TemporaryDirectory(prefix="sarbato-m244-", dir="/tmp") as name:
        @contextmanager
        def delayed(*, journey):
            original = qa.private_env
            try:
                qa.private_env = lambda: {**original(), "SARBATO_QA_M244_GATE": name}
                with private_api(journey=journey):
                    qa.private_env = original
                    yield
            finally:
                qa.private_env = original

        try:
            qa.private_api = delayed
            runner.run(lambda owner: exercise(owner, Path(name)), model.HEIGHT)
        finally:
            qa.private_api = private_api


def exercise(owner, gate=None):
    mode = sys.argv[2] if len(sys.argv) > 2 else "filters"
    kind = "conference" if mode in ("filters", "combined", "loading") else mode
    require(len(CATALOG) == len(TAGS) and {row["id"] for row in CATALOG} == set(TAGS),
            "Clasificarea catalogului nu este completă.")
    c.sign_in()
    base = create_event(owner, kind)
    w.assert_empty(owner, base)
    model.enter_studio()
    if mode == "loading":
        loading(gate)
        w.assert_empty(owner, base)
    elif mode in ("filters", "combined"):
        filters()
        w.assert_empty(owner, base)
    else:
        editor(owner, base, kind)
    c.controls("PLANUL TĂU")
    require(not qa.api._request(owner, "/me/invitation-favorites")["templateIds"]
            and not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"],
            "Favorite, campanii sau destinatari neașteptați.")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or len(sys.argv) == 3 and sys.argv[2] not in ("filters", "combined", "loading", *EDITORS):
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        if sys.argv[2:] == ["loading"]:
            run_loading()
        else:
            runner.run(exercise, model.HEIGHT)
        print("PASS catalog", sys.argv[2] if len(sys.argv) > 2 else "filters")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL catalog", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
