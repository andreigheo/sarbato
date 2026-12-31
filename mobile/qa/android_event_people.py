"""M058–M060 · adaugă un adult fără contact în evenimentul sintetic deschis."""
import re


KINDS = {"baptism", "birthday", "anniversary", "corporate", "private_party",
         "festival", "fundraiser", "other"}


def add(c, w, kind):
    c.require(kind in KINDS and c.PERSON == "Ioana Pop", "Tip sau persoană de test diferită.")
    # PeopleWidgets.peopleFamily includes only weddings and baptisms.
    family = kind == "baptism"
    tab = "Invitați" if family else "Participanți"
    question = "Pe cine inviți?" if family else "Cine participă?"
    first = "Adaugă primul invitat" if family else "Adaugă primul participant"
    editor = "Adaugă invitat" if family else "Adaugă participanți"
    group = "Nume familie" if family else "Nume grup"

    def button(nodes, label):
        target, = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == label]
        x, y, right, bottom = map(int, re.findall(r"-?\d+", target.get("bounds")))
        c.require(target.get("clickable") == target.get("focusable") == target.get("enabled") == "true"
                  and 0 <= x < right <= 500 and 0 <= y < bottom <= 1025 and min(right-x, bottom-y) >= 60,
                  "Comandă indisponibilă sau sub 48 dp.")
        return target

    c.step("M058 · listă goală · " + kind)
    home = w.wait_page(c.TITLE, tab)
    c.rotation.tap(button(home, tab))
    empty = w.wait_page(c.TITLE, tab, "Persoane", question, first)
    c.require(button(empty, tab).get("selected") == button(empty, "Persoane").get("selected") == "true",
              "Lista de persoane nu este selectată.")
    create = button(empty, first)
    c.capture("M058-empty")
    c.rotation.tap(create)

    c.step("M059 · o persoană fără date de contact · " + kind)
    form = w.wait_page(editor, "O persoană", "Familie" if family else "Grup", group, "Prenume · 1", "Nume · 1")
    c.require(button(form, "O persoană").get("selected") == "true", "Formularul nu este individual.")
    c.fill(group, c.GROUP, placeholder="Opțional pentru o persoană")
    c.fill("Prenume · 1", "Ioana")
    c.fill("Nume · 1", "Pop")
    filled = w.wait_page(editor, c.GROUP, "Ioana", "Pop", "Adaugă în listă")
    fields = c.rotation.fields(filled)
    c.require([n.get("text") for n in fields] in ([c.GROUP, "Ioana", "Pop"], [c.GROUP, "Ioana", "Pop", ""])
              and any(n.get("text") == "Copil · 1" and n.get("checked") == "false" for n in filled),
              "Date de contact, câmpuri sau tip de persoană neașteptate.")
    save = button(filled, "Adaugă în listă")
    c.capture("M059")
    c.rotation.tap(save)

    c.step("M060 · fișa grupului · " + kind)
    detail = w.wait_page(c.GROUP, c.PERSON)
    texts = [n.get("text") for n in detail]
    c.require(texts.count(c.PERSON) == 1 and ("Confirmări · 0 din 1" in texts or "O persoană" in texts)
              and ("Invitație" not in texts or "Nepregătită" in texts),
              "Componența grupului sau starea invitației diferă.")
    c.capture("M060")
    c.note("event-people", kind=kind, tab=tab, persons=1, group_label=group, contact=False)
