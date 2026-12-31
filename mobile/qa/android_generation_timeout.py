"""M015 recovery after the phone misses the job's completion response."""
from android_generation_delay import slow_poll
from time import sleep


def exercise(c, qa, owner, base):
    require = c.rotation.require
    c.step("M015 · răspuns întârziat după finalizarea cererii")
    try:
        with slow_poll(c, qa, base, timeout=True) as (held, release):
            c.click("Generează planul")
            require(held.wait(20), "Nu există a doua citire.")
            nodes = c.screen("Pregătim planul")
            require(not any(n.get("text") == "Verifică starea" for n in nodes), "Acțiune manuală prematură.")
            c.capture("M015")
            sleep(6)
            nodes = c.rotation.snapshot()
            refresh, = [n for n in nodes if n.get("text") == "Verifică starea"]
            require(refresh.get("enabled") == "false" and any(n.get("text") == "Pregătim planul" for n in nodes),
                    "Verificarea trebuie să fie indisponibilă cât timp există o citire.")
            c.note("pending", refreshEnabled=False)
            c.capture("M015-delayed")
            c.screen("Planul nu e gata")
            c.capture("M042")
            release.set()
    finally:
        event, = qa.api._request(owner, "/workspaces")
        if base == "/workspaces/" + event["id"] and event["title"] == "Ana & Mihai":
            c.TITLE = event["title"]
    c.step("M015 · recuperarea propunerii existente")
    endpoint = base + "/plan-proposals"
    before, = qa.api._request(owner, endpoint)["items"]
    require(before["status"] == "ready_for_review", "Propunerea nu s-a încheiat.")
    c.click("Încearcă din nou")
    c.screen("Cu ce începeți?")
    c.capture("M015-recovered")
    require(qa.api._request(owner, endpoint)["items"] == [before] and
            not qa.api._request(owner, base + "/tasks")["items"], "Propunere înlocuită sau aplicată.")
    c.note("recovered", proposals=1, unchanged=True, applied=False)
    c.failure_logout()
    c.login.qa.no_saved_session()
