"""M106–M108 and M228 on the existing localQa conference, starting and ending at Home."""
import re
from time import sleep

FINAL_TASK = "RestituireEcusoane"
REQUESTS = "/me/data-subject-requests"


def open_row(c, nodes, label):
    """Scroll the same native list until the whole link is visible, then tap its parent."""
    for attempt in range(5):
        scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
        rows = [n for n in scroll.iter("node") if n.get("clickable") == n.get("enabled") == "true"
                and any(child.get("text") == label for child in n.iter("node"))]
        c.require(len(rows) <= 1, "Mai multe comenzi cu același nume.")
        if rows:
            left, top, right, bottom = map(int, re.findall(r"-?\d+", rows[0].get("bounds")))
            if min(right-left, bottom-top) >= 60 and bottom <= 1025:
                c.note("closing-row", label=label, bounds=[left, top, right, bottom], scrolls=attempt)
                c.rotation.tap(rows[0])
                return
        if attempt < 4:
            c.local.shell("input", "swipe", "482", "830", "482", "525", "600")
            sleep(.4)
            nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
    raise c.rotation.Failure("Rând absent ori incomplet în lista de închidere.")


def check(c, w, owner, base):
    require = c.require

    def read(path):
        return c.qa.api._request(owner, path)

    def active_event():
        event, = read("/workspaces")
        require(base == "/workspaces/" + event["id"] and event["title"] == c.TITLE
                and event["eventType"] == "conference" and event["status"] == "active"
                and event["role"] == "couple_owner"
                and {"task.read", "task.write", "guest.read", "review.read"} <= set(event["capabilities"]),
                "Conferința activă sau permisiunile proprietarului diferă.")

    def participant():
        people = read(base + "/guests")
        person, = people["items"]
        require(people["summary"]["totalGuests"] == 1
                and person["firstName"] + " " + person["lastName"] == c.PERSON,
                "Participantul conferinței diferă.")
        return person["id"]

    def closing_task(status):
        rows = read(base + "/tasks")["items"]
        require(len(rows) == 2 and original in rows, "Sarcina inițială s-a modificat sau există duplicate.")
        task, = [row for row in rows if row["id"] != original["id"]]
        require(task["category"] == "post_wedding" and task["title"] == FINAL_TASK
                and task["status"] == status and bool(task["completedAt"]) == (status == "completed"),
                "Sarcina din lista finală nu corespunde.")
        return task

    def enter():
        w.enter_more(c.TITLE, "După eveniment")
        c.click("După eveniment")
        return w.wait_page("După eveniment", c.TITLE, "Lista finală")

    c.step("M106 · lista finală a conferinței fără invitații")
    active_event()
    guest_id = participant()
    original, = read(base + "/tasks")["items"]
    require(original["title"] == c.TASK and original["status"] == "completed"
            and original["category"] != "post_wedding", "Sarcina inițială nu este cea a conferinței.")
    requests = read(REQUESTS)["items"]
    nodes = enter()
    c.capture("M106")
    open_row(c, nodes, "Lista finală")
    w.wait_page("Lista finală", "Nu ai sarcini pentru perioada de după eveniment.")
    c.click("Adaugă la lista finală")
    c.screen("Sarcină după eveniment")
    c.fill("Titlu", FINAL_TASK)
    c.click("Creează sarcina")
    w.wait_page("Sarcină", FINAL_TASK)
    created = closing_task("not_started")
    c.click("Marchează ca finalizată")
    c.controls("Redeschide sarcina")
    c.back()
    w.wait_page("Lista finală", "Finalizate · 1 din 1", FINAL_TASK)
    c.capture("M106-completed")
    completed = closing_task("completed")
    require(completed["id"] == created["id"] and completed["version"] > created["version"],
            "Finalizarea nu a actualizat sarcina creată.")

    c.step("M106 · recitire după repornire")
    w.restore()
    nodes = enter()
    require({FINAL_TASK, "Finalizate · 1 din 1"} <= {n.get("text") for n in nodes},
            "Sarcina finalizată lipsește din sumar după repornire.")
    c.capture("M106-restored")
    open_row(c, nodes, "Lista finală")
    w.wait_page("Lista finală", "Finalizate · 1 din 1", FINAL_TASK)
    require(closing_task("completed") == completed, "Sarcina s-a schimbat după repornire.")
    c.back()

    c.step("M107 · fără rezervări eligibile pentru recenzii")
    nodes = w.wait_page("După eveniment", c.TITLE)
    require(not read(base + "/review-eligibilities")["items"], "Eligibilitate neașteptată.")
    open_row(c, nodes, "Recenzii")
    w.wait_page("Recenzii", "Nu ai încă rezervări eligibile.")
    c.capture("M107-ineligible")
    c.back()

    c.step("M108 · anularea copiei înainte de trimitere")
    nodes = w.wait_page("După eveniment", c.TITLE)
    open_row(c, nodes, "Arhivă")
    w.wait_page("Arhivă", c.TITLE)
    c.capture("M108")
    c.click("Copie a datelor")
    w.wait_page("Copie a datelor", c.TITLE, "Solicită o copie")
    c.click("Solicită o copie")
    c.dialog_button("Anulează")
    w.wait_page("Copie a datelor", c.TITLE, "Solicită o copie")
    require(read(REQUESTS)["items"] == requests, "Cerere de export înregistrată după anulare.")
    c.capture("M108-cancelled")
    c.back()

    c.step("M228 · recitirea stării active, fără operație de arhivare")
    w.wait_page("Arhivă", c.TITLE)
    c.click("Starea evenimentului")
    for name in ("M228", "M228-refreshed"):
        nodes = w.wait_page("Arhivare", c.TITLE, "Eveniment activ", "O persoană")
        require(any(n.get("text", "").startswith("Arhivarea evenimentului nu este disponibilă")
                    for n in nodes), "Lipsește limita serviciului de arhivare.")
        c.capture(name)
        if name == "M228":
            c.click("Verifică starea")
    c.click("Înapoi la exporturi")
    w.wait_page("Arhivă", c.TITLE)
    w.restore()
    active_event()
    require(participant() == guest_id and closing_task("completed") == completed
            and read(REQUESTS)["items"] == requests, "Date sau cereri modificate la încheiere.")
    w.assert_empty(owner, base)
    c.note("conference-closing", completed=2, guests=1, eligible=0, new_exports=0,
           archive_available=False, status="active")
    return completed
