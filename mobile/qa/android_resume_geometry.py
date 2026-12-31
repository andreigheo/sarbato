"""M023 la 500 × 1055, 200 dpi, imediat după captura inițială din Acasă."""
from itertools import combinations

from android_profiles import _layout as ui


HEADING = "Continuă configurarea"
PROGRESS = "Ai completat 2 din 4 pași"
RESUME = "Reia de la buget"
LINKS = ("Lista de invitați", "Modele de invitații")
TABS = ("Acasă", "Plan", "Invitați", "Buget", "Mai mult")
WIDTH, HEIGHT = 500, 1055
TOUCH = round(48 * 200 / 160)


def _progress_bar(path, top, bottom):
    # Bara este decorativă în arborele Android. Măsurăm ambele culori între text și buton.
    from PIL import Image
    with Image.open(path) as source:
        ui.require(source.size == (WIDTH, HEIGHT), "M023 — dimensiuni greșite ale capturii.")
        image = source.convert("RGB")
    pixels = image.load()

    def near(x, y, color):
        return all(abs(a - b) <= 5 for a, b in zip(pixels[x, y], color))

    fill, track = (157, 48, 33), (230, 215, 227)
    rows = [y for y in range(top, bottom)
            if near(WIDTH // 4, y, fill) and near(3 * WIDTH // 4, y, track)]
    ui.require(len(rows) >= 9 and rows[-1] - rows[0] + 1 == len(rows),
               "M023 — bara de progres lipsește sau este întreruptă.")
    middle = rows[len(rows) // 2]
    segments = []
    for shade in (fill, track):
        xs = [x for x in range(WIDTH) if near(x, middle, shade)]
        ui.require(xs[-1] - xs[0] + 1 == len(xs), "M023 — segment de progres întrerupt.")
        segments.append((xs[0], xs[-1] + 1))
    (left, split), (next_x, right) = segments
    ui.require(next_x - split in (0, 1) and abs(split - left - (right - next_x)) <= 2,
               "M023 — progresul vizual nu corespunde celor doi pași din patru.")
    return left, rows[0], right, rows[-1] + 1


def check_second(c):
    nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]

    def unique(matches, description):
        ui.require(len(matches) == 1, f"M023 — element absent sau duplicat · {description}")
        return matches[0]

    scroll = unique([n for n in nodes if n.get("class") == "android.widget.ScrollView"], "derulare")
    viewport = left, top, right, edge = ui.bounds(scroll.attrib)
    ui.require(0 <= left < right <= WIDTH and 0 <= top < edge < HEIGHT, "M023 — derulare în afara ecranului.")
    boxes = {}

    def measure(name, node, limits=viewport, target=False):
        x, y, r, b = boxes[name] = ui.bounds(node.attrib)
        l0, t0, r0, b0 = limits
        ui.require(l0 <= x < r <= r0 and t0 <= y < b <= b0, f"M023 — element tăiat · {name}")
        if target:
            ui.require(node.get("clickable") == node.get("enabled") == node.get("focusable") == "true"
                       and min(r-x, b-y) >= TOUCH, f"M023 — comandă inaccesibilă sau sub 48 dp · {name}")

    for label in (c.TITLE, HEADING, PROGRESS):
        name = "Titlu" if label == c.TITLE else label
        measure(name, unique([n for n in nodes if n.get("class") == "android.widget.TextView"
                              and n.get("text") == label], name))
    for label in (RESUME, *LINKS):
        # La scurtături întreaga linie este activă, iar textul se află într-un descendent.
        matches = [n for n in scroll.iter("node") if n.get("clickable") == "true"
                   and any(child.get("text") == label for child in n.iter("node"))]
        measure(label, unique(matches, label), target=True)

    tabs = [n for n in nodes if n.get("class") == "android.widget.Button" and ui.bounds(n.attrib)[1] >= edge]
    ui.require(tuple(n.get("text") for n in tabs) == TABS and
               [n.get("text") for n in tabs if n.get("selected") == "true"] == ["Acasă"],
               "M023 — ordinea sau selecția filelor este incorectă.")
    for name, tab in zip(TABS, tabs):
        measure(name, tab, (left, edge, right, HEIGHT - round(24 * 200 / 160)), target=True)
    ui.require(len({boxes[name][1::2] for name in TABS}) == 1 and
               all(boxes[a][2] <= boxes[b][0] for a, b in zip(TABS, TABS[1:])),
               "M023 — filele nu sunt aliniate în ordine de la stânga la dreapta.")

    boxes["Bară"] = _progress_bar(c.target / "M023.png", boxes[PROGRESS][3], boxes[RESUME][1])
    c.note("resume-geometry", image="M023.png", viewport=viewport, boxes=boxes, minimum=TOUCH)
    stack = ("Titlu", HEADING, PROGRESS, "Bară", RESUME, *LINKS)
    ui.require(all(boxes[a][3] <= boxes[b][1] for a, b in zip(stack, stack[1:])),
               "M023 — ordinea progresului, butonului și scurtăturilor este incorectă.")
    start, end = boxes["Titlu"][::2]
    ui.require(all(abs(boxes[name][0] - start) <= 1 and abs(boxes[name][2] - end) <= 1 for name in stack),
               "M023 — progresul sau comenzile nu sunt aliniate cu titlul.")
    for (a, (x, y, r, b)), (other, (x0, y0, r0, b0)) in combinations(boxes.items(), 2):
        ui.require(r <= x0 or b <= y0 or x >= r0 or y >= b0, f"M023 — suprapunere · {a} / {other}")
