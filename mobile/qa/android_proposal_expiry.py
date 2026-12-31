"""M016 · revoke only the Android session of this run's private fixture."""
from uuid import UUID
from android_profiles import _layout as ui
from android_generation_profiles import tap


def exercise(c, qa, owner, unchecked):
    c.step("M016 · selecție locală înainte de expirare")
    tap(c.controls(unchecked).attrib)
    ui.require(c.controls(unchecked).get("checked") == "false", "Debifare nereușită.")
    c.capture("M016-expiry-edit")
    reauthenticate(c, qa, owner, unchecked)
    c.screen("Cu ce începeți?")
    ui.require(c.controls(unchecked).get("checked") == "false", "Selecție pierdută după reconectare.")
    c.capture("M016-expiry-return")
    c.note("restored", selection=True)


def reauthenticate(c, qa, owner, private_title):
    local, rotation = c.local, c.rotation
    local.shell("input", "keyevent", "KEYCODE_HOME")
    c.sleep(2)
    ui.require(b"mStopped=true" in local.shell("dumpsys", "activity", c.login.roles.ENTRY),
               "Aplicația este încă activă.")
    ui.require(qa.api._request(owner, "/me")["user"]["email"] == local.EMAIL
               and local.EMAIL.endswith("@qa.test"), "Identitate de test diferită.")
    sessions = qa.api._request(owner, "/me/sessions")
    current, = [s for s in sessions if s["current"] is True]
    mobile, = [s for s in sessions if s["current"] is False]
    target = str(UUID(mobile["id"]))
    ui.require(current["id"] != target and "Android" in (mobile.get("userAgent") or ""),
               "Sesiune mobilă neidentificată.")
    qa.api._request(owner, "/me/sessions/" + target, method="DELETE", expected=204,
                    csrf=qa.workspace.csrf(owner))
    remaining, = qa.api._request(owner, "/me/sessions")
    ui.require(remaining["id"] == current["id"], "Revocare eșuată.")
    local.shell("am", "start", "-W", *c.login.roles.LAUNCH)
    nodes = c.screen(qa.recheck.revoked.TITLE)
    password, = rotation.fields(nodes)
    ui.require(password.get("text") == "" and password.get("password") == "true"
               and any(n.get("text") == local.EMAIL for n in nodes)
               and not any(value in n.get(k, "") for n in nodes for k in ("text", "content-desc")
                           for value in (c.TITLE, private_title, "Sarcini selectate", "PLANUL TĂU", "Vezi locații")), "Formular neprotejat.")
    c.login.qa.no_saved_session()
    c.note("revoked", private=True)
    local.type_at(*c.intents.center(password), local.PASSWORD)
    c.sleep(1.6)
    nodes = rotation.snapshot()
    password, = rotation.fields(nodes)
    ui.require(password.get("text") in {mask * len(local.PASSWORD) for mask in "•●*"}, "Parolă vizibilă.")
    rotation.tap(qa.actions.button(nodes, qa.actions.LOGIN))
