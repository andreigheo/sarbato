"""M211 → M041 → M211 · rotire, întrerupere și recitirea accesului la previzualizare."""
import re
import secrets
import select
from time import monotonic
from uuid import UUID

from android_profiles import _layout as ui
from android_resume_inflight import _relay, _turn
from android_access_retry import drop_workspace_read


TITLE = "Previzualizarea scanării PDF"
IMAGE = "Pagina îndreptată"
OFFLINE = "Nu ai conexiune"
GUIDANCE = "Verifică internetul și încearcă din nou."
RETRY = "Încearcă din nou"
BUSY = "Se verifică…"
LOADING = "Se încarcă evenimentele…"


def _protected(c, nodes, activity, expected):
    texts = [" ".join(n.get("text").split()) for n in nodes if n.get("text")]
    ui.require(c.rotation.activity() == activity and sorted(texts) == sorted(expected)
               and all(n.get("content-desc", "") in ("", "Sarbato") and not n.get("hint")
                       and n.get("class") not in ("android.widget.EditText", "android.widget.CheckBox")
                       for n in nodes), "M211 — scanare sau alte date vizibile înainte de confirmarea accesului.")


def _offline(c, qa, nodes, activity, busy=False):
    action = BUSY if busy else RETRY
    _protected(c, nodes, activity, (OFFLINE, GUIDANCE, action))
    button = qa.actions.button(nodes, action)
    x, y, r, b = ui.bounds(button.attrib)
    ui.require(button.get("enabled") == str(not busy).lower()
               and (busy or button.get("clickable") == button.get("focusable") == "true")
               and 0 <= x < r <= 500 and 0 <= y < b <= 1056 and min(r-x, b-y) >= 60
               and not any(n is not button and n.get("clickable") == "true" for n in nodes),
               "M041 — reîncercare inaccesibilă sau comandă suplimentară.")
    return button


def _read_access(c, qa, listener, base, activity, cookie=None):
    for label, route in (("events", "workspaces"), ("account", "me"), ("access", base[1:] + "/bootstrap")):
        ui.require(select.select([listener], [], [], 10)[0], "M211 — recitire absentă.")
        nodes = c.rotation.snapshot()
        if cookie is None:
            _protected(c, nodes, activity, (LOADING,))
        else:
            _offline(c, qa, nodes, activity, busy=True)
            if label == "access":
                c.capture("M041-scan-waiting", 1056)
        qa.actions.exchange(listener, "GET", route, 200, cookie=cookie)
        c.note("scan-access", resource=label, afterRetry=cookie is not None, previewHidden=True, status=200)
    qa.actions.quiet(listener)


def _preview(c, activity, landscape=False):
    deadline = monotonic() + 16
    while monotonic() < deadline:
        nodes = c.local.snapshot()
        ui.require({n.get("package") for n in nodes if n.get("package")} == {c.local.PKG},
                   "M211 — altă aplicație în prim-plan.")
        heading = any(n.get("text") == TITLE for n in nodes)
        image = any(n.get("content-desc") == IMAGE for n in nodes)
        sizes = [n.get("text") for n in nodes if re.fullmatch(r"O pagină A4 · [1-9]\d* KiB", n.get("text", ""))]
        if (landscape and (heading or image)) or (heading and image and len(sizes) == 1):
            ui.require(c.rotation.activity() == activity and not c.rotation.fields(nodes)
                       and all(n.get("content-desc") != "Fotografia documentului" and n.get("text") not in
                               (OFFLINE, BUSY, "Scanează documentul", "Document nou") for n in nodes),
                       "M211 — pagină sau activitate greșită la revenire.")
            if landscape:
                ui.capture(c.target / "M211-preview-landscape.png", 1056, 500)
                page, = [n for n in nodes if n.get("content-desc") == IMAGE]
                left, top, right, bottom = ui.bounds(page.attrib)
                ui.require(heading and 0 <= left < right <= 1056 and 0 <= top < bottom <= 470,
                           "M211 — previzualizarea nu încape în peisaj.")
                edge = 0
                for label in ("Folosește scanarea", "Înapoi la ajustări"):
                    action, = [n for n in nodes if n.get("text") == label]
                    x, y, end, stop = ui.bounds(action.attrib)
                    ui.require(action.get("enabled") == action.get("clickable") == "true"
                               and right < x <= end - 60 <= 996 and edge <= y <= stop - 60 <= 410,
                               "M211 — comanda nu încape lângă pagină.")
                    edge = stop
                    c.note("scan-landscape-action", action=label, bounds=[x, y, end, stop])
                c.note("scan-landscape", heading=heading, pageImage=image, bounds=[left, top, right, bottom])
            return sizes[0] if sizes else None
        c.sleep(.25)
    raise c.rotation.Failure("M211 — previzualizarea PDF nu a revenit.")


def verify_return(c, qa, base, height):
    """Începe și încheie pe previzualizarea PNG-ului sintetic, fără a salva documentul."""
    initial = ("500x1056", "200", "1.0", "no", False)
    ui.require(height == 1056 and ui.display() == initial and base == "/workspaces/" + str(UUID(base.split("/")[-1])),
               "M211 — profil sau eveniment necunoscut.")
    original = c.rotation.activity()
    size = _preview(c, original)
    c.step("M211 · rotirea previzualizării și verificarea accesului în peisaj")
    try:
        with _relay(c, qa) as listener:
            landscape = _turn(c, original, "1056x500")
            _read_access(c, qa, listener, base, landscape)
            _preview(c, landscape, landscape=True)
            qa.actions.quiet(listener)
            c.step("M211 · revenire în portret cu accesul la rețea întrerupt")
            portrait = _turn(c, landscape, initial[0])
            ui.require(select.select([listener], [], [], 10)[0], "M211 — lipsește verificarea la revenire.")
            _protected(c, c.rotation.snapshot(), portrait, (LOADING,))
            cookie = drop_workspace_read(listener)
            dropped = 1
            # HttpURLConnection may retry a GET once after an unexpected EOF.
            if select.select([listener], [], [], 1.5)[0]:
                ui.require(secrets.compare_digest(drop_workspace_read(listener), cookie), "M211 — sesiune diferită.")
                dropped += 1
            _offline(c, qa, c.screen(OFFLINE), portrait)
            c.capture("M041-scan-offline", height)
            qa.actions.quiet(listener)
            c.note("scan-offline", droppedWorkspaceReads=dropped, previewHidden=True)
            c.step("M041 · o reîncercare și revenire la previzualizarea PDF")
            c.rotation.tap(_offline(c, qa, c.rotation.snapshot(), portrait))
            _read_access(c, qa, listener, base, portrait, cookie)
            ui.require(_preview(c, portrait) == size, "M211 — dimensiunea PDF-ului s-a schimbat.")
            qa.actions.quiet(listener)
    finally:
        if ui.display()[0] != initial[0]:
            ui.shell("wm", "size", initial[0])
            c.sleep(2)
        ui.require(ui.display() == initial, "M211 — profilul inițial nu a revenit.")
    c.note("scan-preview-return", retries=1, sameSessionOnRetry=True, sameSize=True, writes=0, restored=True)
