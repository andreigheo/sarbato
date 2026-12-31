#!/usr/bin/env python3
"""Exercise the Android team invitation with two synthetic accounts and local Mailpit."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
import hashlib
import os
import re
import secrets
import signal
import sys
import traceback

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


studio = load("android-studio-flow")
share = load("android-verification-link")
c = studio.c
qa, local, rotation, login, require = c.qa, c.local, c.rotation, c.login, c.require
c.TITLE = "Echipa" + secrets.token_hex(4)


def invitation(owner, initial, workspace):
    path = "/workspaces/" + str(UUID(workspace)) + "/team-invitations"
    data = qa.api._request(owner, path, method="POST", expected=201, csrf=qa.workspace.csrf(owner),
                           body={"email": local.EMAIL, "roleTemplate": "viewer"})
    require(data["workspaceId"] == workspace and data["email"] == local.EMAIL
            and data["role"] == "viewer" and data["status"] == "pending", "Invitația e diferită.")
    subject = "Invitație în " + c.TITLE
    current = qa.actions.wait_delivery(initial, subject)
    mail = qa.message(local.EMAIL, (current.keys() - initial.keys()).pop(), subject)
    links = re.findall(r"(?<!\S)http://127\.0\.0\.1:3000/invitation\?token=[A-Za-z0-9_-]{43}(?=\s|$)", mail)
    require(len(links) == 1, "Linkul sintetic local este absent sau ambiguu.")
    return links[0]


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS, "Profil localQa incorect.")
    apk = Path("mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk")
    package = local.shell("pm", "path", local.PKG).strip().removeprefix(b"package:")
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    require(package.endswith(b"/base.apk") and local.shell("sha256sum", package.decode()).split()[0] == digest.encode(),
            "APK instalat diferit.")
    print("Echipă localQa SHA-256", digest, flush=True)
    c.target.mkdir(parents=True, exist_ok=False)
    with qa.private_api(journey=True):
        rotation.preflight()
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account("owner" + secrets.token_hex(12) + "@qa.test", "Test9" + secrets.token_hex(16)) as (owner, _, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (viewer, _, initial), rotation.reverse(port):
            try:
                c.step("M024 · deschidere și formular gol")
                c.launch()
                login.welcome()
                c.click(login.WELCOME)
                c.screen("Ai o invitație?")
                c.capture("M024")
                c.click("Deschide invitația")
                c.screen("Ai o invitație?")
                login.stop_localqa()
                c.step("M026 · invitație Mailpit a colaboratorului")
                c.sign_in()
                workspace = studio.create_workspace(owner, event_date="2027-09-12")
                share.private_share(invitation(owner, initial, workspace))
                c.screen("Invitație în echipă")
                c.click("Verifică invitația")
                c.inspect_text(c.TITLE, "Vizualizator", "12 septembrie 2027", local.EMAIL)
                c.controls("Schimbă contul")
                require(not any("token=" in n.get("text","") for n in local.snapshot()), "Link vizibil.")
                c.capture("M026")
                require(qa.api._request(viewer, "/workspaces") == [], "Acces înaintea acceptării.")
                c.click("Acceptă invitația")
                c.dialog_button("Anulează")
                require(qa.api._request(viewer, "/workspaces") == [], "Acceptare aplicată după anulare.")
                c.click("Acceptă invitația")
                c.dialog_button("Acceptă")
                c.inspect_text("PLANUL TĂU")
                items = qa.api._request(viewer, "/workspaces")
                require(len(items) == 1 and items[0]["id"] == workspace and items[0]["role"] == "viewer"
                        and "task.write" not in items[0]["capabilities"], "Rol sau eveniment greșit.")
                c.step("M040 · retragerea accesului în fundal")
                member_path = "/workspaces/" + str(UUID(workspace)) + "/members"
                guest_id = qa.api._request(viewer, "/me")["user"]["id"]
                member, = (m for m in qa.api._request(owner, member_path)["members"]
                           if m["userId"] == guest_id and m["status"] == "active" and m["role"] == "viewer")
                local.shell("input","keyevent","KEYCODE_HOME")
                c.sleep(2)
                qa.api._request(owner,member_path + "/" + str(UUID(member["id"])),method="DELETE",
                                expected=204,csrf=qa.workspace.csrf(owner))
                require(not qa.api._request(viewer,"/workspaces"),"Acces rămas după retragere.")
                local.shell("am","start","-W","-a","android.intent.action.MAIN","-c","android.intent.category.LAUNCHER",
                            "-f","0x10200000","-n",local.PKG + "/ro.sarbato.mobile.LaunchActivity")
                c.screen("Acces restricționat")
                c.controls("Schimbă contul")
                c.sleep(3)
                require(not any(c.TITLE in n.get("text","") or c.TITLE in n.get("content-desc","")
                            for n in local.snapshot()),"Date ale evenimentului rămase pe ecran.")
                c.capture("M040")
                c.click("Schimbă contul")
                for _ in range(25):
                    if not login.persistence.preference():
                        break
                    c.sleep(.2)
                login.qa.no_saved_session()
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    print("Curățarea localQa după întrerupere nu a fost confirmată.",flush=True)
                raise
            finally:
                login.stop_localqa()
    print("PASS M024, M026, M040 · anulare, acceptare explicită, rol, recitire și retragere.", flush=True)


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
    except (Exception, SystemExit) as exc:
        frames = [str(x.lineno) for x in traceback.extract_tb(exc.__traceback__) if x.filename == __file__]
        print("FAIL echipă", c.stage, type(exc).__name__, "→".join(frames), flush=True)
        sys.exit(1)
