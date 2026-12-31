"""M021 · alegerea rolului pe contul sintetic din android-context-list.py."""
import re

from android_profiles import _access, _layout as ui, profile, talkback


BASE = ("500x1055", "200", "1.0", "no", False)
HEADER = ("Bun venit, Ana!", "Unde vrei să intri?")
EVENT = "Ana & Mihai"
ROWS = {
    "Evenimentele mele": (EVENT,),
    "Cont de furnizor": ("Organizațiile mele",),
    "Creează un eveniment": (),
    "Adaugă un profil profesional": (),
    "Deschide o invitație": (),
}
LOGOUT = "Deconectare"
ORDER = (*ROWS, LOGOUT)
TEXTS = (*HEADER, *(text for key, details in ROWS.items() for text in (key, *details)), LOGOUT)
require = ui.require


def _frame(c, config):
    resolution, dpi, _, _, cutout = config
    width, height = map(int, resolution.split("x"))
    nodes = [n for n in c.local.snapshot() if n.get("package") == ui.PKG]
    scroll, = [n.attrib for n in nodes if n.get("class") == "android.widget.ScrollView"]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= width and 0 <= top < bottom <= height and (not cutout or top > 0),
            "M021 — decupaj sau limite de ecran incorecte.")
    labels = [(n.get("text"), ui.bounds(n.attrib)) for n in nodes if n.get("text")]
    texts = dict(labels)
    require(len(texts) == len(labels) and tuple(texts) == tuple(t for t in TEXTS if t in texts) and
            all(n.get("content-desc", "") in ("", "Sarbato") for n in nodes),
            "M021 — text, ordine sau context neautorizat în selector.")
    visible, edge = {}, top
    for node in nodes:
        if node.get("clickable") != "true":
            continue
        box = x, y, r, b = ui.bounds(node.attrib)
        require(node.get("enabled") == node.get("focusable") == "true"
                and left <= x < r <= right and edge <= y < b <= bottom,
                "M021 — control inactiv, suprapus sau în afara ecranului.")
        edge = b
        # La margini UI Automator poate omite chiar titlul unui rând parțial vizibil.
        if not c.login.roles.inside(node.attrib, rect):
            continue
        require(min(r - x, b - y) >= round(48 * int(dpi) / 160), "M021 — țintă sub 48 dp.")
        labels = [child for child in node.iter("node") if child.get("text")]
        require(labels, "M021 — control fără etichetă.")
        key = labels[0].get("text")
        if key == LOGOUT:
            require(node.get("class") == "android.widget.Button", "M021 — lipsește butonul final.")
        else:
            require(node.get("class") == "android.widget.LinearLayout" and key in ROWS and
                    tuple(n.get("text") for n in labels[1:]) == ROWS[key],
                    "M021 — titlu sau detaliu asociat altui rol.")
            previous = y
            for label in labels:
                lx, ly, lr, lb = ui.bounds(label.attrib)
                require(x <= lx < lr <= r and previous <= ly < lb <= b,
                        "M021 — text suprapus sau tăiat în rând.")
                previous = lb
        visible[key] = box
    return scroll, visible, texts


def _walk(c, name, config):
    size = tuple(map(int, config[0].split("x")))
    c.screen(HEADER[0])
    reached, observed = {}, set()
    for step in range(24):
        scroll, visible, texts = _frame(c, config)
        if not step:
            require(HEADER[0] in texts, "M021 — titlul lipsește la intrare.")
            initial = visible, texts
        if not step and name == "reference":
            path = c.target / "M021.png"
            require(path.is_file(), "M021 — lipsește captura inițială.")
        else:
            path = c.target / f"M021-{name}-{step:02d}.png"
            ui.capture(path, *size)
        reached.update(visible)
        observed.update(texts)
        c.note("M021-layout", profile=name, config=config, png=path.name, viewport=ui.bounds(scroll),
               controls=visible, labels=texts, measured=len(reached))
        if LOGOUT in visible:
            require(tuple(reached) == ORDER and observed == set(TEXTS),
                    "M021 — texte sau comenzi lipsă înainte de Deconectare.")
            return initial
        c.login.roles.swipe(scroll)
    raise RuntimeError("M021 — ultima comandă nu este accesibilă.")


def _restore(c, initial, name):
    require(ui.display() == BASE and not _access.bound(), "M021 — profilul standard nu a revenit.")
    for _ in range(8):
        scroll, visible, texts = _frame(c, BASE)
        if (visible, texts) == initial:
            c.note("M021-restored", profile=name, controls=visible, labels=texts)
            return
        c.login.roles.swipe(scroll, toward_top=True)
    raise RuntimeError("M021 — selectorul nu a revenit la geometria inițială.")


def _focus(reader):
    # UI Automator ar suspenda TalkBack. Numărăm doar rândurile apăsabile și butonul final.
    dump = reader.shell("dumpsys", "activity", _access.ENTRY)
    require("mResumed=true" in dump, "M021 nu este în prim-plan.")
    rows = re.findall(r"^\s*android\.widget\.(LinearLayout|Button)\{[\da-fA-F]+\s+VF\S*C\S*\s+(\S+)",
                      dump.partition("View Hierarchy:")[2], re.M)
    require([kind for kind, _ in rows] == ["LinearLayout"] * len(ROWS) + ["Button"],
            "M021 — structura nativă nu corespunde celor șase comenzi.")
    active = [key for key, (_, state) in zip(ORDER, rows) if state[1:2] == "F"]
    require(len(active) <= 1, "M021 — focus ambiguu.")
    return active[0] if active else None


def _accessibility(c):
    with talkback() as reader:
        for _ in range(len(ORDER) + 2):
            reader.tab()
            if _focus(reader) == ORDER[0]:
                break
        for index, key in enumerate(ORDER):
            if index:
                reader.tab()
            require(_focus(reader) == key, f"M021 — Tab nu a ajuns la {key}.")
            path = c.target / f"M021-tab-{index:02d}.png"
            ui.capture(path, 500, 1055)
            reader.check()
            require(_focus(reader) == key, "M021 — focus modificat în timpul capturii.")
            c.note("M021-tab", control=key, png=path.name, talkback=True)


def check(c):
    require(c.local.PKG == ui.PKG and c.local.SERIAL == ui.SERIAL and c.TITLE == EVENT
            and ui.display() == BASE and not _access.bound(), "M021 — profil sau eveniment incorect.")
    c.step("M021 · selectorul de referință")
    initial = _walk(c, "reference", BASE)
    _restore(c, initial, "reference")
    for name in ("compact", "tall", "landscape"):
        c.step("M021 · " + name)
        with profile(name):
            _walk(c, name, ui.PROFILES[name])
        _restore(c, initial, name)
    c.step("M021 · Tab cu TalkBack")
    _accessibility(c)
    _restore(c, initial, "talkback")
