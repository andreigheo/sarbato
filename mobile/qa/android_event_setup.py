"""M009–M014 and M049 · create a non-wedding event with a program and no digital invitation."""
from datetime import date
import re

from android_event_types_profiles import CHOICES, EXTRA, HEADING


LABELS = {
    "baptism": "Botez",
    "birthday": "Aniversare personală",
    "corporate": "Eveniment de companie",
    "anniversary": "Aniversare",
    "private_party": "Petrecere privată",
    "festival": "Festival",
    "fundraiser": "Strângere de fonduri",
    "other": "Alt eveniment",
}
MONTHS = "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split()


def _choose(c, label):
    def buttons():
        return [n for n in c.screen(HEADING) if n.get("class") == "android.widget.RadioButton"]

    c.click("Creează un eveniment")
    rows = buttons()
    c.require(tuple(n.get("text") for n in rows) == CHOICES
              and [n.get("text") for n in rows if n.get("checked") == "true"] == ["Nuntă"],
              "M009 — opțiuni sau selecție inițială incorecte.")
    if label in EXTRA:
        c.click("Alt eveniment")
        # The last option and the dialog heading both say “Alt eveniment”.
        cancel, nodes = c.intents.wait_for(c.local, "Button", "Anulează", timeout=12)
        options = [n for n in nodes if n.get("class") == "android.widget.CheckedTextView"]
        c.require(cancel.get("resource-id") == "android:id/button2"
                  and tuple(n.get("text") for n in options) == EXTRA
                  and all(n.get("checked") == "false" for n in options),
                  "M009 — lista opțiunilor suplimentare este incorectă.")
        c.capture("M009-options")
        c.rotation.tap(options[EXTRA.index(label)])
    else:
        c.click(label)
    selected = [n.get("text") for n in buttons() if n.get("checked") == "true"]
    c.require(selected == [label], "M009 — alegerea tipului nu este exclusivă.")
    c.capture("M009")
    c.click("Continuă")


def _capture_form(c, frame):
    # Gboard can retain only the gesture strip even when the editor is unobscured.
    if b"mInputShown=false" not in c.local.shell("dumpsys", "input_method"):
        ime = c.qa.recheck.load("android-confirmed-pending").ime
        top = ime.ime_top()
        c.sleep(.25)
        c.require(top == ime.ime_top() and not 0 < top < 1025, "Tastatura acoperă formularul.")
    c.capture(frame)


def setup(c, kind):
    c.require(kind in LABELS, "Tip de eveniment neacoperit de această probă.")
    label = LABELS[kind]
    c.step("M009 · alegere " + label)
    c.screen(c.login.EMPTY)
    _choose(c, "Eveniment corporate" if kind == "corporate" else label)

    def page(step, heading):
        nodes = c.screen(heading)
        texts = {n.get("text") for n in nodes}
        c.require({label, f"Pasul {step} din 4"} <= texts, "Tip sau pas de configurare incorect.")
        return nodes, texts

    c.step("M010 · organizator, titlu și data de azi")
    nodes, texts = page(1, "Numele și data")
    c.require({"Organizator", "Titlul evenimentului", "Alege data"} <= texts
              and not {"Primul partener", "Al doilea partener", "Titlul nunții"}.intersection(texts)
              and len(c.rotation.fields(nodes)) == 2, "M010 — formular de identitate greșit.")
    _capture_form(c, "M010-entry")
    c.fill("Organizator", "AsociatiaTest")
    c.fill("Titlul evenimentului", c.TITLE)

    def device_day():
        return date.fromisoformat(c.local.shell("date", "+%Y-%m-%d").decode().strip())

    before = device_day()
    c.click("Alege data")
    c.dialog_button("OK")
    after = device_day()
    # The picker keeps the date it opened on, even if midnight passes before OK.
    c.require((after - before).days in (0, 1), "M010 — data telefonului s-a schimbat neașteptat.")
    dates = {f"{d.day} {MONTHS[d.month - 1]} {d.year}": d for d in (before, after)}
    nodes = c.screen("Încă nu știm data", "CheckBox")
    selected = [n.get("text") for n in nodes if n.get("class") == "android.widget.Button"
                and n.get("enabled") == "true" and n.get("text") in dates]
    c.require(len(selected) == 1, "M010 — data afișată nu corespunde zilei selectate.")
    formatted = selected[0]
    day = dates[formatted]
    c.require([n.get("text") for n in c.rotation.fields(nodes)] == ["AsociatiaTest", c.TITLE]
              and any(n.get("text") == "Încă nu știm data" and n.get("checked") == "false" for n in nodes),
              "M010 — identitatea sau data exactă s-au pierdut.")
    _capture_form(c, "M010")
    c.click("Continuă")

    c.step("M011 · oraș și participanți")
    _, texts = page(2, "Locul și participanții")
    c.require({"Oraș", "Câți participanți estimezi?"} <= texts, "M011 — lipsesc orașul sau participanții.")
    _capture_form(c, "M011-entry")
    c.fill("Oraș", "Brasov")
    _capture_form(c, "M011")
    c.click("Continuă")

    c.step("M012 · continuare fără estimare sau stil impus")
    nodes, texts = page(3, "Bugetul și stilul")
    amount, = c.rotation.fields(nodes)
    c.require("Buget estimat" in texts and not amount.get("text")
              and not any(n.get("checked") == "true" for n in nodes), "M012 — buget sau stil preselectat.")
    c.capture("M012")
    c.click("Continuă")

    c.step("M013 · progres și preferințe pentru " + label)
    nodes, _ = page(4, "Ce ați rezolvat?")
    pair = ("Program stabilit", "Vorbitori confirmați") if kind == "corporate" else ("Fotograf ales", "Muzică aleasă")
    checks = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    c.require(tuple(n.get("text") for n in checks) == ("Locație rezervată", *pair, "Lista începută")
              and all(n.get("checked") == "false" for n in checks), "M013 — progres nepotrivit tipului.")
    c.capture("M013")
    c.click("Verifică detaliile")

    c.step("M014 · moment principal pentru programul zilei")
    nodes = c.screen("Detaliile evenimentului")
    texts = {n.get("text") for n in nodes}
    moment = "Moment principal, opțional"
    c.require({c.TITLE, "AsociatiaTest · " + formatted, "Locul și participanții", "Brasov", moment} <= texts
              and not {"Sesiune principală", "Generează planul"}.intersection(texts),
              "M014 — rezumat sau tip de moment incorect.")
    c.fill(moment, c.TITLE)
    c.require(c.controls(moment, editor=True).get("text") == c.TITLE, "M014 — momentul principal s-a pierdut.")
    submit = c.controls("Finalizează configurarea")
    x, y, right, bottom = map(int, re.findall(r"-?\d+", submit.get("bounds")))
    c.require(submit.get("class") == "android.widget.Button" and submit.get("clickable") == "true"
              and 0 <= x < right <= 500 and 900 <= y < bottom <= 1025 and min(right-x, bottom-y) >= 60,
              "M014 — finalizarea nu este disponibilă integral la baza ecranului.")
    c.note("setup-submit", bounds=[x, y, right, bottom])
    _capture_form(c, "M014")
    c.rotation.tap(submit)

    c.step("M049 · pagina evenimentului fără invitație digitală")
    nodes = c.screen("PLANUL TĂU")
    texts = {n.get("text", "") for n in nodes}
    people = "Invitați" if kind == "baptism" else "Participanți"
    c.require({c.TITLE, people} <= texts and any(t.startswith(label + " · ") for t in texts)
              and not {"Publică invitația digitală", "Propunerea de plan"}.intersection(texts),
              "M049 — identitate, meniu sau recomandare nepotrivită evenimentului.")
    c.capture("M049")
    return day.isoformat()
