#!/usr/bin/env python3
"""M008 localQa. Parolă netrimisă în A, confirmare și sesiune în B, apoi revenire în A."""
from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import signal
import sys

sys.dont_write_bytecode = True
spec = spec_from_file_location("switch", Path(__file__).with_name("android-confirmed-switch.py"))
switch = module_from_spec(spec)
spec.loader.exec_module(switch)
edit = switch.load("confirmed-edit")
actions, share, rotation = switch.actions, switch.share, switch.rotation
require, ui = switch.require, edit.ui
stage = "pregătirea conturilor sintetice"


def empty_form(original, listener, *, revealed):
    nodes = ui.snapshot()
    require(switch.activity() == original, "Instanța inițială a fost înlocuită.")
    fields = rotation.fields(nodes)
    require([n["content-desc"] for n in fields] == [edit.EMAIL, edit.PASSWORD]
            and fields[0]["text"] == edit.ADDRESS and ui.find(nodes, "TextView", edit.BANNER)
            and ui.reachable(nodes, ui.find(nodes, "Button", actions.LOGIN))
            and not any(n.get("text") in (share.local.EMAIL, "Evenimentele mele", "Deconectare")
                        for n in nodes), "Formularul inițial nu a revenit integral.")
    eye = "Ascunde parola" if revealed else "Arată parola"
    require(fields[1]["text"] == "" and fields[1]["password"] == ("false" if revealed else "true")
            and ui.reachable(nodes, ui.find(nodes, "ImageButton", eye)),
            "Câmpul nu este gol sau vizibilitatea parolei este incorectă.")
    switch.volatile_only()
    actions.quiet(listener)
    return nodes


def exercise(listener, link, marker, first, second):
    global stage
    stage = "introducerea parolei temporare în A fără trimitere"
    original = switch.activity()
    # Intrare prin stdin, independentă de parola de înregistrare. Verifică masca nevidă.
    edit.temporary(ui.snapshot(), edit.ADDRESS, checked=True)
    switch.volatile_only()
    actions.quiet(listener)

    stage = "confirmarea prin link și conectarea exclusiv în B"
    share.private_share(link, keep_task=True)
    confirm = share.preview(share.local.EMAIL)
    actions.quiet(listener)
    rotation.tap(confirm)
    share.confirm_request(listener, marker, used=False)
    logout = switch.login(share.local, second)
    current = switch.activity()
    require(current[:2] == original[:2] and current[2] != original[2],
            "B trebuie să fie o instanță distinctă în același task și proces.")

    stage = "deconectarea din B"
    actions.quiet(listener)
    rotation.tap(logout)
    actions.exchange(second, "GET", "auth/csrf", 200)
    actions.exchange(second, "DELETE", "auth/session", 204)
    second.revoked = True

    stage = "revenirea în aceeași instanță A cu parola goală și mascată"
    switch.intents.wait_for(switch.local, "TextView", edit.BANNER, timeout=15)
    nodes = empty_form(original, listener, revealed=False)
    stage = "verificarea câmpului gol după Arată parola"
    ui.tap(nodes, "ImageButton", "Arată parola")
    empty_form(original, listener, revealed=True)
    stage = "verificarea finală și curățarea"


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        with redirect_stdout(None):
            switch.run(exercise)
    except (Exception, KeyboardInterrupt):
        sys.exit(f"FAIL M008 — {stage}.")
    print("PASS M008 — parola netrimisă din A a dispărut după conectarea și deconectarea din B. "
          "Aceeași instanță A, câmp gol și după Arată parola, fără reconectare.")
