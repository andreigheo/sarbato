#!/usr/bin/env python3
"""Private editor runs. Usage: android-section-flow.py OUTPUT attendance|details|blocks."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
from time import sleep
import traceback
from typing import NamedTuple

sys.dont_write_bytecode = True
spec = spec_from_file_location("section_model", Path(__file__).with_name("android-model-flow.py"))
model = module_from_spec(spec)
spec.loader.exec_module(model)
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
local = runner.local


class Section(NamedTuple):
    frame: str
    kind: str
    label: str
    values: dict
    preview: str


# w.prepare creates a dated conference seven days away. The button copy is part
# of the invitation draft only. No form, recipient, contact or link is activated.
deadline = (datetime.now(timezone.utc).date() + timedelta(days=4)).isoformat()
GROUPS = {
    "attendance": (
        Section("M142", "rsvp", "Confirmare",
                dict(title="Participare", deadline=deadline, buttonLabel="ConfirmPrezenta"), "ConfirmPrezenta"),
        Section("M143", "dress_code", "Ținută", dict(title="Tinuta", body="Elegant"), "Elegant"),
        Section("M144", "transport", "Transport",
                dict(body="Autocar", details="PlecareDinCentru"), "PlecareDinCentru"),
    ),
    "details": (
        Section("M145", "accommodation", "Cazare",
                dict(items=[dict(name="HotelTest", detail="CameraDubla", url="https://hotel.example.test")]),
                "CameraDubla"),
        Section("M146", "faq", "Întrebări frecvente",
                dict(items=[dict(question="UndeParcam", answer="ParcareVest")]), "ParcareVest"),
        Section("M147", "contact", "Contact", dict(name="EchipaLocala", phone="0000000000"), "EchipaLocala"),
    ),
    "blocks": (
        Section("M148", "registry", "Cadouri",
                dict(body="Carti", buttonLabel="ListaDeCarti", url="https://carti.example.test"), "ListaDeCarti"),
        Section("text-custom", "custom", "Text",
                dict(title="Ateliere", body="Serigrafie", buttonLabel="DetaliiAtelier",
                     url="https://atelier.example.test"), "DetaliiAtelier"),
    ),
}
LABELS = dict(title="Titlu", body="Text", deadline="Termen", buttonLabel="Textul butonului",
              details="Detalii", name="Nume", detail="Detaliu", url="Adresă HTTPS", question="Întrebare",
              answer="Răspuns", phone="Telefon")


def type_special(label, value, replace=False):
    # local.type_at intentionally excludes URL/date punctuation. Permit only
    # these synthetic literals; do not follow a link or launch another app.
    require(re.fullmatch(r"https://[a-z]+\.example\.test|[0-9]{4}-[0-9]{2}-[0-9]{2}", value),
            "Valoare de test neașteptată.")
    node = c.controls(label, editor=True)
    require(node.get("text", "") == ("x" if replace else ""), "Valoarea inițială nu corespunde.")
    local.tap(*c.intents.center(node))
    sleep(.3)
    if replace:
        local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL")
    local.shell("input", "text", value)
    sleep(.3)
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        c.back()
    sleep(.35)
    require(c.controls(label, editor=True).get("text") == value, "Textul introdus diferă.")


def choose_dress_colors():
    c.controls("Adaugă culoarea")
    colors = []
    for index in range(3):
        nodes = c.rotation.snapshot()
        choices = [n for n in nodes if re.fullmatch(r"Alege culoarea #[A-F0-9]{6}", n.get("content-desc", ""))
                   and n.get("clickable") == "true"]
        require(len(choices) >= 3, "Paleta nu este vizibilă.")
        colors.append(choices[index].get("content-desc").split()[-1])
        c.rotation.tap(choices[index])
        c.click("Adaugă culoarea")
    c.click("Elimină " + colors[1])
    require(len(set(colors)) == 3, "Paletă repetată.")
    return [colors[0], colors[2]]


def add_section(owner, base, section):
    c.step(section.frame + " · " + section.label)
    c.click("Adaugă o secțiune")
    c.screen("Adaugă o secțiune")
    c.click(section.label)
    require(c.controls("Numele secțiunii", editor=True).get("text") == section.label,
            "Alt editor de secțiune.")
    fields = section.values
    if "items" in fields:
        c.click("Adaugă un element")
        c.controls("Elementul 1")
        fields, = fields["items"]
    for key, value in fields.items():
        label = LABELS[key]
        if key == "url" and section.kind == "registry":
            c.fill(label, "x")
            c.click("Aplică modificările")
            # An invalid link must keep this form open, with the original input.
            require(c.controls(label, editor=True).get("text") == "x"
                    and qa.api._request(owner, base + model.SITE) is None,
                    "Adresa invalidă a fost acceptată.")
            c.note("invalid-url-rejected")
            type_special(label, value, replace=True)
        elif key in ("url", "deadline"):
            type_special(label, value)
        else:
            c.fill(label, value)
    if section.kind == "dress_code":
        section.values["colors"] = choose_dress_colors()
        model.capture("M143-colors")
        c.controls("Numele secțiunii", editor=True)
    model.capture(section.frame)
    c.click("Aplică modificările")
    c.screen("Modificări nesalvate")
    require(qa.api._request(owner, base + model.SITE) is None, "Scriere înainte de salvare.")


def verify(owner, base, group):
    site = model.draft(owner, base, 1)
    draft = site["draft"]
    require(site["publishedAt"] is None and draft["publishedAt"] is None
            and draft["settings"]["template"] == "nocturne", "Publicare sau schimbare de model.")
    history, = qa.api._request(owner, base + model.SITE + "/versions")["items"]
    require(history["isCurrentDraft"] and not history["isPublished"] and history["publishedAt"] is None
            and all(history[k] == draft[k] for k in ("id", "document", "settings", "contentHash")),
            "Istoricul nu confirmă schița.")
    rows = draft["document"]["sections"]
    require([row["type"] for row in rows] == ["hero", *(s.kind for s in group)]
            and all(row["visible"] is True for row in rows)
            and len({row["id"] for row in rows}) == len(rows)
            and rows[0]["content"]["names"] == c.TITLE, "Secțiuni lipsă, duplicate sau în altă ordine.")
    for row, section in zip(rows[1:], group, strict=True):
        content = row["content"]
        require(row["title"] == section.label and all(content.get(k) == v for k, v in section.values.items())
                and not content.get("blockKind") and not content.get("editorType"),
                "Conținut diferit pentru " + section.frame)
    require(not qa.api._request(owner, base + "/invitation-recipients")["items"]
            and not qa.api._request(owner, base + "/campaigns")["items"]
            and qa.api._request(owner, base + "/rsvp-form") is None, "Distribuire sau formular neașteptat.")
    c.note("draft-verified", version=1, sections=len(rows), published=False)
    return site


def exercise(owner):
    group = [s._replace(values=dict(s.values)) for s in GROUPS[sys.argv[2]]]
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require({"invitation.read", "invitation.write", "invitation.manage_recipients", "rsvp.read"} <= grants,
            "Acces Studio incomplet.")
    w.assert_empty(owner, base)
    model.enter_studio()
    model.catalog("Nocturne", "nocturne")
    c.click("Folosește acest model")
    c.screen("Modificări nesalvate")
    for section in group:
        add_section(owner, base, section)
    c.step("salvare privată și recitire NestJS")
    c.click("Salvează schița")
    c.screen("Schiță salvată")
    saved = verify(owner, base, group)
    c.step("repornire și previzualizare fără publicare")
    model.enter_studio()
    c.screen("Schiță salvată")
    require(verify(owner, base, group) == saved, "Schița s-a schimbat după repornire.")
    c.click("Previzualizează")
    c.screen("Previzualizare")
    for section in group:
        c.controls(section.preview)
        model.capture(section.frame + "-restored")
    c.back()
    c.screen("Schiță salvată")
    require(verify(owner, base, group) == saved, "Previzualizarea a modificat invitația.")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in GROUPS:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, model.HEIGHT)
        print("PASS secțiuni", sys.argv[2], "· schiță privată, repornire și previzualizare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL secțiuni", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
