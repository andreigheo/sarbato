"""M050–M053 · o singură sarcină manuală pe evenimentul deja deschis."""
import re


KINDS = {"baptism", "birthday", "corporate", "anniversary", "private_party",
         "festival", "fundraiser", "other"}
FINISH = "Marchează ca finalizată"
REOPEN = "Redeschide sarcina"


def _target(c, node):
    x, y, r, b = map(int, re.findall(r"-?\d+", node.get("bounds")))
    c.require(0 <= x < r <= 500 and 0 <= y < b <= 1025 and min(r-x, b-y) >= 60,
              "Comandă din plan decupată sau sub 48 dp.")


def _button(c, nodes, label, *, selected=False):
    button, = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == label]
    _target(c, button)
    if selected:
        c.require(button.get("selected") == "true", "Selecția din plan nu corespunde paginii.")
    else:
        c.require(button.get("enabled") == button.get("clickable") == "true", "Comandă inactivă.")
    return button


def _footer(c, nodes, label):
    button = _button(c, nodes, label)
    top = int(re.findall(r"-?\d+", button.get("bounds"))[1])
    c.require(top >= 900, f"{label} nu mai apare în partea de jos a ecranului.")
    return button


def _plan(c, w):
    nodes = w.wait_page("Plan", c.TITLE, "Etape", "Sarcini", "Calendar",
                        "Nu ai încă etape. Poți începe cu sarcini și repere individuale.")
    _button(c, nodes, "Plan", selected=True)
    _button(c, nodes, "Etape", selected=True)
    forbidden = {"Generează planul", "Propunerea de plan", "Continuă etapa", "Continuă editarea"}
    c.require(not any(n.get("text") in forbidden or n.get("content-desc") == "Etapa curentă"
                      for n in nodes), "M050 — recomandare automată într-un plan manual.")
    return nodes


def _tasks(c, w, *, completed=False, empty=False):
    marker = "Nu ai sarcini de făcut." if empty else c.TASK
    nodes = w.wait_page("Sarcini", "De făcut", "Finalizate", "Arhivate", marker)
    _button(c, nodes, "Finalizate" if completed else "De făcut", selected=True)
    toggles = [n.get("content-desc") for n in nodes
               if n.get("content-desc", "").startswith(("Finalizează · ", "Redeschide · "))]
    expected = ("Redeschide · " if completed else "Finalizează · ") + c.TASK
    c.require(toggles == ([] if empty else [expected])
              and sum(n.get("text") == c.TASK for n in nodes) == (0 if empty else 1),
              "M051 — sarcină lipsă, suplimentară sau în altă stare.")
    return nodes


def _detail(c, w, completed=False):
    state, action = ("Finalizată", REOPEN) if completed else ("De făcut", FINISH)
    nodes = w.wait_page("Sarcină", c.TASK, c.TITLE, state + " · Prioritate medie", action)
    c.require(any(n.get("text", "").endswith(" · 10:00") for n in nodes)
              and not any(n.get("text") == (FINISH if completed else REOPEN) for n in nodes),
              "M053 — termen pierdut sau comandă incompatibilă cu starea sarcinii.")
    return _button(c, nodes, action)


def _calendar_week(c, w, nodes, due):
    from datetime import date, timedelta
    from android_event_setup import MONTHS

    def current(rows):
        day, = [n for n in rows if n.get("class") == "android.widget.Button"
                and n.get("selected") == "true" and ", " in n.get("content-desc", "")]
        _target(c, day)
        _, number, month, year = day.get("content-desc").split()
        return date(int(year), MONTHS.index(month) + 1, int(number))

    def move(rows, label, expected):
        arrow, = [n for n in rows if n.get("class") == "android.widget.ImageButton"
                  and n.get("content-desc") == label]
        _target(c, arrow)
        c.require(arrow.get("enabled") == arrow.get("clickable") == "true", "Săgeată săptămână inactivă.")
        c.rotation.tap(arrow)
        rows = w.wait_page("Calendar", "Azi", "Nu ai activități programate pentru această zi.")
        c.require(current(rows) == expected and not any(n.get("text") == due for n in rows),
                  "Zi incorectă sau termen rămas în altă săptămână.")
        return rows

    first = current(nodes)
    step = timedelta(days=7)
    for label, delta, image in (("Săptămâna următoare", step, "M052-next"),
                                ("Săptămâna anterioară", -step, "M052-previous")):
        other = move(nodes, label, first + delta)
        c.capture(image)
        c.rotation.tap(_button(c, other, "Azi"))
        nodes = w.wait_page("Calendar", "Azi", due)
        c.require(current(nodes) == first, "Azi nu a readus ziua inițială.")
    c.note("week-navigation", verified=True, yearChanged=(first + step).year != first.year)
    return nodes


def add(c, w, kind):
    c.require(kind in KINDS, "Tip de eveniment în afara traseului manual.")
    c.step(f"M050 · {kind} · plan fără etape generate")
    nodes = w.wait_page(c.TITLE, "PLANUL TĂU", "Nu ai încă sarcini. Poți începe cu prima activitate din plan.")
    c.require(not any(n.get("text") in {"Propunerea de plan", "Generează planul"} for n in nodes),
              "Acasă — propunere automată pentru eveniment manual.")
    c.rotation.tap(_button(c, nodes, "Plan"))
    nodes = _plan(c, w)
    c.capture("M050")
    c.rotation.tap(_button(c, nodes, "Sarcini"))
    nodes = _tasks(c, w, empty=True)
    c.capture("M051-empty")

    c.step(f"M051 · {kind} · creare manuală cu termen local")
    c.rotation.tap(_footer(c, nodes, "Adaugă sarcină"))
    c.screen("Sarcină nouă")
    c.fill("Titlu", c.TASK)
    c.click("Termen · Fără dată")
    # Native pickers default to today in the workspace timezone, at 10:00.
    c.dialog_button("OK")
    c.dialog_button("OK")
    c.click("Creează sarcina")
    _detail(c, w)
    c.back()
    _footer(c, _tasks(c, w), "Adaugă sarcină")
    c.capture("M051")
    c.click(c.TASK)
    _detail(c, w)

    c.step(f"M052 · {kind} · verificarea termenului și revenirea în aceeași sarcină")
    c.click("Vezi în calendar")
    due = "Termen: " + c.TASK
    nodes = w.wait_page("Calendar", "Azi", due)
    if kind == "anniversary":
        nodes = _calendar_week(c, w, nodes, due)
    row, = [n for n in nodes if n.get("clickable") == "true"
            and {due, "10:00"} <= {v.get("text") for v in n.iter("node")}]
    _target(c, row)
    c.require(sum(n.get("text") == due for n in nodes) == 1 and row.get("enabled") == "true",
              "M052 — termen duplicat sau indisponibil.")
    _footer(c, nodes, "Adaugă în calendar")
    c.capture("M052")
    c.rotation.tap(row)

    c.step(f"M053 · {kind} · finalizare, redeschidere și a doua finalizare")
    finish = _detail(c, w)
    c.capture("M053")
    c.rotation.tap(finish)
    reopen = _detail(c, w, completed=True)
    c.capture("M053-completed")
    c.rotation.tap(reopen)
    finish = _detail(c, w)
    c.capture("M053-reopened")
    c.rotation.tap(finish)
    _detail(c, w, completed=True)
    c.capture("M053-final")

    c.step(f"M051 · {kind} · o singură sarcină finalizată după repornire")
    w.restore()
    nodes = w.wait_page(c.TITLE, "PLANUL TĂU", "1 din 1 sarcini finalizate")
    c.capture("task-home-restored")
    c.rotation.tap(_button(c, nodes, "Plan"))
    c.rotation.tap(_button(c, _plan(c, w), "Sarcini"))
    nodes = _tasks(c, w, empty=True)
    c.rotation.tap(_button(c, nodes, "Finalizate"))
    _tasks(c, w, completed=True)
    c.capture("M051-restored")
    c.back()
    _plan(c, w)
    c.back()
    w.wait_page(c.TITLE, "PLANUL TĂU", "1 din 1 sarcini finalizate")
    c.capture("task-home-return")
    c.note("manual-task", kind=kind, created=1, due="10:00", reopened=True,
           completed=1, restored=True, returnedHome=True)
