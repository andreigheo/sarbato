"""M023 · focusul de tastatură pe reluarea bugetului la recrearea activității."""
from time import sleep
from PIL import Image

from android_event_identity_profiles import BASE
from android_generation_reader import hierarchy
from android_home_layout import ui
from android_profiles import _access, profile
from android_resume_geometry import PROGRESS, RESUME


def _native():
    # Aceeași citire din dumpsys ca în android_home_reader. Poziția 2 urmează
    # după notificări și cont, înaintea celor două scurtături.
    controls = [(kind, state) for kind, flags, state in hierarchy(_access)
                if flags[1:2] == "F" and "C" in flags]
    ui.require([kind for kind, _ in controls[:5]] ==
               ["ImageButton", "Button", "Button", "LinearLayout", "LinearLayout"],
               "M023 — comenzile native ale configurării nu sunt disponibile.")
    return [i for i, (_, state) in enumerate(controls) if state[1:2] == "F"]


def _ring(c, path, box):
    # Sample the straight top edge inside the primary button, away from text and rounded corners.
    with Image.open(path) as source:
        image = source.convert("RGB")
    x, y, r, b = box
    height = b - y
    start, end = x + (r - x) // 4, r - (r - x) // 4
    def luminance(rgb):
        channels = [v / 255 for v in rgb]
        return sum(weight * (n / 12.92 if n <= .04045 else ((n + .055) / 1.055) ** 2.4)
                   for weight, n in zip((.2126, .7152, .0722), channels))
    def row(y0):
        return sum(luminance(image.getpixel((col, y0))) for col in range(start, end)) / (end-start)
    fill = row(y + height // 5)
    values = [row(i) for i in range(y + 1, y + height // 7)]
    ratios = [(max(v, fill) + .05) / (min(v, fill) + .05) for v in values]
    strong = sum(v >= 3 for v in ratios)
    c.note("focus-contrast", image=path.name, contrast=round(max(ratios), 2), rows=strong)
    ui.require(strong >= 2, "M023 — conturul de focus nu se distinge de buton.")


def _observe(c, stage, config, previous=None):
    ui.require(ui.display() == config, "M023 — configurație neașteptată.")
    width, height = map(int, config[0].split("x"))
    for _ in range(5):
        nodes = [n.attrib for n in c.local.snapshot() if n.get("package") == c.local.PKG]
        buttons = [n for n in nodes if n["class"] == "android.widget.Button" and n["text"] == RESUME]
        if len(buttons) == 1 and ui.find(nodes, "TextView", PROGRESS):
            break
        sleep(.3)
    else:
        raise AssertionError(f"M023 — progresul sau comanda de reluare nu este vizibilă · {stage}")
    button, = buttons
    viewport = ui.bounds(ui.find(nodes, "ScrollView"))
    left, top, right, bottom = viewport
    box = x, y, r, b = ui.bounds(button)
    minimum = round(48 * int(config[1]) / 160)
    focused = [n for n in nodes if n.get("focused") == "true"]
    target = focused == [button]
    native = _native()
    instance = c.login.roles.instance()
    path = c.target / f"M023-focus-{stage}.png"
    ui.capture(path, width, height)
    after = _native()
    if target:
        _ring(c, path, box)
    c.note("resume-focus", profile=stage, config=config, image=path.name, bounds=box, viewport=viewport,
           recreated=None if previous is None else instance != previous,
           focused=target, native=native, after=after, minimum=minimum)
    ui.require(previous is None or instance != previous, "M023 — recrearea activității nu a fost confirmată.")
    ui.require(0 <= left <= x < r <= right <= width and 0 <= top <= y < b <= bottom <= height
               and min(r-x, b-y) >= minimum and button["enabled"] == button["clickable"] ==
               button["focusable"] == "true", f"M023 — butonul este tăiat sau indisponibil · {stage}")
    return instance, target and native == after == [2]


def check_second(c):
    ui.require(ui.display() == BASE and not _access.bound(),
               "M023 — proba de tastatură pornește pe profilul inițial fără TalkBack.")
    for index in range(3):
        c.login.roles.key("TAB")
        observed = _native()
        c.note("resume-tab", expected=index, observed=observed)
        ui.require(observed == [index], "M023 — Tab nu parcurge notificările, contul și reluarea în ordine.")
    instance, focused = _observe(c, "initial", BASE)
    ui.require(focused, "M023 — Tab nu a focalizat Reia de la buget.")

    # Fără Tab, atingere sau derulare după poziționare. profile restaurează
    # configurația inițială și dacă verificarea sau captura eșuează.
    for name in ("phone", "compact"):
        with profile(name):
            changed, kept = _observe(c, name, ui.PROFILES[name], instance)
        instance, restored = _observe(c, name + "-restored", BASE, changed)
        ui.require(kept and restored, f"M023 — focusul s-a pierdut la schimbarea sau revenirea din {name}.")
