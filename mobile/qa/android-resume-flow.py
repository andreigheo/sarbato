#!/usr/bin/env python3
"""Choose every organizer type and resume the eight-section onboarding after two interruptions."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
def save_exit():
    # The complete native action in the top toolbar is above the scrolling
    # list's safe-center threshold. Locate it by role, text and bounds.
    node, _ = c.intents.wait_for(c.local, "Button", "Salvează și ieși")
    x, y = c.intents.center(node)
    require(node.get("clickable") == "true" and 250 < x < 500 and 20 <= y <= 110,
            "Butonul de ieșire nu este în antet.")
    c.rotation.tap(node)


def restore_setup(marker):
    runner.login.stop_localqa()
    c.launch()
    c.rotation.tap(runner.login.welcome())
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click(c.TITLE)
    w.wait_page(c.TITLE, marker)


def wedding_shortcuts(owner, base, saved, *, steps=1):
    require(steps in (1, 2), "Progres necunoscut.")
    frame, progress_text, label, people, models = (
        ("M022", "1 din 4 pași", "Reia de la locație", "Adaugă invitați", "Explorează modelele")
        if steps == 1 else
        ("M023", "Ai completat 2 din 4 pași", "Reia de la buget", "Lista de invitați", "Modele de invitații")
    )

    def unchanged():
        require(qa.api._request(owner, base + "/onboarding") == saved, "Progres modificat la consultare.")
        guests = qa.api._request(owner, base + "/guests")
        require(guests["items"] == [] and guests["summary"]["totalGuests"] ==
                guests["summary"]["totalHouseholds"] == 0, "Persoane sau grupuri create la consultare.")
        w.assert_empty(owner, base)

    def progress():
        nodes = w.wait_page(c.TITLE, "Continuă configurarea", progress_text, label)
        c.inspect_controls((people, models), nodes)
        unchanged()

    c.step(f"{frame} · lista goală și revenirea la progres")
    progress()
    c.click(people)
    w.wait_page(c.TITLE, "Invitați", "Pe cine inviți?", "Adaugă primul invitat")
    c.capture(f"{frame}-guests")
    c.back()
    progress()

    c.step(f"{frame} · biblioteca de nuntă fără alegerea unui model")
    favorites = qa.api._request(owner, "/me/invitation-favorites")["templateIds"]
    c.click(models)
    catalog = Path(__file__).resolve().parents[1] / "android/src/main/assets/catalog.json"
    count = sum(row["event"] in ("wedding", "all") for row in json.loads(catalog.read_text()))
    expected = "Un model" if count == 1 else (
        f"{count} modele" if count % 100 in range(1, 20) else f"{count} de modele")
    nodes = w.wait_page("Biblioteca de modele", "Nuntă", "Temă, stil și culoare", expected)
    require(any(n.get("content-desc") == "Salvează Fir de bujor" for n in nodes)
            and not any(n.get("text") == "Reîncarcă modelele salvate" for n in nodes),
            "Biblioteca nu s-a încărcat pentru nunta nouă.")
    c.capture(f"{frame}-models")
    c.back()
    progress()
    require(qa.api._request(owner, "/me/invitation-favorites")["templateIds"] == favorites,
            "Vizitarea bibliotecii a schimbat favoritele.")
    c.note("shortcuts-verified", guests=0, households=0, invitations=0, models=count)


def wedding_location(nodes):
    for label, town in (("Alege țara", "România"), ("Alege orașul", "Brașov")):
        button, = [n for n in nodes if n.get("content-desc") == label
                   and n.get("class") == "android.widget.ImageButton" and n.get("clickable") == "true"]
        c.rotation.tap(button)
        dialog = c.screen(label)
        options, = [n for n in dialog if n.get("class") == "android.widget.ListView"]
        row, = [n for n in options.iter("node") if n.get("text") == town]
        c.rotation.tap(row)
        nodes = c.screen("Locul și invitații")
    country, city, count = c.rotation.fields(nodes)
    require(country.get("text") == "România" and city.get("text") == "Brașov"
            and count.get("content-desc") == "Număr estimat de persoane", "Câmpuri de locație incorecte.")


def exercise(owner):
    c.sign_in()
    c.click("Creează un eveniment")
    c.screen("Ce organizezi?")
    options = ("Botez","Aniversare","Conferință","Eveniment corporate","Aniversare personală",
                   "Petrecere privată","Festival","Strângere de fonduri","Alt eveniment","Nuntă")
    if sys.argv[2:] in (["wedding"], ["first"], ["visual"]):
        options = ("Nuntă",)
    c.step("verificarea tipurilor de eveniment · " + str(len(options)))
    for option in options:
        if option in ("Aniversare personală","Petrecere privată","Festival","Strângere de fonduri","Alt eveniment"):
            c.click("Alt eveniment")
            dialog = [n for n in c.rotation.snapshot() if n.get("text") == option and
                      n.get("class") == "android.widget.CheckedTextView"]
            require(len(dialog) == 1,"Opțiune extinsă absentă.")
            c.rotation.tap(dialog[0])
        else:
            c.click(option)
        require(c.controls(option).get("checked") == "true","Tip nebifat.")
        c.click("Continuă")
        nodes = c.screen("Numele și data")
        c.controls("Primul partener" if option == "Nuntă" else "Organizator",editor=True)
        if option != "Nuntă":
            c.back()
            c.screen("Ce organizezi?")
            if option not in ("Botez","Aniversare","Conferință","Eveniment corporate"):
                c.click("Botez")
    require(qa.api._request(owner,"/workspaces") == [], "Eveniment creat înainte de confirmare.")
    c.step("nuntă, salvare și ieșire din primul pas")
    c.fill("Primul partener","AnaTest")
    c.fill("Al doilea partener","IonTest")
    c.fill("Titlul nunții",c.TITLE)
    unknown = c.controls("Încă nu știm data")
    if unknown.get("checked") != "true":
        c.rotation.tap(unknown)
    c.capture("M010")
    save_exit()
    w.wait_page("Evenimentele mele",c.TITLE)
    event, = qa.api._request(owner,"/workspaces")
    require(event["eventType"] == "wedding" and event["title"] == c.TITLE, "Tip sau titlu greșit.")
    base = "/workspaces/" + event["id"]
    saved = qa.api._request(owner,base + "/onboarding")
    require(saved["couple"]["partnerOne"] == "AnaTest" and saved["couple"]["partnerTwo"] == "IonTest"
            and saved["dateEvents"]["flexibleDate"], "Numele sau data s-au pierdut.")
    restore_setup("Reia de la locație")
    c.capture("M022")
    wedding = sys.argv[2:] in (["wedding"], ["first"])
    if wedding:
        wedding_shortcuts(owner, base, saved)
    c.click("Reia de la locație")
    nodes = c.screen("Locul și invitații")
    if sys.argv[2:] == ["first"]:
        c.capture("M022-resumed")
        require(qa.api._request(owner, base + "/onboarding") == saved, "Simpla reluare a modificat schița.")
        c.failure_logout()
        c.login.qa.no_saved_session()
        c.note("verified", unchanged=True, resumed=2)
        return
    if wedding:
        wedding_location(nodes)
    else:
        c.fill("Oraș","Brasov")
    c.capture("M011")
    save_exit()
    c.controls("Reia de la buget")
    restore_setup("Reia de la buget")
    c.capture("M023")
    c.click("Reia de la buget")
    c.screen("Bugetul și stilul")
    current = qa.api._request(owner,base + "/onboarding")
    require(current["version"] > saved["version"] and current["location"]["city"] == ("Brașov" if wedding else "Brasov")
            and (not wedding or current["location"]["country"] == "România")
            and current["couple"] == saved["couple"],"Reluare incorectă.")
    require(not qa.api._request(owner,base+"/guests")["items"],"Participanți generați din configurare.")
    w.assert_empty(owner,base)
    restore_setup("Reia de la buget")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele",c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise)
        if sys.argv[2:] == ["visual"]:
            print("PASS M022 și M023 · nunta reluată după fiecare dintre primii doi pași.")
        else:
            print("PASS M022 · reluare după primul pas." if sys.argv[2:] == ["first"] else "PASS tipuri, nuntă și reluare după doi pași.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL reluare", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
