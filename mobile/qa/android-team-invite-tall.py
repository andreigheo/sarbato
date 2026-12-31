#!/usr/bin/env python3
"""M202–M203 · Telefon înalt cu decupaj, text 100%, fără trimiterea invitației."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from android_profiles import profile

spec = spec_from_file_location("invite_profiles", Path(__file__).with_name("android-team-invite-compact.py"))
t = module_from_spec(spec)
spec.loader.exec_module(t)
r, m, c, ui, qa, require = t.r, t.m, t.c, t.ui, t.qa, t.require
TALL = ("720x1560", "320", "1.0", "no", True)
GROUPS = ("Plan", "Participanți", "Buget", "Documente", "Invitații", "Coordonare", "Logistică")
NOTICE = ("Dacă revine în echipă, colegul poate vedea din nou sarcinile private rămase pe numele său, "
          "inclusiv cele încheiate.")


def target(node, viewport, name):
    left, top, right, bottom = viewport
    box = x, y, end, stop = ui.bounds(node)
    c.note("target", name=name, bounds=box, margins=[x-left, y-top, right-end, bottom-stop])
    require(ui.reachable(node, viewport) and node["focusable"] == "true",
            "Comandă sub 48 dp, inactivă, decupată sau fără focus.")
    return box


def page(frame, stage, role=r.ROLE, changed=False):
    invite = frame == "M202"
    title = r.INVITE if invite else r.RIGHTS
    action = t.VERIFY if invite else r.SEND
    expected = ("Înapoi", "Email", "Rol", action) if invite else ("Înapoi", *GROUPS, action)
    nodes = [n.attrib for n in (c.screen(title) if invite else r.rights())]
    reached = {}
    for step in range(5):
        name = f"{frame}-tall-{stage}-{step:02d}"
        t.capture(name, nodes)
        scroll = ui.find(nodes, "ScrollView")
        require(scroll and not any(n.get("resource-id") == "android:id/button1" for n in nodes),
                "Formular sau dialog neașteptat.")
        viewport = left, top, right, bottom = ui.bounds(scroll)
        require(0 <= left < right <= 720 and 0 < top < bottom <= 1512,
                "Formularul intră în decupaj sau sub bara de gesturi.")
        if not step:
            heading = ui.find(nodes, "TextView", title)
            require(c.login.roles.inside(heading, viewport), "Titlu tăiat de decupaj.")
            hx, hy, hr, hb = ui.bounds(heading)
            c.note("header", frame=frame, cutout=top, gestures=1560-bottom,
                   bounds=[hx, hy, hr, hb], offset=(hx+hr-left-right)/2)
            require(abs(hx+hr-left-right) <= 2, "Titlu descentrat.")
            if invite:
                field, = [n for n in nodes if n["class"] == "android.widget.EditText"]
                require(field["text"] == m.COLLEAGUE and any(n["text"] == role for n in nodes),
                        "Adresă sau rol greșit.")
                texts = [n["text"] for n in nodes if n["class"] == "android.widget.TextView"]
                require(all(texts.count(k) == 1 for k in ("Email", "Rol", "Eveniment", "Invită în echipă"))
                        and c.TITLE in texts[texts.index("Eveniment")+1:], "Eveniment sau etichete lipsă.")
            else:
                require(not any(n["class"] == "android.widget.CheckBox" for n in nodes),
                        "Permisiuni vizibile într-un grup închis.")
        visible = {}
        edge = top
        for node in nodes:
            if node["clickable"] != "true" or not c.login.roles.inside(node, viewport):
                continue
            kind = node["class"].split(".")[-1]
            key = {"EditText": "Email", "Spinner": "Rol"}.get(kind, node["content-desc"] or node["text"])
            if key.split(" · ")[0] in GROUPS:
                key = key.split(" · ")[0]
                summary = "Editare" if changed and key == "Plan" else "Doar citire"
                require(node["content-desc"] == f"{key} · {summary} · Extinde" and summary in node["text"],
                        "Grup sau rezumat de acces incorect.")
            require(key in expected and key not in visible, "Comandă în plus sau duplicată.")
            box = target(node, viewport, key)
            require(box[1] >= edge, "Comenzi suprapuse.")
            if key == "Înapoi":
                require(box[2] <= hr and box[2] <= hx and box[1] <= hy < hb <= box[3],
                        "Titlul și săgeata se suprapun sau nu sunt aliniate.")
            else:
                require(abs(box[0]+box[2]-left-right) <= 2, "Margini laterale inegale.")
            edge = box[3]
            visible[key] = box
        reached.update(visible)
        c.note("geometry", image=name + ".png", viewport=viewport, targets=visible, scrolls=step)
        if action in visible:
            require(tuple(reached) == expected, "Ordine incorectă sau comenzi inaccesibile.")
            if not invite:
                notice = ui.find(nodes, "TextView", NOTICE)
                require(c.login.roles.inside(notice, viewport) and ui.bounds(notice)[3] <= visible[action][1],
                        "Avertizarea privind sarcinile private este tăiată sau acoperită.")
            c.note("footer", frame=frame, variant=stage, gap=bottom-visible[action][3], firstView=not step)
            return reached, viewport
        c.login.roles.swipe(scroll)
        nodes = ui.snapshot()
    raise AssertionError("Ultima comandă nu este accesibilă.")


def choose_role(box, viewport):
    t.tap(box)
    _, nodes = c.intents.wait_for(m.local, "CheckedTextView", r.ROLE)
    t.capture("M202-tall-choices", nodes)
    options = [n.attrib for n in nodes if n.get("class") == "android.widget.CheckedTextView"]
    require([n["text"] for n in options] == ["Co-organizator", "Organizator de evenimente", r.ROLE, m.ROLE],
            "Lipsește o alegere de rol.")
    edge = viewport[1]
    for option in options:
        box = x, y, end, stop = ui.bounds(option)
        c.note("role-choice", role=option["text"], bounds=box)
        # Native dropdown options inherit the click handler from their list.
        require(option["enabled"] == "true" and viewport[0] <= x < end <= viewport[2]
                and edge <= y < stop <= viewport[3] and min(end-x, stop-y) >= ui.MIN_PX,
                "Rol decupat, suprapus sau sub 48 dp.")
        edge = stop
    t.tap(ui.bounds(options[2]))


def cancel(box, viewport):
    t.tap(box)
    nodes = c.screen("Anulează", "Button")
    t.capture("M203-tall-confirm", nodes)
    message, = [n.attrib for n in nodes if n.get("resource-id") == "android:id/message"]
    require(message["text"].splitlines() == [m.COLLEAGUE, r.ROLE + " · " + c.TITLE, "Permite · " + m.ALLOW]
            and c.login.roles.inside(message, viewport), "Destinatar, rol sau excepție incorectă.")
    buttons = {}
    for key, label in (("button1", r.SEND), ("button2", "Anulează")):
        node, = [n.attrib for n in nodes if n.get("resource-id") == "android:id/" + key]
        require(node["text"].casefold() == label.casefold(), "Acțiune necunoscută în dialog.")
        buttons[key] = target(node, viewport, key)
    x, y, right, bottom = buttons["button1"]
    a, b, end, stop = buttons["button2"]
    require(ui.bounds(message)[3] <= min(y, b) and (right <= a or end <= x or bottom <= b or stop <= y),
            "Rezumat sau comenzi suprapuse.")
    # Never activate the positive action, even when the system stacks the buttons.
    t.tap(buttons["button2"])
    c.screen(r.SEND, "Button")


def exercise(owner, viewer, user, initial, *, race=False):
    require(ui.display() == r.BASE and ui.PROFILES["tall"] == TALL
            and ui.PKG == m.local.PKG and ui.SERIAL == m.local.SERIAL, "Profil inițial diferit.")
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    actor = qa.api._request(owner, base + "/bootstrap")["membership"]
    require(actor["roleTemplate"] == "couple_owner" and qa.api._request(viewer, "/me")["user"]["id"] == user
            and {"team.read", "team.invite", "task.write"} <= set(actor["capabilities"]), "Cont sau acces diferit.")

    def unchanged():
        data = qa.api._request(owner, base + "/members")
        only, = data["members"]
        require(only["id"] == actor["id"] and only["role"] == "couple_owner" and not data["invitations"]
                and not qa.api._request(viewer, "/workspaces") and qa.inbox(m.COLLEAGUE) == initial,
                "Invitație, mesaj sau acces neașteptat.")
        c.note("readback", ownerOnly=True, invitations=0, messages=0)

    unchanged()
    c.sign_in(c.TITLE)
    m.open_team()
    m.press(r.INVITE)
    c.screen(r.INVITE)
    c.fill("Email", m.COLLEAGUE)
    m.selected_role()
    before = m.rotation.activity()
    with profile("tall"):
        c.step("M202 · antet, adresă, selector și margini sub decupaj")
        form, viewport = page("M202", "viewer", role=m.ROLE)
        current = m.rotation.activity()
        require(before[0] == current[0] and before[1] != current[1], "Profil nerecreat în același proces.")
        choose_role(form["Rol"], viewport)
        selected, _ = page("M202", "family")
        t.tap(selected[t.VERIFY])
        c.step("M203 · cele șapte grupe, avertizare și acces la sarcini")
        page("M203", "initial")
        # Locate Plan again after any scrolling needed to reach the footer.
        for _ in range(5):
            nodes = ui.snapshot()
            scroll = ui.find(nodes, "ScrollView")
            header = ui.find(nodes, "Button", "Plan · Doar citire · Extinde")
            if c.login.roles.inside(header, ui.bounds(scroll)):
                break
            c.login.roles.swipe(scroll, toward_top=True)
        else:
            raise AssertionError("Grupul Plan nu mai este accesibil.")
        t.tap(target(header, viewport, "Plan"))
        t.tap(t.reach("CheckBox", m.ALLOW, "M203-tall-allow", checked=False))
        t.reach("CheckBox", m.ALLOW, "M203-tall-checked", checked=True, picture=True)
        t.tap(t.reach("Button", "Plan · Editare · Restrânge", "M203-tall-collapse"))
        actions, safe = page("M203", "changed", changed=True)
        require(safe == viewport, "Zona sigură diferă între invitație și permisiuni.")
        c.step("M203 · verificare rezumat și anulare fără trimitere")
        cancel(actions[r.SEND], safe)
        unchanged()
        c.back()
        restored, _ = page("M202", "returned")
        require(restored == selected and m.rotation.activity() == current,
                "Comenzile s-au mutat sau activitatea s-a schimbat după anulare.")
    require(ui.display() == r.BASE, "Profilul inițial nu a revenit.")
    r.form()
    c.back()
    c.screen("Membri")
    c.back()
    c.screen("Mai mult")
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    m.login.welcome()
    m.login.qa.no_saved_session()
    unchanged()
    c.note("verified", profile=TALL, cancelled=True, restored=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-invite-tall.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    m.exercise = exercise
    try:
        m.run()
        print("PASS M202–M203 · telefon înalt, decupaj, ținte, margini și anulare fără invitație.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M202–M203", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
