#!/usr/bin/env python3
"""M009 · localQa 500×1055. Open each identity form, never submit it."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("workspace", Path(__file__).with_name("android-workspace-tour.py"))
w = module_from_spec(spec)
spec.loader.exec_module(w)
c, qa, login, local, rotation, require = w.tour, w.qa, w.login, w.local, w.rotation, w.require

PRIMARY = ("Nuntă", "Botez", "Aniversare", "Conferință", "Eveniment corporate")
OTHER = "Alt eveniment"
EXTRA = ("Aniversare personală", "Petrecere privată", "Festival", "Strângere de fonduri", OTHER)
MIN_SIZE = 60  # 48 dp at the verified 200 dpi.


def target(node, role, *, list_item=False):
    require(node.get("class") == "android.widget." + role and node.get("enabled") == "true",
            "Rol Android greșit sau control dezactivat.")
    # CheckedTextView inherits activation from the single-choice ListView.
    require(list_item or (node.get("clickable") == "true" and node.get("focusable") == "true"),
            "Controlul nu poate primi atingere sau focus.")
    x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds", "")))
    require(0 <= x < right <= 500 and 0 <= y < bottom <= 1055
            and min(right - x, bottom - y) >= MIN_SIZE, "Țintă sub 48 dp sau decupată.")
    return node


def back_button(nodes):
    back, = [n for n in nodes if n.get("content-desc") == "Înapoi"]
    return target(back, "ImageButton")


def choices(nodes, role, labels, selected):
    rows = [n for n in nodes if n.get("class") == "android.widget." + role]
    require(tuple(n.get("text") for n in rows) == labels, "Opțiuni lipsă, duplicate sau în altă ordine.")
    for row in rows:
        target(row, role, list_item=role == "CheckedTextView")
        require(row.get("checkable") == "true" and row.get("checked") ==
                ("true" if row.get("text") == selected else "false"), "Selecție greșită sau multiplă.")
    return dict(zip(labels, rows))


def picker(selected):
    nodes = c.screen("Ce organizezi?")
    last = selected if selected in EXTRA else OTHER
    rows = choices(nodes, "RadioButton", (*PRIMARY, last), selected)
    next_button, = [n for n in nodes if n.get("text") == "Continuă"]
    return rows, target(next_button, "Button"), back_button(nodes)


def extras(rows, previous):
    rotation.tap(rows[previous if previous in EXTRA else OTHER])
    cancel, nodes = c.intents.wait_for(local, "Button", "Anulează", timeout=12)
    require(cancel.get("resource-id") == "android:id/button2" and cancel.get("clickable") == "true"
            and any(n.get("class") == "android.widget.ListView" for n in nodes),
            "Dialogul nativ de alegere lipsește.")
    return choices(nodes, "CheckedTextView", EXTRA, previous if previous in EXTRA else None), cancel


def no_workspace(owner):
    require(qa.api._request(owner, "/workspaces") == [], "Eveniment neașteptat în contul de test.")


def interrupted(owner, state):
    c.step("M009 · alegere secundară întreruptă de Home")
    rotation.tap(state[0]["Conferință"])
    state = picker("Conferință")
    extras(state[0], "Conferință")
    local.shell("input", "keyevent", "KEYCODE_HOME")
    c.sleep(2)
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH), "Reluare eșuată.")
    c.sleep(2)
    c.capture("M009-return")
    _, nodes = c.intents.wait_for(local, "Button", "Anulează", timeout=10)
    options = choices(nodes, "CheckedTextView", EXTRA, None)
    rotation.tap(options["Festival"])
    c.screen("Ce organizezi?")
    c.capture("M009-festival")
    rows, button, _ = picker("Festival")
    rotation.tap(button)
    c.screen("Numele și data")
    c.screen("Festival")
    c.capture("M009-form")
    c.back()
    rows, _, _ = picker("Festival")
    c.step("M009 · redeschidere după schimbarea dimensiunii")
    extras(rows, "Festival")
    from android_profiles import profile
    with profile("compact") as ui:
        _, nodes = c.intents.wait_for(local, "Button", "Anulează", timeout=12)
        require([n.get("text") for n in nodes if n.get("checked") == "true"
                 and n.get("class") == "android.widget.CheckedTextView"] == ["Festival"], "Selecția s-a pierdut.")
        ui.capture(c.target / "M009-options-compact.png", 640, 1136)
    cancel, nodes = c.intents.wait_for(local, "Button", "Anulează", timeout=12)
    choices(nodes, "CheckedTextView", EXTRA, "Festival")
    rotation.tap(cancel)
    _, _, back = picker("Festival")
    c.capture("M009-cancelled")
    import android_event_types_profiles
    android_event_types_profiles.check_dialog(c)
    _, _, back = picker("Festival")
    rotation.tap(back)
    no_workspace(owner)


def exercise(owner):
    no_workspace(owner)
    c.sign_in()
    c.click("Creează un eveniment")
    previous = PRIMARY[0]
    state = picker(previous)
    c.capture("M009")
    if mode:
        if mode == "dialog":
            interrupted(owner, state)
        else:
            import android_event_types_profiles
            android_event_types_profiles.check(c)
            rotation.tap(picker(previous)[2])
        c.screen(login.EMPTY)
        no_workspace(owner)
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        return
    c.step("M009 · anulare din Alt eveniment cu Nuntă selectată")
    _, cancel = extras(state[0], previous)
    c.capture("M009-options")
    rotation.tap(cancel)
    state = picker(previous)
    for index, kind in enumerate((*PRIMARY, *EXTRA), 1):
        c.step("M009 · " + kind)
        if kind in EXTRA:
            options, _ = extras(state[0], previous)
            rotation.tap(options[kind])
        else:
            rotation.tap(state[0][kind])
        state = picker(kind)
        c.capture(f"M009-{index:02d}")
        rotation.tap(state[1])
        nodes = c.screen("Numele și data")
        texts = {n.get("text") for n in nodes}
        header = "Eveniment de companie" if kind == "Eveniment corporate" else kind
        require({header, "Pasul 1 din 4"} <= texts, "Tipul nu a trecut în formular.")
        partners = {"Primul partener", "Al doilea partener", "Titlul nunții"}
        single = {"Organizator", "Titlul evenimentului"}
        expected, forbidden = (partners, single) if kind == PRIMARY[0] else (single, partners)
        require(expected <= texts and not texts.intersection(forbidden), "Câmpuri nepotrivite tipului ales.")
        back = back_button(nodes)
        if index % 2:
            rotation.tap(back)
        else:
            c.back()
        state = picker(kind)
        previous = kind
        no_workspace(owner)
        c.note("retained", choice=index, workspaces=0)
        (c.target / "progress.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
        if kind == EXTRA[0]:
            extras(state[0], previous)
            c.back()
            state = picker(previous)

    # Reopen the last dialog to distinguish the actual 'other' selection from its placeholder.
    _, cancel = extras(state[0], OTHER)
    rotation.tap(cancel)
    state = picker(OTHER)
    rotation.tap(state[0][PRIMARY[0]])
    _, _, back = picker(PRIMARY[0])
    rotation.tap(back)
    c.screen(login.EMPTY)
    no_workspace(owner)
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()
    no_workspace(owner)


def run(exercise=exercise, page="M009"):
    w.installed_apk()
    with qa.private_api(journey=True):
        rotation.preflight(1055)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages), rotation.reverse(port):
            try:
                exercise(owner)
                if messages is not None:
                    require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()
    print("PASS " + page + " · " + mode if mode else "PASS M009 · 10 tipuri, selecție exclusivă, anulare, retenție, roluri, 48 dp, zero evenimente.")


if __name__ == "__main__":
    mode = sys.argv[2] if len(sys.argv) > 2 else None
    require(mode in (None, "profiles", "dialog"), "Mod incorect.")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
    except (Exception, SystemExit) as exc:
        lines = [frame.lineno for frame in traceback.extract_tb(exc.__traceback__) if frame.filename == __file__ or "android_event_types" in frame.filename]
        c.note("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M009 ·", c.stage, type(exc).__name__, lines, flush=True)
        sys.exit(1)
    finally:
        with (c.target / "event-types.json").open("x", encoding="utf-8") as file:
            json.dump(c.diagnostics, file, ensure_ascii=False, indent=2)
