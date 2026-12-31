"""M040 · private event revocation, keeping independent access to another conference."""
from contextlib import ExitStack
from uuid import UUID
from time import sleep


def check(t, mode, owner, viewer, viewer_id, initial):
    c, qa, require = t.c, t.qa, t.require
    c.step("M040 · conferință privată cu acces de vizualizare")
    with ExitStack() as channel:
        channel.enter_context(t.rotation.reverse(t.rotation.API[1]))
        protected = c.TITLE
        workspace = t.team.studio.create_workspace(owner, event_date="2027-09-12")
        token = t.team.invitation(owner, initial, workspace).partition("?token=")[2]
        c.TITLE = other = "Forumul meu"
        try:
            own = t.team.studio.create_workspace(viewer)
            c.cleanup_title = other
        finally:
            c.TITLE = protected
        accepted = qa.api._request(viewer, "/team-invitations/" + token + "/accept",
                                    method="POST", expected=201, csrf=qa.workspace.csrf(viewer))
        require(accepted["workspaceId"] == workspace and workspace != own, "Eveniment neașteptat.")
        member = str(UUID(accepted["membershipId"]))
        c.sign_in(expected="Evenimentele mele")
        c.controls(other)
        c.click(protected)
        c.screen("PLANUL TĂU")
        c.capture("M040-before")
        foreground = mode == "restricted-foreground"
        c.step("M040 · retragere " + ("în prim-plan" if foreground else "în fundal"))
        def hide():
            t.local.shell("input", "keyevent", "KEYCODE_HOME")
            sleep(2)

        def resume():
            require(b"Status: ok" in t.local.shell("am", "start", "-W", *t.login.roles.LAUNCH),
                    "Reluare eșuată.")

        def isolation():
            event, = qa.api._request(viewer, "/workspaces")
            require(event["id"] == own and event["role"] == "couple_owner"
                    and qa.api._request(viewer, "/me")["user"]["id"] == viewer_id, "Altă identitate.")
            t.rejected(viewer, "/workspaces/" + workspace + "/bootstrap", 403, "FORBIDDEN")
            c.note("isolated", otherOwner=True, revokedStatus=403)

        def protected_page(name):
            nodes = c.screen("Acces restricționat")
            texts = [n.get(k, "") for n in nodes for k in ("text", "content-desc")]
            require(t.local.EMAIL in texts and all(value not in text for text in texts for value in
                    (protected, workspace, other, "12 septembrie 2027", "PLANUL TĂU")), "Date expuse.")
            c.capture(name)

        def revoke():
            qa.api._request(owner, "/workspaces/" + workspace + "/members/" + member, method="DELETE",
                            expected=204, csrf=qa.workspace.csrf(owner))
            isolation()

        if mode == "restricted-delay":
            import android_restricted_delay
            hide()
            channel.close()
            android_restricted_delay.exercise(t, workspace, revoke, hide, resume)
            channel.enter_context(t.rotation.reverse(t.rotation.API[1]))
        elif foreground:
            revoke()
            c.click("Sarcini")
        else:
            hide()
            revoke()
            resume()
        c.screen("Acces restricționat")
        sleep(3)
        protected_page("M040")
        if mode == "restricted-profiles":
            import android_restricted_profiles
            android_restricted_profiles.check(c)
        elif mode != "restricted-delay":
            from android_profiles import profile
            c.step("M040 · păstrarea avertismentului la schimbarea configurației")
            with profile("compact") as ui:
                nodes = [n for n in ui.snapshot() if n.get("package") == t.local.PKG]
                texts = [n.get("text", "") for n in nodes]
                ui.capture(c.target / "M040-compact.png", 640, 1136)
                c.note("compact", warning="Acces restricționat" in texts, listing="Evenimentele mele" in texts,
                       exposed=any(protected in text for text in texts))
                require("Acces restricționat" in texts and not any(protected in text for text in texts),
                        "Avertisment pierdut.")
        protected_page("M040-restored")
        hide()
        resume()
        protected_page("M040-return")
        if foreground:
            c.click("Schimbă contul")
        else:
            c.click("Înapoi la evenimente")
            nodes = c.screen("Evenimentele mele")
            require(not any(protected in n.get("text", "") for n in nodes), "Acces vechi rămas.")
            c.controls(other)
            c.capture("M040-only-other")
            c.click(other)
            c.screen("PLANUL TĂU")
            c.capture("M040-authorized")
            c.back()
            c.screen("Evenimentele mele")
            isolation()
            c.click("Deconectare")
        t.login.welcome()
        t.login.qa.no_saved_session()
