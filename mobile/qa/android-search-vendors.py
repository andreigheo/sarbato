#!/usr/bin/env python3
"""M055 · numai catalog temporar, două profiluri fără fotografii, fără contactare."""
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import signal
import sys
import traceback

from PIL import Image, ImageChops, ImageFont

sys.dont_write_bytecode = True
from android_profiles import _layout as ui

spec = spec_from_file_location("favorites", Path(__file__).with_name("android-favorites-flow.py"))
f = module_from_spec(spec)
spec.loader.exec_module(f)
c, w, qa, runner, require = f.c, f.w, f.qa, f.runner, f.require
local, rotation = f.local, f.rotation
FIELD, CLEAR, GROUP = "Caută în eveniment", "Șterge căutarea", "FURNIZORI"
SUBTITLES = {f.FIRST: f.REGION, f.SECOND: "Muzică"}
DISPLAY = ("500x1055", "200", "1.0", "no", False)
FONT = Path(__file__).resolve().parents[1] / "shared/res/font/afacadflux.ttf"


def audit(owner, base, ids):
    read = lambda path: qa.api._request(owner, path)
    hits = read(base + "/search?q=" + f.TOKEN)["items"]
    require(len(hits) == 2 and {(r["id"], r["type"], r["title"], r["subtitle"], r["href"]) for r in hits}
            == {(org, "vendor", name, "music", "/marketplace/" + name.lower()) for name, org in ids.items()},
            "Identitate, categorie sau adresă neașteptată în căutare.")
    batch = read("/marketplace/vendors?limit=50&ids=" + ",".join(ids.values()))
    require(len(batch["items"]) == 2 and not batch.get("nextCursor")
            and {r["headline"]: r["vendorOrganizationId"] for r in batch["items"]} == ids,
            "Catalogul nu conține exact cele două organizații de probă.")
    profiles = {}
    for row in batch["items"]:
        name = row["headline"]
        org = ids[name]
        profile = read("/marketplace/vendors/" + name.lower())
        for item in (row, profile):
            require(item["vendorOrganizationId"] == org and item["headline"] == name
                    and item["slug"] == name.lower() and item["publicationStatus"] == "PUBLISHED"
                    and item["categories"] == ["MUSIC"] and not any(item.get(k) for k in
                        ("coverImageUrl", "logoUrl", "publicEmail", "publicPhone", "customCategoryLabel"))
                    and [(r["vendorOrganizationId"], r["city"]) for r in item["serviceRegions"]]
                    == ([(org, "Brașov")] if name == f.FIRST else []), "Profil sau regiune neconfirmată.")
        require(profile["portfolio"] == [] and profile["description"] == "Profil sintetic temporar pentru verificarea listelor."
                and all(r["vendorOrganizationId"] == org for r in profile["packages"] + profile["services"])
                and [r["name"] for r in profile["packages"]] == ([f.PACKAGE] if name == f.FIRST else [])
                and [r["name"] for r in profile["services"]] == ([f.SERVICE] if name == f.FIRST else []),
                "Conținut nesintetic în profil.")
        profiles[name] = profile
    for key in ("vendor-favorites", "vendor-shortlists", "rfqs", "offers", "bookings"):
        require(read(base + "/" + key)["items"] == [], "Date comerciale modificate.")
    w.assert_empty(owner, base)
    return profiles


def checked_tree():
    # Keep the entire raw hierarchy in memory. Do not silently drop other packages.
    nodes = local.snapshot()
    allowed = {"", "Înapoi", "Căutare", FIELD, CLEAR, "×", f.TOKEN, GROUP, *SUBTITLES, *SUBTITLES.values(),
               *(name[0] for name in SUBTITLES)}
    require(nodes and all(n.get("package") == local.PKG and
                          all(n.get(k, "").strip() in allowed for k in
                              ("text", "content-desc", "hint", "hint-text", "error", "state-description"))
                          for n in nodes), "Altă fereastră sau text nepermis. Captură refuzată.")
    field, = rotation.fields(nodes)
    clear, = [n for n in nodes if n.get("content-desc") == CLEAR]
    back, = [n for n in nodes if n.get("content-desc") == "Înapoi"]
    group, = [n for n in nodes if n.get("text") == GROUP]
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    viewport = ui.bounds(scroll.attrib)
    require(viewport == (0, 0, 500, 1025) and field.get("text") == f.TOKEN
            and all(sum(n.get("text") == v for n in nodes) == 1 for v in (*SUBTITLES, *SUBTITLES.values()))
            and sum(n.get("text") == "Căutare" for n in nodes) == 1, "Alt profil, ecran sau termen.")
    rows = {}
    edge = ui.bounds(group.attrib)[3]
    for row in nodes:
        if row.get("clickable") != "true" or row in (field, clear, back):
            continue
        texts = [n.get("text") for n in row.iter("node") if n.get("text")]
        # An uncompressed dump can also contain the decorative TextView.
        if len(texts) == 3 and texts[1] in SUBTITLES and texts[0] == texts[1][0]:
            texts = texts[1:]
        require(len(texts) == 2 and texts[0] not in rows and SUBTITLES.get(texts[0]) == texts[1],
                "Profil duplicat sau subtitlu asociat altui furnizor.")
        x, y, right, bottom = ui.bounds(row.attrib)
        require(edge <= y < bottom < viewport[3] and 0 <= x < right <= 500, "Rând suprapus sau tăiat.")
        edge = bottom
        rows[texts[0]] = row
    require(rows.keys() == SUBTITLES.keys(), "Lipsește un furnizor.")
    for n in (field, clear, back, *rows.values()):
        x, y, r, b = ui.bounds(n.attrib)
        require(n.get("clickable") == n.get("enabled") == n.get("focusable") == "true"
                and 0 <= x < r <= 500 and 0 <= y < b <= viewport[3] and min(r-x, b-y) >= 60,
                "Control indisponibil sau sub 48 dp.")
    return rows


def glyph(letter):
    # vendorPicture uses Afacad Flux 740. The decorative letter is deliberately
    # excluded from TalkBack, so an accessibility label is insufficient evidence.
    font = ImageFont.truetype(str(FONT), 23)
    font.set_variation_by_axes([0, 740])
    mask = font.getmask(letter)
    image = Image.new("L", mask.size)
    image.putdata(mask)
    return normalized(image)


def normalized(image):
    box = image.getbbox()
    require(box and min(box[2]-box[0], box[3]-box[1]) >= 7, "Inițială absentă sau prea mică.")
    return image.crop(box).resize((32, 32)).point(lambda n: 255 if n > 127 else 0)


def check_initials(image, rows):
    letters = {name: glyph(name[0]) for name in rows}
    for name, row in rows.items():
        left, top, _, bottom = ui.bounds(row.attrib)
        title, = [n for n in row.iter("node") if n.get("text") == name]
        right = ui.bounds(title.attrib)[0]
        require(right - left >= 60, "Spațiu insuficient pentru inițială.")
        area = image.crop((left, top+4, right-4, bottom-4)).getchannel("G")
        observed = normalized(area.point(lambda n: 255 if n < 128 else 0))
        scores = {}
        for key, expected in letters.items():
            overlap = 1024 - ImageChops.darker(observed, expected).histogram()[0]
            union = 1024 - ImageChops.lighter(observed, expected).histogram()[0]
            scores[key] = overlap / max(1, union)
        other, = [v for k, v in scores.items() if k != name]
        c.note("initial", letter=name[0], similarity=round(scores[name], 3), other=round(other, 3))
        require(scores[name] >= .55 and scores[name] > other + .08, "Inițială absentă sau inversată.")


def results(frame=None):
    w.wait_page("Căutare", GROUP, *SUBTITLES, *SUBTITLES.values())
    rows = checked_tree()
    boxes = lambda items: {name: ui.bounds(row.attrib) for name, row in items.items()}
    if frame:
        require(ui.display() == DISPLAY, "Dimensiuni neconfirmate.")
        data = local.adb("exec-out", "screencap", "-p")
        current = checked_tree()
        require(boxes(current) == boxes(rows), "Ecran schimbat în timpul capturii.")
        with Image.open(BytesIO(data)) as image:
            require(image.format == "PNG" and image.size == (500, 1055), "Captură neașteptată.")
            check_initials(image, current)
        with (c.target / (frame + ".png")).open("xb") as file:
            file.write(data)
        rows = current
    c.note("results", frame=frame, rows={k[0]: v for k, v in boxes(rows).items()}, termRetained=True)
    return rows


def exercise(owner):
    require(ui.display() == DISPLAY and ui.PKG == local.PKG and ui.SERIAL == local.SERIAL,
            "Profil de referință incorect.")
    c.step("M055 · două organizații sintetice pe o conferință privată")
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"planning.read", "marketplace.read", "marketplace.favorite", "marketplace.shortlist"} <= grants
            and not qa.api._request(owner, base + "/search?q=" + f.TOKEN)["items"],
            "Termen existent sau acces incomplet.")
    f.vendors.audit(owner, base)
    ids = f.seed(owner, base)
    initial = audit(owner, base, ids)
    # The disposable owner now has vendor contexts too. Enter only the event.
    runner.login.stop_localqa()
    c.launch()
    rotation.tap(runner.login.welcome())
    c.screen("Unde vrei să intri?")
    c.click("Evenimentele mele")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click(c.TITLE)
    w.home()
    w.enter_more()
    c.click(FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(FIELD, f.TOKEN)
    c.click("Caută")
    rows = results("M055-vendors")
    for name, subtitle in SUBTITLES.items():
        c.step("M055 · profil sintetic " + name[0] + " și revenire la aceiași furnizori")
        rotation.tap(rows[name])
        nodes = w.wait_page("Furnizor", name, subtitle, "Liste scurte")
        require(any(n.get("content-desc") == "Adaugă la favorite · " + name for n in nodes)
                and not any(n.get("text") in ((set(ids) - {name}) | {"Portofoliu"})
                            or n.get("content-desc", "").startswith("Fotografia ") for n in nodes),
                "Profil diferit, favorit schimbat sau fotografie neașteptată.")
        c.note("profile", letter=name[0], subtitle=subtitle, favorite=False)
        c.back()
        rows = results("M055-vendors-return" if name == f.SECOND else None)
    c.back()
    w.more()
    require(audit(owner, base, ids) == initial, "Profiluri modificate în timpul verificării.")
    c.click("Schimbă evenimentul")
    c.screen("Unde vrei să intri?")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    c.note("verified", profiles=2, returned=2, commercialWrites=0, photos=False, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-search-vendors.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(len(qa.private_env()) == 5 and all(qa.private_env().values()),
                "Sunt necesare baza și stocarea temporare.")
        runner.run(exercise, 1055)
        require(sum(entry["event"] == "fixture-removed" for entry in c.diagnostics) == 2,
                "Eliminarea profilurilor nu este confirmată.")
        print("PASS M055 · două profiluri sintetice, inițiale, regiune și reveniri fără contact.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
