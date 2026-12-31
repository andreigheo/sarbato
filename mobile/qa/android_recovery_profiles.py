"""M042 · propunere existentă, citire indisponibilă, fără generare sau aplicare."""
from contextlib import contextmanager
from datetime import date, timedelta
from time import monotonic, sleep

from PIL import Image

from android_event_identity_profiles import BASE, _swipe
from android_generation_profiles import tap
from android_recovery_network import disconnected
from android_profiles import _layout as ui, profile

PROPOSAL = "Propunerea de plan"
PAGE = "Planul nu e gata"
DETAILS = "Am salvat detaliile evenimentului. Încearcă din nou sau revino mai târziu."
BACK, RETRY, MANUAL, HOME = "Înapoi", "Încearcă din nou", "Continuă manual", "Înapoi acasă"
CONTROLS = {BACK: "ImageButton", RETRY: "Button", MANUAL: "Button", HOME: "Button"}
PROFILES = ("phone", "compact", "tall", "landscape")
ui.PROFILES["phone"] = ("1224x2700", "442", "1.0", "no", False)


def _identity(c):
    day = date.today() + timedelta(days=300)
    months = "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split()
    return f"{c.TITLE} · {day.day} {months[day.month - 1]} {day.year}"


def _proposal_card(c):
    # Titlul cardului este un TextView, acțiunea este pe părintele lui.
    for _ in range(20):
        nodes = [n for n in c.local.snapshot() if n.get("package") == ui.PKG]
        scroll = next((n.attrib for n in nodes if n.get("class") == "android.widget.ScrollView"), None)
        if not scroll or any(n.get("text") == "Se verifică…" for n in nodes):
            sleep(.4)
            continue
        rows = [n for n in nodes if n.get("class") == "android.widget.LinearLayout"
                and n.get("clickable") == "true" and any(child.get("text") == PROPOSAL for child in n)]
        if rows:
            row, = rows
            if ui.reachable(row.attrib, ui.bounds(scroll)):
                return row.attrib
        if scroll["scrollable"] == "true":
            _swipe(scroll)
        else:
            sleep(.4)
    raise AssertionError("M042 — propunerea lipsește din pagina Acasă.")


@contextmanager
def open_offline(c, name, rotation):
    """Începe și încheie pe Acasă, la profilul de referință, cu releul privat activ."""
    ui.require(name in PROFILES and ui.display() == BASE, "M042 — profil inițial incorect.")
    ui.require(rotation is c.rotation, "M042 — controlor diferit.")
    c.step("M042 · profil " + name)
    # M042 nu salvează formular la recreare. Schimbăm profilul cât Acasă se poate reîncărca.
    with profile(name):
        c.screen(c.TITLE)
        _proposal_card(c)
        with disconnected(c):
            tap(_proposal_card(c))
            deadline = monotonic() + 24
            while monotonic() < deadline:
                nodes = ui.snapshot()
                if ui.find(nodes, "ImageButton", BACK) and ui.find(nodes, "ImageView", "Sarbato"):
                    break  # În orizontal titlul poate începe sub marginea vizibilă.
                sleep(.4)
            else:
                raise AssertionError("M042 — antetul nu a apărut.")
            yield
        if name == "phone":
            # Check the on-screen affordance separately from Android Back.
            arrow = ui.find(ui.snapshot(), "ImageButton", BACK)
            ui.require(arrow is not None and arrow["clickable"] == arrow["enabled"] == "true",
                       "M042 — săgeata de revenire nu este disponibilă.")
            tap(arrow)
        else:
            c.local.shell("input", "keyevent", "KEYCODE_BACK")
        c.screen(c.TITLE)
        c.note("M042-back", profile=name, via="header" if name == "phone" else "android")
    ui.require(ui.display() == BASE, "M042 — profil nerestaurat.")
    c.screen(c.TITLE)
    c.screen("PLANUL TĂU")
    c.note("M042-restored", profile=name, home=True)


def _dark_artwork(c, path, region):
    # Ilustrația decorativă nu apare în arborele accesibil. Pe 4c7db8ff hârtia albă
    # ocupa de peste 30 de ori mai mulți pixeli decât semnul de exclamare coral.
    with Image.open(path) as source:
        area = source.crop(region).convert("RGB")
    colors = area.getcolors(area.width * area.height)
    white = sum(n for n, rgb in colors if min(rgb) >= 235)
    coral = sum(n for n, (r, g, b) in colors if r > 200 and max(g, b) < 155)
    c.note("M042-dark-artwork", image=path.name, region=region, white=white, coral=coral)
    ui.require(coral > 0, "M042 — semnul de exclamare nu se vede în tema închisă.")
    ui.require(white < coral, "M042 — fundal alb în zona ilustrației din tema închisă.")
    # O umbră crem trece verificarea fondului alb. Măsurăm sub document și
    # în interiorul colțului, pe conturul resursei originale de 484 × 370.
    unit = min(area.width / 500, 2 * .94)  # ambele profiluri întunecate au 320 dpi
    expected_height = round((76 if area.width > 1000 else 180) * unit)
    ui.require(abs(area.height - round(15 * unit) - round(19 * min(.75 * unit, 1.12))
                   - expected_height) <= 3, "M042 — spațiu neașteptat între antet și titlu.")
    scale = expected_height / 370
    def sample(l, t, r, b):
        x = area.width / 2 - 242 * scale
        y = round(15 * unit)
        patch = area.crop((round(x + l * scale), round(y + t * scale),
                           round(x + r * scale), round(y + b * scale)))
        return patch.convert("L").resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    shadow = sample(170, 330, 300, 350)
    fold = sample(292, 72, 318, 95)
    c.note("M042-paper", image=path.name, shadow=shadow, fold=fold)
    ui.require(shadow < 45 and fold > 185, "M042 — umbra luminoasă sau colțul de hârtie decolorat.")


def check_gesture_area(c, path, bottom):
    with Image.open(path) as source:
        width, height = source.size
        ui.require(bottom < height, "M042 — lipsă zonă rezervată gesturilor.")
        strip = source.crop((0, bottom, width, height)).convert("L")
        # The Android gesture handle is centred. Check the app background
        # on both sides, leaving the shape of the system control unrestricted.
        sides = [strip.crop((x, 0, x + width // 5, strip.height)).resize(
            (1, 1), Image.Resampling.BOX).getpixel((0, 0)) for x in (0, width * 4 // 5)]
        peak = strip.crop((width // 3, 0, width * 2 // 3, strip.height)).getextrema()[1]
    c.note("M042-gesture-area", image=path.name, sides=sides, peak=peak)
    ui.require(max(sides) < 45 and peak - max(sides) >= 70,
               "M042 — bandă deschisă în tema închisă sau indicator de gesturi fără contrast.")


def check(c, name):
    """Inspectează doar M042. Derularea este singura intervenție pe pagină."""
    config = ui.PROFILES[name]
    ui.require(name in PROFILES and ui.display() == config, "M042 — profil diferit.")
    width, height = map(int, config[0].split("x"))
    minimum = round(48 * int(config[1]) / 160)
    identity = _identity(c)
    labels = {"Sarbato": "ImageView", PAGE: "TextView", DETAILS: "TextView", identity: "TextView"}
    expected = {**labels, **CONTROLS}
    seen = set()
    for index in range(24):
        nodes = ui.snapshot()
        scroll, = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
        rect = left, top, right, bottom = ui.bounds(scroll)
        ui.require(0 <= left < right <= width and 0 <= top < bottom <= height
                   and (not config[-1] or top > 0), "M042 — limite sau decupaj incorecte.")
        boxes = {}
        for node in nodes:
            label = " ".join((node["content-desc"] or node["text"]).split())
            interactive = node["clickable"] == "true"
            if not label and not interactive:
                continue
            ui.require(label in expected and node["class"] == "android.widget." + expected[label]
                       and interactive == (label in CONTROLS), "M042 — rol, date sau etichetă incorecte.")
            if not c.login.roles.inside(node, rect):
                continue
            box = x, y, r, b = ui.bounds(node)
            if interactive:
                ui.require(node["focusable"] == node["enabled"] == "true" and min(r-x, b-y) >= minimum,
                           "M042 — comandă inaccesibilă sau sub 48 dp.")
            ui.require(label not in boxes and all(r <= l0 or b <= t0 or x >= r0 or y >= b0
                       for l0, t0, r0, b0 in boxes.values()), "M042 — elemente suprapuse sau duplicate.")
            boxes[label] = box
        seen.update(boxes)
        path = c.target / f"M042-{name}-{index:02d}.png"
        ui.capture(path, width, height)
        c.note("M042-geometry", image=path.name, rect=rect, minimum=minimum,
               controls={key: boxes[key] for key in CONTROLS if key in boxes},
               identity=boxes.get(identity),
               labels=[key in seen for key in labels], missing=[key for key in CONTROLS if key not in seen])
        if index == 0 and config[3] == "yes":
            ui.require(BACK in boxes, "M042 — antetul nu se vede integral la deschidere.")
            heading = ui.find(nodes, "TextView", PAGE)
            end = ui.bounds(heading)[1] if heading else bottom
            _dark_artwork(c, path, (left, boxes[BACK][3], right, end))
            check_gesture_area(c, path, bottom)
        if index == 0 and name in ("phone", "tall"):
            ui.require(RETRY in boxes, "M042 — reîncercarea nu se vede integral la deschidere.")
        if index == 0 and name == "compact":
            ui.require(set(CONTROLS) <= boxes.keys(),
                       "M042 — o zonă de apăsare iese din ecranul compact la 150%.")
        if index == 0 and name == "landscape":
            ui.require(PAGE in boxes and DETAILS in boxes,
                       "M042 — explicația nu se vede integral în orizontal la 200%.")
        if HOME in boxes:
            ui.require(seen == set(expected), "M042 — conținut sau comenzi lipsă.")
            return
        _swipe(scroll)
    raise AssertionError("M042 — ultima acțiune nu este accesibilă.")
