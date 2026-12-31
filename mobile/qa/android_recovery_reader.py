"""M042 · ordine Tab, contrast și reîncercare offline cu TalkBack activ."""
from time import sleep
from PIL import Image

from android_generation_reader import hierarchy
from android_recovery_network import RETRY_INFO
from android_profiles import _access, _layout as ui, talkback


TITLE = "Planul nu e gata"
INFO = "Am salvat detaliile evenimentului. Încearcă din nou sau revino mai târziu."
ORDER = ("Înapoi", "Încearcă din nou", "Continuă manual", "Înapoi acasă")
KINDS = ("ImageButton", "Button", "Button", "Button")


def _frame(c, explanation=INFO):
    nodes = [n.attrib for n in c.local.snapshot() if n.get("package") == c.local.PKG]
    viewport = ui.find(nodes, "ScrollView")
    ui.require(viewport is not None, "M042 — zona de derulare lipsește.")
    left, top, right, bottom = ui.bounds(viewport)
    ui.require(0 <= left < right <= 500 and 0 <= top < bottom <= 1055, "M042 — limite incorecte.")
    boxes = {}
    controls = []
    for node in nodes:
        kind = node["class"].split(".")[-1]
        label = " ".join((node["text"] or node["content-desc"]).split())
        if node["clickable"] == "true":
            controls.append((label, kind))
            ui.require(label in ORDER and node["enabled"] == node["focusable"] == "true",
                       "M042 — comandă necunoscută sau indisponibilă.")
        elif kind == "TextView" and label:
            if label.startswith(c.TITLE + " · "):
                label = "Eveniment"
            elif label == explanation:
                label = "Explicație"
            ui.require(label in (TITLE, "Explicație", "Eveniment"), "M042 — text neașteptat.")
        else:
            continue
        x, y, r, b = ui.bounds(node)
        # On the reference portrait the two secondary actions share one baseline.
        ui.require(label not in boxes and left <= x < r <= right and top <= y < b <= bottom
                   and all(box[3] <= y or (prior == ORDER[2] and label == ORDER[3]
                           and box[2] < x and box[1] == y and box[3] == b) for prior, box in boxes.items()),
                   f"M042 — element tăiat, duplicat sau suprapus · {label}")
        if label in ORDER:
            ui.require(min(r-x, b-y) >= 60, f"M042 — țintă sub 48 dp · {label}")
        boxes[label] = (x, y, r, b)
    ui.require(controls == list(zip(ORDER, KINDS)) and
               tuple(boxes) == (ORDER[0], TITLE, "Explicație", "Eveniment", *ORDER[1:]),
               "M042 — roluri, etichete sau ordine incorecte.")
    manual, home = boxes[ORDER[2]], boxes[ORDER[3]]
    ui.require(manual[1] == home[1] and manual[2] < home[0] and manual[3] == home[3],
               "M042 — acțiunile secundare nu încap pe rândul comun la 500 × 1055.")
    return boxes


def _luminance(rgb):
    channels = [v / 255 for v in rgb]
    return sum(weight * (n / 12.92 if n <= .04045 else ((n + .055) / 1.055) ** 2.4)
               for weight, n in zip((.2126, .7152, .0722), channels))


def _contrast(c, path, boxes):
    with Image.open(path) as source:
        ui.require(source.size == (500, 1055), "M042 — captură de altă dimensiune.")
        image = source.convert("RGB")
    for label, (x, y, r, b) in boxes.items():
        if label == ORDER[0]:
            continue  # Înapoi are doar pictogramă.
        # Excludem pictograma calendarului, conturul butonului și rama TalkBack.
        side = (r - x) // 6
        inset = (b - y) // 5 if label in ORDER else 0
        area = image.crop((x + side, y + inset, r - side, b - inset))
        colors = sorted(area.getcolors(area.width * area.height), reverse=True)
        ui.require(len(colors) > 1 and colors[1][0] >= 24, f"M042 — text nedetectabil · {label}")
        background, ink = (item[1] for item in colors[:2])
        low, high = sorted(map(_luminance, (background, ink)))
        ratio = (high + .05) / (low + .05)
        c.note("recovery-contrast", image=path.name, label=label, background=background,
               ink=ink, ratio=round(ratio, 2))
        ui.require(ratio >= 4.5, f"M042 — contrast insuficient · {label}")


def _focus(reader):
    controls = [(kind, state) for kind, flags, state in hierarchy(reader)
                if flags[1:2] == "F" and "C" in flags]
    ui.require(tuple(kind for kind, _ in controls) == KINDS, "M042 — structura nativă s-a schimbat.")
    return [index for index, (_, state) in enumerate(controls) if state[1:2] == "F"]


def exercise(c):
    c.step("M042 · contrast și navigare cu Tab în prezența TalkBack")
    ui.require(ui.display() == ("500x1055", "200", "1.0", "no", False) and not _access.bound(),
               "M042 — profil inițial diferit.")
    boxes = _frame(c)
    c.note("recovery-layout", boxes=boxes)
    _contrast(c, c.target / "M042.png", boxes)
    # UI Automator ar întrerupe TalkBack. În acest bloc citim doar ierarhia nativă.
    with talkback() as reader:
        for index, label in enumerate(ORDER):
            reader.tab()
            observed = _focus(reader)
            c.note("recovery-tab", expected=index, observed=observed, label=label)
            ui.require(observed == [index], f"M042 — Tab nu a focalizat comanda · {label}")
            path = c.target / f"M042-tab-{index:02d}.png"
            ui.capture(path, 500, 1055)
            reader.check()
            ui.require(_focus(reader) == observed, "M042 — focus instabil în timpul capturii.")
            _contrast(c, path, {label: boxes[label]})
            if label == "Încearcă din nou":
                c.rotation.port_free()
                reader.shell("input", "keyevent", "KEYCODE_ENTER")
                sleep(2)
                reader.check()
                ui.require(_focus(reader) == observed, "M042 — reîncercarea a pierdut focalizarea.")
                retry = c.target / "M042-reader-retry.png"
                ui.capture(retry, 500, 1055)
                _contrast(c, retry, {"Explicație": boxes["Explicație"]})
                c.note("recovery-reader-retry", activation="Enter", focused=index)
    ui.require(not _access.bound() and _frame(c, RETRY_INFO) == boxes,
               "M042 — mesajul de reconectare lipsește sau elementele s-au deplasat.")
    c.note("recovery-reader", order=ORDER, restored=True)
