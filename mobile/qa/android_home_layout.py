"""Geometry of a workspace home with fixed tabs or scrolling navigation."""
from android_profiles import _layout as ui
from android_event_identity_profiles import _swipe

ui.PROFILES["phone"] = ("1224x2700", "442", "1.0", "no", False)
END = "Schimbă evenimentul"
MENU = {"Acasă", "Plan", "Invitați", "Buget", "Mai mult"}


def walk(c, name, frame, actions, alignment_label):
    size, density, _, _, cutout = ui.PROFILES[name]
    width, height = map(int, size.split("x"))
    minimum = round(48 * int(density) / 160)
    expected = {"Notificări", "Setările contului", *actions, "Adaugă o sarcină", END, "Mai mult"}
    if name in ("phone", "tall"):
        expected |= MENU
    else:
        expected |= {"Invitați", "Buget"}
    seen = set()
    title_left = None
    badge_aligned = False
    for i in range(40):
        tree = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
        nodes = [n.attrib for n in tree]
        scroll = ui.find(nodes, "ScrollView")
        rect = left, top, right, bottom = ui.bounds(scroll)
        ui.require(0 <= left < right <= width and 0 <= top < bottom <= height and (not cutout or top > 0),
                "Zona de derulare depășește ecranul.")
        path = c.target / f"{frame}-{name}-{i:02d}.png"
        ui.capture(path, width, height)
        heading = ui.find(nodes, "TextView", c.TITLE)
        if heading:
            title_left = ui.bounds(heading)[0]
        badge = ui.find(nodes, "TextView", alignment_label)
        if badge and top < ui.bounds(badge)[1] < ui.bounds(badge)[3] < bottom:
            start = ui.bounds(badge)[0]
            c.note("alignment", title=title_left, badge=start, image=path.name)
            ui.require(title_left == start, "Eticheta planului este decalată.")
            badge_aligned = True
        boxes = {}
        for element in tree:
            n = element.attrib
            if n["clickable"] != "true":
                continue
            label = n["content-desc"] or n["text"]
            if not label:
                # The clickable card owns its TextView. Use only its own descendants.
                label = next((child.get("text") for child in element.iter("node")
                              if child.get("class") == "android.widget.TextView" and child.get("text")), "")
            x, y, r, b = box = ui.bounds(n)
            if not (top < y < b < bottom or (label in MENU and bottom <= y < b <= height)):
                continue
            ui.require(0 <= x < r <= width and n["enabled"] == "true", "Comandă indisponibilă.")
            if min(r-x,b-y) < minimum:
                c.note("small", control=label, bounds=box, minimum=minimum)
                raise AssertionError("Comandă sub 48 dp.")
            ui.require(all(r <= l0 or b <= t0 or x >= r0 or y >= b0 for l0,t0,r0,b0 in boxes.values()),
                    "Comenzi suprapuse.")
            boxes[label or str(box)] = box
        seen.update(boxes)
        c.note("geometry", image=path.name, rect=rect, controls=boxes, missing=sorted(expected-seen))
        if i == 0 and name in ("phone", "tall"):
            ui.require(set(actions) | MENU <= seen and ui.find(nodes, "Button", "Acasă")["selected"] == "true",
                    "Lipsește acțiunea recomandată sau meniul.")
        if END in boxes:
            ui.require(expected <= seen and badge_aligned, "Traseu incomplet.")
            return
        _swipe(scroll)
    raise AssertionError("Ultima acțiune nu a fost găsită.")
