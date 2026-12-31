"""M042 · reîncercare la 150% în tema închisă, întâi fără rețea, apoi cu acces restabilit."""
from android_event_identity_profiles import BASE, _swipe
from android_generation_profiles import tap
from android_profiles import _layout as ui, profile
from android_proposal_profiles import PAGE as REVIEW
from android_recovery_network import disconnected, retry_result, RETRY_INFO
import android_recovery_profiles as page


def retry():
    nodes = ui.snapshot()
    button = ui.find(nodes, "Button", page.RETRY)
    rect = ui.bounds(ui.find(nodes, "ScrollView"))
    ui.require(ui.reachable(button, rect), "M042 — reîncercarea nu se poate apăsa integral.")
    tap(button)


def feedback(c, nodes):
    expected = {"Sarbato": "ImageView", page.PAGE: "TextView", RETRY_INFO: "TextView",
                page._identity(c): "TextView", **page.CONTROLS}
    seen = set()
    for index in range(4):
        scroll, = [n.attrib for n in nodes if n.get("class") == "android.widget.ScrollView"]
        rect = left, top, right, bottom = ui.bounds(scroll)
        ui.require(0 <= left < right <= 640 and 0 <= top < bottom <= 1136, "M042 — limite incorecte.")
        image = c.target / f"M042-compact-retry-{index:02d}.png"
        ui.capture(image, 640, 1136)
        boxes = {}
        for n in nodes:
            label = " ".join((n.get("content-desc") or n.get("text") or "").split())
            interactive = n.get("clickable") == "true"
            if not label and not interactive:
                continue
            ui.require(label in expected and n.get("class") == "android.widget." + expected[label]
                       and interactive == (label in page.CONTROLS), "M042 — text sau rol neașteptat.")
            if not c.login.roles.inside(n.attrib, rect):
                continue
            box = x, y, r, b = ui.bounds(n.attrib)
            if interactive:
                ui.require(n.get("focusable") == "true" and ui.reachable(n.attrib, rect),
                           "M042 — comandă inaccesibilă sau sub 48 dp.")
            ui.require(label not in boxes and all(r <= l0 or b <= t0 or x >= r0 or y >= b0
                       for l0, t0, r0, b0 in boxes.values()), "M042 — elemente suprapuse sau duplicate.")
            boxes[label] = box
        seen.update(boxes)
        c.note("M042-compact-feedback", image=image.name, rect=rect, message=boxes.get(RETRY_INFO),
               controls={key: boxes[key] for key in page.CONTROLS if key in boxes},
               remaining=bottom - boxes[page.HOME][3] if page.HOME in boxes else None)
        if index == 0:
            ui.require({page.BACK, page.PAGE, RETRY_INFO, page.RETRY} <= boxes.keys(),
                       "M042 — mesaj sau comandă de reîncercare tăiată după eroare.")
            page.check_gesture_area(c, image, bottom)
        if seen == expected.keys():
            return
        _swipe(scroll)
        nodes = c.rotation.snapshot()
    raise AssertionError("M042 — comenzile secundare nu sunt accesibile după reîncercare.")


def proposal(c, recovery):
    # La 150% ultimele bife pot fi sub limita paginii. Păstrăm doar rândurile vizibile integral.
    nodes = c.screen(REVIEW)
    summary = f"Sarcini selectate · {len(recovery.selected)} din {len(recovery.rows)}"
    choices = {}
    total = None
    for index in range(8):
        scroll, = [n.attrib for n in nodes if n.get("class") == "android.widget.ScrollView"]
        rect = ui.bounds(scroll)
        image = c.target / f"M016-compact-return-{index:02d}.png"
        ui.capture(image, 640, 1136)
        for n in nodes:
            if not c.login.roles.inside(n.attrib, rect):
                continue
            if n.get("text") == summary:
                total = n
            if n.get("class") == "android.widget.CheckBox":
                choices[n.get("text")] = n
        if total is not None and len(choices) >= 4:
            recovery.selection([total, *choices.values()], "compact-return")
            return
        _swipe(scroll)
        nodes = c.rotation.snapshot()
    raise AssertionError("M016 — totalul sau primele patru selecții nu au fost regăsite.")


def exercise(c, recovery):
    ui.require(ui.display() == BASE and ui.PROFILES["compact"] == ("640x1136", "320", "1.5", "yes", False),
               "M042 — profil de referință sau profil compact diferit.")
    ui.require(len(recovery.selected) == len(recovery.rows) == 24, "M042 — selecție de control diferită.")
    c.step("M042 · reîncercare fără conexiune la 150%")
    with profile("compact"):
        c.screen(c.TITLE)
        page._proposal_card(c)
        with disconnected(c):
            tap(page._proposal_card(c))
            c.screen(page.PAGE)
            page.check(c, "compact")
            retry()
            feedback(c, retry_result(c))
            recovery.unchanged("compact-offline")
        c.step("M042 · reconectare și revenire la selecția inițială la 150%")
        retry()
        proposal(c, recovery)
        recovery.unchanged("compact-return")
        c.back()
        c.screen(c.TITLE)
    ui.require(ui.display() == BASE, "M042 — profilul de referință nu a fost restabilit.")
    c.screen(c.TITLE)
    c.screen("PLANUL TĂU")
    recovery.unchanged("compact-restored")
    c.note("M042-compact-retry", restored=True, home=True, selected=len(recovery.selected), tasks=0)
