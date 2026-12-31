"""M016 · geometry and accessibility of the actual proposal before any application."""
from uuid import UUID
from android_event_identity_profiles import BASE, _swipe
from android_profiles import _layout as ui, profile
from android_generation_profiles import tap

PAGE = "Cu ce începeți?"
BACK, ADD, APPLY, LATER, REJECT = "Înapoi", "Adaugă o sarcină", "Aplică planul", "Decid mai târziu", "Respinge propunerea"


def tasks(parent):
    for row in parent.get("items", []):
        if row["type"] == "task":
            yield row
        yield from tasks(row)


def walk(c, name, config, controls, unchecked):
    c.step("M016 · profil " + name)
    width, height = map(int, config[0].split("x"))
    minimum = round(48 * int(config[1]) / 160)
    c.screen(PAGE)
    seen = set()
    for i in range(24):
        nodes = ui.snapshot()
        scroll, = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
        rect = left, top, right, bottom = ui.bounds(scroll)
        ui.require(0 <= left < right <= width and 0 <= top < bottom <= height and
                   (not config[-1] or top > 0), "Decupaj sau limite incorecte.")
        path = c.target / f"M016-{name}-{i:02d}.png"
        ui.capture(path, width, height)
        boxes = {}
        for n in nodes:
            if n["clickable"] != "true" or not c.login.roles.inside(n, rect):
                continue
            label = n["content-desc"] or n["text"]
            ui.require(label in controls and label not in boxes, "Comandă schimbată sau repetată.")
            role = controls[label]
            ui.require(n["class"] == "android.widget." + role and n["enabled"] == n["focusable"] == "true",
                       "Rol sau focus incorect.")
            if role == "CheckBox":
                ui.require(n["checked"] == str(label != unchecked).lower(), "Selecție pierdută.")
            box = x, y, r, b = ui.bounds(n)
            if min(r-x,b-y) < minimum:
                c.note("small", role=role, box=box, minimum=minimum)
                raise AssertionError("Țintă sub 48 dp.")
            ui.require(all(r <= l0 or b <= t0 or x >= r0 or y >= b0 for l0,t0,r0,b0 in boxes.values()),
                       "Comenzi suprapuse.")
            boxes[label] = box
        seen.update(boxes)
        c.note("geometry", image=path.name, rect=rect, controls=boxes, missing=[k for k in controls if k not in seen])
        if i == 0 and name in ("phone", "tall", "reference"):
            ui.require(APPLY in boxes and LATER in boxes, "Acțiune principală tăiată.")
        if REJECT in boxes:
            ui.require(seen == set(controls), "Listă incompletă.")
            return
        _swipe(scroll)
    raise AssertionError("Lipsește ultima acțiune.")


def exercise(c, qa, owner, base, proposal, mode, rotation):
    ui.require(ui.display() == BASE, "Profil inițial diferit.")
    route = base + "/plan-proposals/" + str(UUID(proposal["id"]))
    saved = qa.api._request(owner, route)
    rows = list(tasks(saved))
    ui.require(len(rows) > 4 and all(t["included"] for t in rows), "Selecție inițială diferită.")
    controls = {BACK: "ImageButton"}
    for row in rows[:4]:
        controls[row["title"]] = "CheckBox"
        controls["Modifică sarcina " + row["title"]] = "ImageButton"
    controls.update(dict.fromkeys((ADD, f"Vezi toate cele {len(rows)} de sarcini", APPLY, LATER, REJECT), "Button"))
    if mode == "reject":
        return reject(c, qa, owner, base, route, saved, rows)
    if mode == "reader":
        import android_proposal_reader
        android_proposal_reader.exercise(c, list(controls), len(rows))
    elif mode == "expiry":
        import android_proposal_expiry
        android_proposal_expiry.exercise(c, qa, owner, next(t["title"] for t in rows[:4] if not t["required"]))
    elif mode == "offline":
        import android_proposal_offline
        android_proposal_offline.exercise(c, rotation, next(t["title"] for t in rows[:4] if not t["required"]))
    elif mode == "keyboard":
        import android_proposal_keyboard
        android_proposal_keyboard.exercise(c, rows)
    else:
        unchecked = next(t["title"] for t in rows[:4] if not t["required"])
        tap(c.controls(unchecked).attrib)
        ui.PROFILES["phone"] = ("1224x2700", "442", "1.0", "no", False)
        for name in (("phone", "tall") if mode == "portrait" else (mode,)):
            with profile(name):
                walk(c, name, ui.PROFILES[name], controls, unchecked)
            c.screen(PAGE)
            ui.require(c.controls(unchecked).get("checked") == "false", "Selecție pierdută la revenire.")
    ui.require(ui.display() == BASE, "Profil nerestaurat.")
    ui.require(qa.api._request(owner, route) == saved and not qa.api._request(owner, base + "/tasks")["items"],
               "Salvare sau aplicare prematură.")
    c.note("verified", unchanged=True, applied=False)
    c.failure_logout()
    c.login.qa.no_saved_session()


def reject(c, qa, owner, base, route, saved, rows):
    c.step("M016 · extindere și revenire")
    c.click(f"Vezi toate cele {len(rows)} de sarcini")
    c.controls(rows[4]["title"])
    c.capture("M016-expanded")
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    c.sleep(2)
    ui.require(b"mStopped=true" in c.local.shell("dumpsys", "activity", c.login.roles.ENTRY),
               "Aplicația nu este în fundal.")
    c.local.shell("am", "start", "-W", *c.login.roles.LAUNCH)
    c.screen(PAGE)
    c.controls(rows[4]["title"])
    c.local.shell("input", "swipe", "486", "900", "486", "135", "140")
    c.sleep(1.3)
    c.controls("Restrânge lista")
    c.capture("M016-expanded-end")
    c.click("Restrânge lista")
    c.step("M016 · anulare")
    c.click(REJECT)
    c.screen("Respingi propunerea?")
    c.capture("M016-reject")
    c.dialog_button("Anulează")
    c.screen(PAGE)
    ui.require(qa.api._request(owner, route) == saved and not qa.api._request(owner, base + "/tasks")["items"],
               "Modificare la anulare.")
    c.step("M016 · respingere explicită")
    c.click(REJECT)
    c.screen("Respingi propunerea?")
    c.dialog_button("Respinge")
    c.screen("PLANUL TĂU")
    c.capture("M016-rejected")
    c.failure_logout()
    c.login.qa.no_saved_session()
    current = qa.api._request(owner, route)
    ui.require(current["status"] == "rejected" and current["id"] == saved["id"]
               and current["version"] == saved["version"] + 1 and not qa.api._request(owner, base + "/tasks")["items"],
               "Respingere inconsistentă.")
    c.note("verified", expanded=True, cancelled=True, rejected=True, applied=False)
