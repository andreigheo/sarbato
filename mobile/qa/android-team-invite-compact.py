#!/usr/bin/env python3
"""M202–M203 · Invitație nesalvată pe telefon compact, text 200%, ambele orientări."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("team_rotation", Path(__file__).with_name("android-team-rotate.py"))
r = module_from_spec(spec)
spec.loader.exec_module(r)
m, c, ui, qa, require = r.m, r.c, r.ui, r.qa, r.require
LANDSCAPE = ui.PROFILES["landscape"]
PORTRAIT = (ui.PROFILES["compact"][0], *LANDSCAPE[1:])
VERIFY = "Verifică accesul"
PAYMENT = "Confirmi, contești sau anulezi plăți și înregistrezi rambursări"
LAST = "Vezi cazarea"


def capture(name, nodes):
    require(nodes and not any(marker in n.get(key, "").replace(m.COLLEAGUE, "")
                              for n in nodes for key in ("text", "content-desc", "hint")
                              for marker in ("@", "token=", "://")), "Date neașteptate în captură.")
    size = ui.display()[0]
    ui.capture(c.target / (name + ".png"), *map(int, size.split("x")))
    c.note("capture", frame=name, size=size)


def tap(box):
    x, y, right, bottom = box
    ui.shell("input", "tap", str((x + right) // 2), str((y + bottom) // 2))
    c.sleep(.35)


def reach(kind, label, name, *, checked=None, role=None, picture=False):
    # Never use the 500 px tap helper outside its reference profile. A clipped
    # accessibility rectangle at the scroll boundary is not a full target.
    for step in range(16):
        nodes = ui.snapshot()
        scroll = ui.find(nodes, "ScrollView")
        require(scroll and not any(n.get("resource-id") == "android:id/button1" for n in nodes),
                "Formular indisponibil sau confirmare încă deschisă.")
        viewport = ui.bounds(scroll)
        node = ui.find(nodes, kind, label)
        if c.login.roles.inside(node, viewport):
            box = ui.bounds(node)
            c.note("target", name=name, viewport=viewport, bounds=box, scrolls=step)
            if picture:
                capture(name, nodes)
            require(ui.reachable(node, viewport) and node["focusable"] == "true",
                    "Comandă sub 48 dp, fără focus sau inactivă.")
            if role:
                require(any(n.get("text") == role and c.login.roles.inside(n, viewport) for n in nodes),
                        "Rolul din selector s-a schimbat.")
            if checked is not None:
                require(node["checkable"] == "true" and node["checked"] == str(checked).lower(),
                        "Stare incorectă a permisiunii.")
            return box
        if scroll.get("scrollable") != "true":
            break
        c.login.roles.swipe(scroll)
    capture(name + "-missing", nodes)
    raise AssertionError("Comandă inaccesibilă după derulare.")


def form(phase, choose=False):
    nodes = c.screen(r.INVITE)
    require(any(n.get("text") == c.TITLE for n in nodes), "Alt eveniment pe invitație.")
    reach("EditText", m.COLLEAGUE, "M202-" + phase + "-email", picture=True)
    selector = reach("Spinner", None, "M202-" + phase + "-role", role=m.ROLE if choose else r.ROLE,
                     picture=not choose)
    if choose:
        tap(selector)
        option, choices = c.intents.wait_for(m.local, "CheckedTextView", r.ROLE)
        box = x, y, right, bottom = ui.bounds(option.attrib)
        require(0 <= x < right <= 640 and 0 <= y < bottom <= 1136 and min(right - x, bottom - y) >= 96,
                "Rolul nu se poate selecta integral la 200%.")
        capture("M202-compact-choices", choices)
        tap(box)
        reach("Spinner", None, "M202-compact-selected", role=r.ROLE, picture=True)
    return reach("Button", VERIFY, "M202-" + phase + "-verify", picture=True)


def permissions(phase, edit):
    r.rights()
    for group in ("Plan", "Participanți", "Buget", "Documente", "Invitații", "Coordonare", "Logistică"):
        expanded = not edit and group in ("Buget", "Logistică")
        summary = "Acces personalizat" if expanded and group == "Buget" else "Doar citire"
        label = f"{group} · {summary} · " + ("Restrânge" if expanded else "Extinde")
        name = f"M203-{phase}-{group}"
        header = reach("Button", label, name, picture=group in ("Buget", "Logistică"))
        if group not in ("Buget", "Logistică"):
            continue
        if edit:
            tap(header)
        permission = PAYMENT if group == "Buget" else LAST
        default = group == "Logistică"
        box = reach("CheckBox", permission, name + "-right", checked=default if edit else not default,
                    picture=not edit)
        if edit:
            tap(box)
            reach("CheckBox", permission, name + "-changed", checked=not default, picture=True)
    return reach("Button", r.SEND, "M203-" + phase + "-review", picture=True)


def cancel_review(box):
    # The form action only opens the summary. Never tap the positive dialog button.
    tap(box)
    nodes = c.screen("Anulează", "Button")
    capture("M203-landscape-confirm", nodes)
    expected = [m.COLLEAGUE, r.ROLE + " · " + c.TITLE, "Permite · " + PAYMENT, "Retrage · " + LAST]
    require(any(n.get("text", "").splitlines() == expected for n in nodes),
            "Rezumatul nu corespunde destinatarului, rolului sau celor două excepții.")
    buttons = {}
    for key, label in (("button1", r.SEND), ("button2", "Anulează")):
        button, = [n for n in nodes if n.get("resource-id") == "android:id/" + key]
        c.note("dialog-target", control=key, bounds=ui.bounds(button.attrib))
        require(button.get("text", "").casefold() == label.casefold()
                and ui.reachable(button.attrib, (0, 0, 1136, 592)), "Confirmare sau anulare inaccesibilă.")
        buttons[key] = ui.bounds(button.attrib)
    x, y, right, bottom = buttons["button1"]
    a, b, end, stop = buttons["button2"]
    require(right <= a or end <= x or bottom <= b or stop <= y, "Butoanele confirmării se suprapun.")
    c.note("confirmation", bounds=buttons, overrides=2)
    scrolls = [n for n in nodes if n.get("class") == "android.widget.ScrollView"
               and n.get("scrollable") == "true"
               and any(child.get("resource-id") == "android:id/message" for child in n.iter("node"))]
    if scrolls:
        scroll, = scrolls
        left, top, last, edge = ui.bounds(scroll.attrib)
        require(0 <= left < last <= 1136 and 0 <= top < edge <= min(y, b) and edge-top >= 96,
                "Nu există spațiu sigur de derulare a rezumatului.")
        mid = str((left+last)//2)
        ui.shell("input", "swipe", mid, str(edge-16), mid, str(top+16), "180")
        c.sleep(1.2)
        nodes = c.screen("Anulează", "Button")
        capture("M203-landscape-confirm-end", nodes)
        for key in buttons:
            same, = [n for n in nodes if n.get("resource-id") == "android:id/" + key]
            require(ui.bounds(same.attrib) == buttons[key], "Poziția comenzilor s-a schimbat la derulare.")
        c.note("summary-scroll", viewport=[left, top, last, edge], fixedActions=True)
    tap(buttons["button2"])
    c.screen(r.SEND, "Button")
    c.back()


def exercise(owner, viewer, user, initial, *, race=False):
    require(ui.display() == r.BASE and ui.SERIAL == m.local.SERIAL and ui.PKG == m.local.PKG
            and PORTRAIT == ("640x1136", "320", "2.0", "yes", False) and LANDSCAPE[0] == "1136x640",
            "Profil localQa diferit.")
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    actor = qa.api._request(owner, base + "/bootstrap")["membership"]
    require(actor["roleTemplate"] == "couple_owner" and qa.api._request(viewer, "/me")["user"]["id"] == user
            and {"team.read", "team.invite", "payment.confirm", "accommodation.read"} <= set(actor["capabilities"]),
            "Drepturi sau cont sintetic incorect.")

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
    original = m.rotation.activity()
    try:
        c.step("M202 · destinatar, rol lung și acces la 200% în portret")
        ui.configure(PORTRAIT)
        verify = form("compact", choose=True)
        portrait = m.rotation.activity()
        require(portrait[0] == original[0] and portrait[1] != original[1], "Profil nerecreat în același proces.")
        tap(verify)
        c.step("M203 · drept lung și ultima opțiune din Logistică")
        permissions("compact", edit=True)
        unchanged()
        c.step("M203 · ambele grupuri și excepții după rotire la 200%")
        ui.shell("wm", "size", LANDSCAPE[0])
        c.screen(r.RIGHTS)
        landscape = m.rotation.activity()
        require(ui.display() == LANDSCAPE and landscape[0] == portrait[0] and landscape[1] != portrait[1],
                "Rotire nereușită sau proces schimbat.")
        cancel_review(permissions("landscape", edit=False))
        c.step("M202 · revenire după anulare, rol și adresă păstrate în peisaj")
        form("landscape")
        require(m.rotation.activity() == landscape, "Recreare neașteptată după anulare.")
        unchanged()
    finally:
        ui.configure(r.BASE)
    r.form()
    require(m.rotation.activity()[0] == original[0], "Proces schimbat la restaurare.")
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
    c.note("verified", fontScale=2, restored=True, cancelled=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-invite-compact.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    m.exercise = exercise
    try:
        m.run()
        print("PASS M202–M203 · text 200%, ambele orientări, două excepții și anulare fără invitație.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M202–M203", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
