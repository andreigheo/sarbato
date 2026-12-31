"""M021: a synthetic vendor removes its viewer while the organizer is away."""
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID
import json


def check(vendor, owner, viewer, user_id, org_id, workspace):
    c, qa, require = vendor.c, vendor.qa, vendor.require
    rotation, local, login = vendor.rotation, vendor.local, vendor.login
    c.step("M021 · pierderea rolului de furnizor în fundal")
    vendor.verify_contexts(owner, viewer, user_id, org_id, workspace)
    base = vendor.BASE + "/" + str(UUID(org_id))
    members = qa.api._request(owner, base + "/members")["items"]
    member, = [m for m in members if m["userId"] == user_id]
    require(member["role"] == "vendor_viewer" and member["status"] == "ACTIVE"
            and qa.api._request(viewer, "/me")["user"]["email"] == local.EMAIL
            and qa.api._request(owner, "/me")["user"]["id"] != user_id,
            "Rol de vizualizator sintetic neconfirmat.")
    c.screen("Unde vrei să intri?")
    c.controls("Cont de furnizor")
    identity = rotation.activity()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 15
    while monotonic() < deadline:
        dump = local.shell("dumpsys", "activity", login.roles.ENTRY)
        if b"Local Activity " + identity[1] + b" State:" in dump and b"mStopped=true" in dump:
            break
        sleep(.3)
    else:
        raise rotation.Failure("Pagina rolurilor nu s-a oprit.")
    request = Request(qa.api._BASE + base + "/members/" + str(UUID(member["id"])), method="DELETE",
                      headers={"X-CSRF-Token": qa.workspace.csrf(owner), "If-Match": str(member["version"])})
    with owner.open(request, timeout=14) as response:
        row = json.load(response)["data"]
        require(response.status == 200 and row["status"] == "REMOVED" and row["id"] == member["id"]
                and row["version"] == member["version"] + 1, "Rolul de test nu a fost retras.")
    vendor.no_vendor(viewer)
    c.note("vendor-removed", status=200, viewer=True)
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH),
            "Revenirea nu a reușit.")
    c.screen("Evenimentele mele")
    c.controls(c.TITLE)
    require(rotation.activity() == identity, "Instanța nu a fost păstrată.")
    def visible_event_only():
        texts = {node.get("text") for node in rotation.snapshot()}
        require({c.TITLE, "Proprietar", "Evenimentele mele"} <= texts and
                not texts.intersection({vendor.ORGANIZATION, "Cont de furnizor", "Unde vrei să intri?"}),
                "Eveniment indisponibil sau rol retras încă vizibil.")
        event, = qa.api._request(viewer, "/workspaces")
        require(event["id"] == workspace and event["role"] == "couple_owner"
                and "workspace.read" in event["capabilities"], "Accesul la eveniment s-a schimbat.")
    visible_event_only()
    c.capture("M021-role-removed")
    c.click("Spațiile mele")
    c.screen("Unde vrei să intri?")
    require(not {vendor.ORGANIZATION, "Cont de furnizor"}.intersection(
        n.get("text") for n in rotation.snapshot()), "Rol retras în alegerea spațiilor.")
    c.capture("M021-spaces-after-removal")
    c.back()
    c.screen("Evenimentele mele")
    login.stop_localqa()
    c.launch()
    rotation.tap(login.welcome())
    c.screen("Evenimentele mele")
    c.controls(c.TITLE)
    visible_event_only()
    vendor.no_vendor(viewer)
    c.capture("M021-after-removal-restart")
    c.note("revocation-verified", after_restart=True, event_owner=True, vendor=False)
    vendor.logout()
