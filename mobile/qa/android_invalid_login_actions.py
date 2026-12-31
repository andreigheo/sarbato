"""M038 după referință — navigare fără editare, capturi sau cereri noi."""
import os

from android_changed_actions import ADDRESS, _isolated

ERROR = "Emailul sau parola nu sunt corecte."


def _eye(reset, original, nodes):
    ime, require = reset.qa.ime, reset.require
    wait_focus = reset.membership.recheck.load("android-login-keyboard-submit").wait_focus
    wait_focus(reset.login.roles.ENTRY)
    reset.rotation.tap(ime.find(nodes, "ImageButton", "Arată parola"))
    try:
        # Filtrăm pe dispozitiv. Din arborele dezvăluit ies doar etichetele publice.
        labels = ime.adb("exec-out", r"""
            uiautomator dump /dev/stdout | tr '<' '\n' |
            grep -E 'class="android\.widget\.(ImageButton|TextView)"' |
            grep -Eo 'content-desc="(Arată|Ascunde) parola"|text="Emailul sau parola nu sunt corecte\."'
        """).decode().splitlines()
        require(sorted(labels) == ['content-desc="Ascunde parola"', f'text="{ERROR}"']
                and reset.actions.active_entry() == original,
                "Ochiul nu a trecut la Ascunde parola sau a dispărut bannerul M038.")
    finally:
        # Pierderea focusului trebuie să remascheze parola chiar dacă verificarea eșuează.
        try:
            ime.shell("cmd", "statusbar", "expand-notifications")
            wait_focus("NotificationShade")
            require(reset.actions.active_entry() == original, "M038 nu a rămas activ sub panou.")
        finally:
            ime.shell("cmd", "statusbar", "collapse")
            wait_focus(reset.login.roles.ENTRY)


def exercise(reset, listener, address):
    actions, rotation, require = reset.actions, reset.rotation, reset.require
    roles, ime = reset.login.roles, reset.qa.ime
    require(not os.getenv("ADB_TRACE") and reset.local.PKG == "ro.sarbato.mobile.localqa"
            and reset.local.SERIAL == "emulator-5580" and address == ADDRESS == "ana@example.com",
            "Țintă sau adresă M038 incorectă.")
    _isolated(reset, listener)
    original = actions.active_entry(editor_id=202)
    reset.qa.no_saved_session()

    def form(length):
        _, tree = reset.intents.wait_for(reset.local, "TextView", actions.TITLE)
        nodes = [n.attrib for n in tree]
        fields = rotation.fields(nodes)
        require(actions.active_entry(editor_id=202) == original
                and [n.get("content-desc") for n in fields] == ["Email", "Parolă"]
                and all(n.get("enabled") == "true" for n in fields)
                and fields[0].get("text") == address and fields[0].get("password") == "false"
                and fields[1].get("password") == "true"
                and fields[1].get("text") in {c * length for c in "•●*"},
                "Instanța, adresa sau parola mascată nu corespund.")
        texts = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"]
        rejected = length == 11
        require(texts.count(ERROR) == int(rejected) and texts.count("sau") == 1
                and actions.BANNER not in texts and reset.SUCCESS not in texts,
                "Banner inițial absent sau eroare rămasă după golirea parolei.")
        checks = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
        signup = [n for n in nodes if n.get("text") == reset.login.SIGNUP]
        require(len(checks) == len(signup) == texts.count("Nu ai cont?") == int(not rejected)
                and (rejected or (checks[0].get("text") == actions.REMEMBER
                                  and checks[0].get("checkable") == checks[0].get("checked") == "true"
                                  and checks[0].get("enabled") == signup[0].get("enabled") == "true")),
                "Memorarea sau înscrierea nu corespund stării M038/M018.")
        buttons = (actions.button(nodes, key) for key in (actions.RESET_OPEN, actions.MAGIC_OPEN, actions.LOGIN))
        eye = ime.find(nodes, "ImageButton", "Arată parola")
        require(ime.reachable(nodes, eye) and eye["enabled"] == "true"
                and not ime.find(nodes, "ImageButton", "Ascunde parola"), "Ochiul nu indică parola mascată.")
        require(all(ime.reachable(nodes, button) and button["enabled"] == "true" for button in buttons)
                and not 0 < ime.ime_top() < 1025, "Comenzi acoperite sau inaccesibile.")
        actions.quiet(listener)
        return nodes

    _eye(reset, original, form(11))
    nodes = form(11)
    print("PASS M038 — ochi, remascare la pierderea focusului și banner păstrat.", flush=True)
    for source, page, label, open_page, editor, back in (
        ("M038", "M032", actions.RESET_OPEN, actions.open_reset, 321, actions.RESET_BACK),
        ("M018", "M029", actions.MAGIC_OPEN, actions.open_magic, 291, actions.USE_PASSWORD),
    ):
        origin, *_, child = open_page(listener, actions.button(nodes, label), address)
        require(origin == original and actions.active_entry(editor_id=editor) != original,
                f"{page} nu s-a deschis din formularul inițial.")
        rotation.tap(actions.button(child, back))
        # maskPasswords(clear = true) declanșează clearRejection() și restabilește M018.
        nodes = form(0)
        print(f"PASS {source} → {page} → M018 — "
              "aceeași instanță, adresă păstrată, parolă goală.", flush=True)

    require(actions.active_entry() == original, "Instanță schimbată înainte de Înapoi.")
    ime.ime(False)
    roles.key("BACK")
    reset.login.welcome()
    require(b"mResumed=true" not in reset.local.shell("dumpsys", "activity", roles.ENTRY),
            "Formular încă activ după Înapoi.")
    reset.qa.no_saved_session()
    actions.quiet(listener)
    print("PASS M018 → M002 prin Înapoi, zero cereri suplimentare.", flush=True)
