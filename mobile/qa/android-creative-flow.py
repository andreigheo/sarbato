#!/usr/bin/env python3
"""M064/M114. Manual Studio only, no simulated generation, provider, payment or public release."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from uuid import uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("creative_fixture", Path(__file__).with_name("android-preflight-flow.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
model = fixture.model
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
HEIGHT = 1055
WORKSHOP, MANUAL = "Atelier de invitații", "Continuă manual"
DISABLED = "Generarea grafică nu este disponibilă, inclusiv în pachetul Pro. Nu se consumă credite."
OPEN, PAGE = "Descriere și referințe", "Conceptul evenimentului"
DESCRIPTION = "Descrie stilul, atmosfera și ce vrei să păstrezi"
SAVE, CONFIRM = "Salvează conceptul", "Actualizezi conceptul echipei?"
CONCEPT, DETAIL = "Acuarela", "MuntiiDinBrasovLaApus"
SUBTITLE = "LuminaPeCreste"
SWATCH, BOARD = "Bujor", "Peisaje"
REFERENCE, NOTE = "Creste în apus", "Contururi pictate în acuarelă"
ENDPOINT = "/creative-state"


def seed(owner, base, site):
    empty = qa.api._request(owner, base + ENDPOINT)
    require(empty["workspaceId"] == base.split("/")[-1] and empty["version"] == 0 and empty["id"] is None
            and not any(empty[k] for k in ("palette", "boards", "conceptTitle", "conceptDescription")),
            "Evenimentul are deja un concept.")
    accent = site["draft"]["settings"]["colors"]["accent"]
    color = dict(id=str(uuid4()), name=SWATCH, hex=accent)
    item = dict(id=str(uuid4()), kind="color", label=REFERENCE, category="Natură", note=NOTE,
                sourceUrl=None, mediaId=None, fileName=None, colorHex=accent, position=0)
    board = dict(id=str(uuid4()), name=BOARD, items=[item])
    body = dict(conceptTitle="", conceptDescription="", palette=[color], boards=[board])
    state = qa.api._request(owner, base + ENDPOINT, method="PUT", csrf=qa.workspace.csrf(owner), body=body)
    require(state["version"] == 1 and state["workspaceId"] == empty["workspaceId"]
            and all(state[k] == v for k, v in body.items()), "Referințe inițiale diferite.")
    return state


def billing(owner, base):
    account = qa.api._request(owner, base + "/billing")
    require(account["provider"] == "disabled" and not account["checkoutAvailable"] and not account["transactions"]
            and account["subscription"]["plan"] == "FREE" and any(p["key"] == "PRO" for p in account["plans"]),
            "Pachet sau facturare în afara profilului local.")
    return {key: account[key] for key in ("subscription", "transactions", "messageCredits")}


def workshop(capture=False):
    nodes = w.wait_page(WORKSHOP, DISABLED, MANUAL)
    if capture:
        c.capture("M114-unavailable", HEIGHT)
    labels = (DISABLED, MANUAL, OPEN, "Compară modele", "Vezi pachetul Pro")
    buttons = c.inspect_controls(labels, nodes)
    require(all(buttons[label].get("clickable") == "true" for label in labels[1:]),
            "Lipsește o alternativă manuală.")
    require(not any(n.get("enabled") == "true" and n.get("clickable") == "true"
                    and n.get("text", "").startswith(("Generează", "Încearcă din nou"))
                    for n in nodes + c.rotation.snapshot()), "Generarea apare disponibilă.")


def form(title="", description=""):
    nodes = w.wait_page(PAGE, c.TITLE, "Titlu")
    c.inspect_controls(("Titlu", DESCRIPTION, SAVE), nodes)
    fields = c.rotation.fields(nodes)
    if len(fields) != 2:
        fields = [c.controls(label, editor=True) for label in ("Titlu", DESCRIPTION)]
    require([n.get("text", "") for n in fields] == [title, description], "Descrierea și titlul nu corespund.")


def read(owner, base, expected):
    state = qa.api._request(owner, base + ENDPOINT)
    require(state == expected, "Conceptul sau referințele au fost modificate.")
    c.note("creative-read", version=state["version"], boards=len(state["boards"]), colors=len(state["palette"]))


def references(accent):
    c.click(BOARD)
    nodes = w.wait_page(BOARD, c.TITLE)
    color_action = "Modele apropiate de " + accent
    c.inspect_controls((REFERENCE, NOTE, color_action), nodes)
    c.capture("M064-reference", HEIGHT)
    c.step("M064 · sugestii după culoarea de referință")
    c.click(color_action)
    nodes = w.wait_page("Modele după culoare")
    c.inspect_controls(("Fir de bujor", accent + " · Compară"), nodes)
    c.step("M064 · comparare fără aplicare")
    c.click("Fir de bujor")
    nodes = w.wait_page("Compară modelele", "Înainte", "După")
    c.capture("M064-comparison", HEIGHT)
    c.inspect_controls(("Elemente din modelul „Fir de bujor”", "Paleta de culori", "Fontul titlurilor"), nodes)
    c.back()
    c.screen("Modele după culoare")
    c.back()
    form(CONCEPT, DETAIL)


def manual_cover(owner, base, first):
    c.click(MANUAL)
    fixture.editor()
    c.click("Copertă")
    nodes = w.wait_page("Copertă", "Numele secțiunii")
    c.inspect_controls(("Numele de pe copertă", c.TITLE, "Dată", fixture.DATE), nodes)
    c.fill("Subtitlu", SUBTITLE)
    c.click("Aplică modificările")
    c.screen("Modificări nesalvate")
    require(model.draft(owner, base, 1) == first, "Scriere înainte de salvarea editării manuale.")
    c.click("Salvează schița")
    fixture.editor()
    saved = model.draft(owner, base, 2)
    draft, prior = saved["draft"], first["draft"]
    sections = draft["document"]["sections"]
    original = prior["document"]["sections"]
    hero = sections[0]["content"]
    require(saved["id"] == first["id"] and saved["publishedAt"] is None and draft["publishedAt"] is None
            and draft["settings"] == prior["settings"] and sections[1:] == original[1:]
            and sections[0]["id"] == original[0]["id"] and hero["subtitle"] == SUBTITLE
            and all(hero[k] == v for k, v in original[0]["content"].items()),
            "Editarea manuală a afectat alte elemente ale invitației.")
    return saved


def exercise(owner):
    c.TITLE = "Ana & Mihai"
    c.sign_in()
    c.step("M114 · schiță privată, generare indisponibilă și opțiuni manuale")
    base, first = fixture.prepare(owner)
    initial = seed(owner, base, first)
    current_billing = billing(owner, base)
    event, = qa.api._request(owner, "/workspaces")
    can_read_chat = "copilot.read" in event["capabilities"]
    if can_read_chat:
        require(not qa.api._request(owner, base + "/copilot/conversations")["items"], "Conversație preexistentă.")
    model.enter_studio()
    fixture.editor()
    c.click(WORKSHOP)
    workshop(capture=True)
    c.click("Vezi pachetul Pro")
    nodes = w.wait_page("Pachet Pro", c.TITLE)
    c.inspect_controls(("Generarea grafică nu este disponibilă în acest atelier.",
                        "Vezi prețul și opțiunile", "Înapoi în editor"), nodes)
    c.capture("M114-pro", HEIGHT)
    c.back()
    workshop()
    c.step("M064 · abandonul descrierii și anularea salvării")
    c.click(OPEN)
    form()
    c.fill("Titlu", "Abandon")
    c.fill(DESCRIPTION, "DescriereTemporara")
    c.back()
    workshop()
    read(owner, base, initial)
    c.click(OPEN)
    form()
    c.fill("Titlu", CONCEPT)
    c.fill(DESCRIPTION, DETAIL)
    c.controls(SAVE)
    c.capture("M064", HEIGHT)
    c.step("M064 · deschidere panou și întoarcere fără pierderea textului nesalvat")
    c.click(BOARD)
    w.wait_page(BOARD, c.TITLE)
    c.back()
    form(CONCEPT, DETAIL)
    read(owner, base, initial)
    c.click(SAVE)
    c.screen(CONFIRM)
    c.dialog_button("Anulează")
    read(owner, base, initial)
    nodes = c.screen(SAVE, "Button")
    c.inspect_controls((CONCEPT, DETAIL, SAVE), nodes)
    c.step("M064 · concept comun, paletă și referințe fără modificarea schiței")
    c.click(SAVE)
    c.screen(CONFIRM)
    c.dialog_button("Salvează")
    c.screen("Conceptul a fost salvat.")
    c.dialog_button("Am înțeles")
    saved = qa.api._request(owner, base + ENDPOINT)
    require(saved["version"] == 2 and saved["conceptTitle"] == CONCEPT and saved["conceptDescription"] == DETAIL
            and all(saved[k] == initial[k] for k in ("id", "workspaceId", "palette", "boards", "createdAt")),
            "Conceptul nu a păstrat paleta și panourile.")
    references(saved["palette"][0]["hex"])
    c.back()
    workshop()
    require(model.draft(owner, base, 1) == first, "Atelierul a modificat invitația.")
    c.step("M114 · revenire în editor și salvare manuală separată")
    edited = manual_cover(owner, base, first)
    read(owner, base, saved)
    c.step("M064 · recitire după repornire")
    model.enter_studio()
    fixture.editor()
    c.click(WORKSHOP)
    workshop()
    c.click(OPEN)
    form(CONCEPT, DETAIL)
    c.capture("M064-restored", HEIGHT)
    c.back()
    workshop()
    c.click(MANUAL)
    fixture.editor()
    c.click("Copertă")
    require(c.controls("Subtitlu", editor=True).get("text") == SUBTITLE, "Subtitlul s-a pierdut.")
    c.back()
    fixture.editor()
    read(owner, base, saved)
    require(model.draft(owner, base, 2) == edited and billing(owner, base) == current_billing
            and qa.api._request(owner, base + "/rsvp-form") is None
            and not qa.api._request(owner, base + "/invitation-recipients")["items"]
            and not qa.api._request(owner, base + "/campaigns")["items"], "Modificări sau distribuire neașteptate.")
    if can_read_chat:
        require(not qa.api._request(owner, base + "/copilot/conversations")["items"],
                "Atelierul a creat o conversație.")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M064/M114 · concept, referințe și editare manuală. Generare indisponibilă.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL atelier", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
