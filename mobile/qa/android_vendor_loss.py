"""M028 · verify membership after losing one committed response in the private test API."""
from uuid import UUID
from android_team_checks import missing_response


def check(v, verb, owner, address, viewer, user_id, initial):
    c, port, require = v.c, v.rotation.API[1], v.require
    accept = verb == "accept"
    c.step("M028 · decizie " + verb)
    with v.rotation.reverse(port):
        org = v.create(owner, v.BASE, {"displayName": v.ORGANIZATION, "legalName": v.ORGANIZATION,
                                     "country": "România", "contactEmail": address})
        org_id = str(UUID(org["id"]))
        require(org["role"] == "vendor_owner" and org["status"] == "ACTIVE", "Organizație incorectă.")
        c.sign_in()
        v.no_vendor(viewer)
        workspace = v.team.studio.create_workspace(viewer)
        invitation, link, messages = v.invite(owner, initial, org_id)
        token = link.partition("?token=")[2]
        v.preview(viewer, org_id, invitation, link, True)
        v.open_invitation(link)
        v.capture("M028", v.ORGANIZATION, v.ROLE_NAME)
        if not accept:
            import android_vendor_profiles
            c.step("M028 · geometria după TalkBack")
            android_vendor_profiles.verify_reader_return(c)
        label = "Acceptă" if accept else "Refuză"
        c.click("Acceptă invitația" if accept else "Refuză")
        c.screen(label + " invitația?")
        if accept:
            c.dialog_button("Anulează")
            v.no_vendor(viewer)
            v.preview(viewer, org_id, invitation, link, True)
            c.click("Acceptă invitația")
            c.screen("Acceptă invitația?")

    def notice(text, name):
        _, nodes = c.intents.wait_for(v.local, "TextView", text, timeout=22)
        require(not any(n.get("text") in (v.ORGANIZATION, v.ROLE_NAME, "Acceptă invitația", "Refuză")
                        for n in nodes), "Decizie sau date expuse înainte de reverificare.")
        v.capture(name, text)

    c.step("M028 · confirmarea nu ajunge la telefon")
    with missing_response(v, token, verb, org_id, vendor=True):
        c.dialog_button(label)
        notice("Nu am putut confirma rezultatul. Verifică accesul sau recitește invitația înainte de a decide din nou.",
               "M028-uncertain")
    with v.rotation.reverse(port):
        c.click("Recitește invitația")
        notice("Nu am putut confirma răspunsul. Invitația nu mai este disponibilă. Verifică accesul în cont.",
               "M028-terminal")
        v.preview(viewer, org_id, invitation, link, False)
        c.click("Verifică accesul în cont")
        for stage in ("access", "restart"):
            if stage == "restart":
                v.login.stop_localqa()
                c.launch()
                v.rotation.tap(v.login.welcome())
            if accept:
                c.screen("Unde vrei să intri?")
                v.verify_contexts(owner, viewer, user_id, org_id, workspace)
                v.capture("M028-" + stage, "Cont de furnizor", c.TITLE)
                c.click("Cont de furnizor")
                c.controls(v.ORGANIZATION)
                v.capture("M028-role-" + stage, v.ORGANIZATION, "Furnizor · Vizualizator")
                c.back()
                c.screen("Unde vrei să intri?")
            else:
                c.controls(c.TITLE)
                v.no_vendor(viewer)
                event, = v.qa.api._request(viewer, "/workspaces")
                require(event["id"] == workspace and event["role"] == "couple_owner"
                        and not any(n.get("text") in ("Cont de furnizor", v.ORGANIZATION)
                                    for n in v.local.snapshot()), "Acces neașteptat.")
                v.capture("M028-" + stage, "Evenimentele mele", c.TITLE)
            c.note("access-verified", after=stage, eventOwner=True, vendorViewer=accept)
        require(v.qa.inbox(v.local.EMAIL) == messages, "Mesaj suplimentar.")
        v.logout()
