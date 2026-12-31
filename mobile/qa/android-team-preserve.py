#!/usr/bin/env python3
"""M203 · Preserve a viewer's budget.write exception through rotation and a role change."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
from android_profiles import _layout as ui
from android_resume_inflight import _turn

spec = spec_from_file_location("team_fixture", Path(__file__).with_name("android-team-loss.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
m, c, qa, rotation, require = fixture.m, fixture.c, fixture.qa, fixture.rotation, fixture.require
BASE = ("500x1057", "200", "1.0", "no", False)
FAMILY = "Colaborator din familie"
ROLE = "family_collaborator"
EDIT = "Editezi bugetul"
SAVE = "Salvează drepturile"
GROUP = "Buget · Editare · "
READ = {"budget.read", "expense.read", "payment.read"}
WRITE = "budget.write"


def check_rights(role, expanded, *, full=False):
    nodes = c.screen("Permisiuni")
    require({m.COLLEAGUE, role + " · " + c.TITLE} <= {n.get("text") for n in nodes},
            "Alt destinatar, rol sau eveniment.")
    if not expanded:
        m.group("Buget", "Editare")
    # Read disabled checkboxes directly. Tapping them or reopening the group
    # after rotation would hide a lost selection or expansion state.
    expected = {m.KEEP: True, "Vezi bugetul": True, EDIT: True}
    if full:
        expected.update({"Vezi cheltuielile": True, "Editezi cheltuielile": False,
                         "Vezi plățile": True, "Înregistrezi plăți": False,
                         "Confirmi, contești sau anulezi plăți și înregistrezi rambursări": False,
                         "Exporți bugetul și scadențele": False})
    seen = set()
    for _ in range(7):
        nodes = rotation.snapshot()
        scroll = ui.find([n.attrib for n in nodes], "ScrollView")
        require(scroll, "Formular de drepturi absent.")
        left, top, right, bottom = ui.bounds(scroll)
        for node in nodes:
            description = node.get("content-desc", "")
            if description.startswith("Buget · "):
                require(description == GROUP + "Restrânge", "Rezumat sau grup Buget pierdut.")
                seen.add("Buget")
            label = node.get("text")
            require(label not in ("Anulezi plăți", "Exporți plățile"),
                    "Este afișat un drept separat fără operație distinctă.")
            if label not in expected:
                continue
            x, y, r, b = ui.bounds(node.attrib)
            if not (left <= x < r <= right and top <= y < b <= bottom and b-y >= 60):
                continue
            require(node.get("checkable") == "true" and node.get("checked") == str(expected[label]).lower()
                    and node.get("enabled") == str(label == m.KEEP).lower(),
                    "Drept de buget afișat greșit sau modificabil cu păstrarea excepțiilor.")
            seen.add(label)
        if seen == {"Buget", *expected}:
            c.note("budget-rights", role=role, preserve=True, verified=len(expected)-1, expanded=True)
            return nodes
        require(scroll.get("scrollable") == "true", "Drepturile de buget lipsesc.")
        x = str(right - 18)
        ui.shell("input", "swipe", x, str(bottom - 78), x, str(top + (bottom-top)//3), "550")
        c.sleep(.45)
    raise AssertionError("Grupul Buget sau editarea nu se văd integral.")


def rotate():
    require(ui.display() == BASE and ui.SERIAL == m.local.SERIAL and ui.PKG == m.local.PKG, "Profil incorect.")
    original = rotation.activity()
    try:
        landscape = _turn(c, original, "1057x500")
        nodes = check_rights(FAMILY, True)
        require(not any(marker in n.get(key, "").replace(m.COLLEAGUE, "")
                        for n in nodes for key in ("text", "content-desc", "hint")
                        for marker in ("@", "token=", "://")), "Date neașteptate în peisaj.")
        ui.capture(c.target / "M203-preserve-landscape.png", 1057, 500)
        require(rotation.activity() == landscape, "Recreare suplimentară în peisaj.")
        portrait = _turn(c, landscape, BASE[0])
    finally:
        if ui.display()[0] != BASE[0]:
            ui.shell("wm", "size", BASE[0])
            c.sleep(2)
        require(ui.display() == BASE, "Profilul inițial nu a revenit.")
    check_rights(FAMILY, True)
    require(rotation.activity() == portrait, "Recreare suplimentară în portret.")
    m.capture("M203-preserve-restored")


def verify(owner, colleague, user, initial, base):
    c.step("M203 · vizualizator cu acces suplimentar la editarea bugetului")
    viewer, messages = fixture.invite(owner, base, (colleague, user, initial), m.COLLEAGUE, "viewer")
    membership = str(UUID(viewer["id"]))
    standard = set(viewer["capabilities"])
    require(READ <= standard and not standard.intersection({WRITE, "expense.write", "payment.write", "team.read"}),
            "Rolul de vizualizator nu are drepturile standard așteptate.")
    version = fixture.check_member(qa.api._request(owner, base + "/members"), user, m.COLLEAGUE, "viewer", viewer)
    prepared = qa.api._request(owner, base + "/members/" + membership, method="PATCH", csrf=qa.workspace.csrf(owner),
                               body={"version": version, "capabilityOverrides": [{"capability": WRITE, "effect": "allow"}]})
    require(prepared["id"] == membership and prepared["version"] == version + 1
            and set(prepared["capabilities"]) == standard | {WRITE}, "Excepția de editare nu a fost acordată.")

    def effective(changed=False):
        data = qa.api._request(owner, base + "/members")
        role = ROLE if changed else "viewer"
        scoped = qa.api._request(colleague, base + "/bootstrap")
        member = scoped["membership"]
        actual = set(member["capabilities"])
        revision = fixture.check_member(data, user, m.COLLEAGUE, role, member)
        require(len(data["members"]) == 2 and not data["invitations"] and member["id"] == membership
                and scoped["subscription"]["plan"] == "FREE" and scoped["workspace"]["id"] == base.split("/")[-1]
                and revision == prepared["version"] + int(changed)
                and READ | {WRITE} <= actual and ("team.read" in actual) == changed
                and not actual.intersection({"expense.write", "payment.write", "payment.confirm", "payment.reverse",
                                             "payment.export", "budget.export", "team.update_role", "team.remove"})
                and qa.inbox(m.COLLEAGUE) == messages, "Rol, drepturi, versiune sau invitație neașteptată.")
        budget = qa.api._request(colleague, base + "/budget")
        require(budget == qa.api._request(owner, base + "/budget") and budget["plan"] is None,
                "Acces diferit la registru sau buget creat în timpul schimbării rolului.")
        c.note("effective", role=role, version=revision, plan="FREE", budgetWrite=True, budgetEmpty=True)
        return actual

    before = effective()
    require(before == standard | {WRITE}, "Alte excepții inițiale.")
    c.sign_in(c.TITLE)
    m.open_team()
    m.open_member()
    m.selected_role()
    m.press("Verifică accesul")
    check_rights(m.ROLE, False)
    m.capture("M203-preserve-viewer")
    c.back()
    c.screen("Drepturi în echipă")
    m.selected_role()
    c.step("M203 · schimbarea rolului cu păstrarea excepțiilor, rotire și revenire")
    selector, = [n for n in rotation.snapshot() if n.get("class") == "android.widget.Spinner"]
    rotation.tap(selector)
    option, _ = c.intents.wait_for(m.local, "CheckedTextView", FAMILY)
    rotation.tap(option)
    c.screen("Drepturi în echipă")
    m.selected_role(FAMILY)
    m.press("Verifică accesul")
    check_rights(FAMILY, False)
    m.capture("M203-preserve-before")
    rotate()
    require(effective() == before, "Rotirea a schimbat drepturile înainte de confirmare.")

    def confirm():
        c.click(SAVE)
        nodes = c.screen("Anulează", "Button")
        require(any(n.get("resource-id") == "android:id/message" and
                    {m.COLLEAGUE, FAMILY + " · " + c.TITLE, "Se păstrează excepțiile existente."}
                    <= set(n.get("text", "").splitlines()) and not any(
                        line.startswith(("Permite · ", "Retrage · ")) for line in n.get("text", "").splitlines())
                    for n in nodes), "Rezumatul nu corespunde păstrării excepțiilor.")

    c.step("M203 · anulare înainte de schimbarea rolului")
    confirm()
    m.capture("M203-preserve-confirm")
    c.dialog_button("Anulează")
    require(effective() == before, "Anularea a schimbat rolul sau drepturile.")
    c.step("M203 · salvare și recitire în ambele conturi")
    confirm()
    c.dialog_button(SAVE)
    c.screen("Echipă")
    c.screen(FAMILY)
    saved = effective(True)
    m.open_team(restart=True)
    rotation.tap(m.row_for(FAMILY, "family"))
    c.screen("Drepturi în echipă")
    m.selected_role(FAMILY)
    m.press("Verifică accesul")
    check_rights(FAMILY, False, full=True)
    m.capture("M203-preserve-saved")
    require(effective(True) == saved, "Drepturi diferite la repornire.")
    for heading in ("Drepturi în echipă", "Echipă", "Mai mult"):
        c.back()
        c.screen(heading)
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    m.login.welcome()
    m.login.qa.no_saved_session()


def exercise(owner, viewer, user, initial, *, race=False):
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    scoped = qa.api._request(owner, base + "/bootstrap")
    actor = scoped["membership"]
    require(scoped["subscription"]["plan"] == "FREE" and actor["roleTemplate"] == "couple_owner"
            and {"team.read", "team.invite", "team.update_role", "team.remove", "budget.read", WRITE}
            <= set(actor["capabilities"]), "Plan sau acces proprietar incompatibil.")
    try:
        verify(owner, viewer, user, initial, base)
    finally:
        # Remove only this run's invitation or synthetic colleague, also on an interrupted rotation.
        data = qa.api._request(owner, base + "/members")
        for row in data["invitations"]:
            if row["email"] == m.COLLEAGUE and row["role"] == "viewer" and row["status"] == "pending":
                qa.api._request(owner, base + "/team-invitations/" + str(UUID(row["id"])),
                                method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
        for row in data["members"]:
            if row["userId"] == user and row["email"] == m.COLLEAGUE and row["role"] in ("viewer", ROLE):
                qa.api._request(owner, base + "/members/" + str(UUID(row["id"])),
                                method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
        end = qa.api._request(owner, base + "/members")
        only, = end["members"]
        require(only["id"] == actor["id"] and not end["invitations"] and not qa.api._request(viewer, "/workspaces"),
                "Acces rămas după curățarea echipei.")
        m.forbidden(viewer, base + "/budget")
        c.note("fixture-cleanup", ownerOnly=True, budgetAccess=403)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-preserve.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    m.exercise = exercise
    try:
        m.run()
        print("PASS M203 · editarea bugetului păstrată la rotire, schimbare de rol și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M203", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
