#!/usr/bin/env python3
"""Private M025 guest actions. No external intent, browser, call, delivery or RSVP."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("links_options", Path(__file__).with_name("android-guest-options-flow.py"))
options = module_from_spec(spec)
spec.loader.exec_module(options)
g = options.g
c, w, qa, login, require = g.c, g.workspace, g.qa, g.login, g.require
g.HEIGHT, g.ILLUSTRATED = 1055, True
QUESTION = "Unde găsesc ecusonul?"
ANSWER = "La recepția de test, la intrare."
PLACE = "Sala de test, intrarea B"
REGISTRY = "Vezi lista de cadouri"
DIALOG = "Deschizi altă aplicație?"
ACTIONS = (
    ("contact", "Deschide numărul în telefon", "Vei putea apela 0000000000 din aplicația Telefon."),
    ("map", "Vezi pe hartă", "Aplicația de hărți va primi destinația " + PLACE + "."),
    ("gifts", REGISTRY, "Vei deschide un link extern către cadouri.example.test."),
    ("video", "Deschide videoclipul", "Vei deschide un link extern către video.example.test."),
)


def section(kind, **content):
    return dict(id=kind, type=kind, visible=True, content=content)


SECTIONS = [
    section("faq", title="Întrebări frecvente", items=[dict(question=QUESTION, answer=ANSWER)]),
    section("contact", title="Contact", name="Echipa Test", phone="000 000 0000"),
    section("locations", title="Locații", items=[dict(name="Atelier", address=PLACE)]),
    section("registry", title="Cadouri", buttonLabel=REGISTRY, url="https://cadouri.example.test/lista"),
    section("custom", blockKind="video", title="Film de test", url="https://video.example.test/clip"),
]


def publish(owner, base, site):
    require(site["workspaceId"] == base.split("/")[-1] and site["status"] == "draft"
            and site["accessPolicy"] == "token_only" and site["published"] is None,
            "Se acceptă numai invitația sintetică privată.")
    hero, = site["draft"]["document"]["sections"]
    require(hero["type"] == "hero" and hero["content"]["names"] == c.TITLE, "Copertă neașteptată.")
    data = dict(slug=site["slug"], accessPolicy="TOKEN_ONLY", defaultLanguage="ro", availableLanguages=["ro"],
                document=dict(sections=[hero, *SECTIONS]), settings=site["draft"]["settings"])
    updated = options.write(owner, base, "/invitation-site/draft", data, "PUT", site["version"])
    require(updated["id"] == site["id"] and updated["accessPolicy"] == "token_only"
            and updated["published"] is None and updated["version"] == site["version"] + 1
            and updated["draft"]["document"] == data["document"], "Schița de test nu corespunde.")
    saved = options.write(owner, base, "/invitation-site/publish", {}, version=updated["version"])
    require(saved["accessPolicy"] == "token_only" and saved["published"]["id"] == updated["draft"]["id"]
            and saved["published"]["document"] == data["document"], "Versiune publicată diferită.")
    return saved


def check_state(owner, base, household, people, recipient, version, link):
    site = qa.api._request(owner, base + "/invitation-site")
    require(site["status"] == "published" and site["accessPolicy"] == "token_only"
            and site["published"]["id"] == version and not qa.api._request(owner, base + "/campaigns")["items"],
            "Publicarea sau distribuirea s-a schimbat.")
    row, = qa.api._request(owner, base + "/invitation-recipients")["items"]
    require(row["id"] == recipient and row["householdId"] == household
            and row["invitationVersionId"] == version, "Destinatar neașteptat.")
    dashboard = qa.api._request(owner, base + "/rsvp-dashboard")
    group, = dashboard["items"]
    event, = dashboard["events"]
    require(group["householdId"] == household and group["submission"] is None
            and {m["guestId"] for m in group["members"]} == set(people)
            and all(m["responses"] == [dict(eventId=event["id"], attendance=None)]
                    for m in group["members"]), "Răspuns înregistrat la organizator.")
    public = g.public_read(link, "rsvp/bootstrap")
    state = public["rsvp"]
    require(public["household"]["id"] == household and state["version"] == 1
            and state["submissionId"] is None and not state["responses"], "Formularul invitatului s-a schimbat.")
    c.note("verified", private=True, responses=0, campaigns=0)


def button(label):
    node = c.controls(label)
    require(node.get("class") == "android.widget.Button" and node.get("clickable") == "true",
            "Controlul invitatului nu este un buton.")
    return node


def faq():
    g.step("întrebare pliată, extinsă și repliată")
    question = button(QUESTION)
    # Ensure that the area below the question is in the viewport when checking visibility.
    if c.intents.center(question)[1] > 660:
        c.local.shell("input", "swipe", "482", "800", "482", "475", "650")
        c.sleep(.45)
        question = button(QUESTION)
    require(c.intents.center(question)[1] <= 700 and ANSWER not in options.labels(), "Răspuns deja vizibil.")
    g.capture("faq-closed")
    c.rotation.tap(question)
    c.controls(ANSWER)
    require(QUESTION in options.labels(), "Întrebarea nu mai este vizibilă.")
    g.capture("faq-open")
    c.rotation.tap(button(QUESTION))
    button(QUESTION)
    require(ANSWER not in options.labels(), "Răspunsul a rămas deschis.")


def cancel_action(name, label, expected):
    g.step("confirmare și anulare · " + name)
    c.rotation.tap(button(label))
    node, nodes = c.intents.wait_for(c.local, "Button", "Renunță", timeout=12)
    # Only the negative Android action can be tapped. Even if the text differs,
    # dismiss the dialog before reporting the discrepancy.
    require(node.get("resource-id") == "android:id/button2" and node.get("clickable") == "true",
            "Anularea nu este acțiunea negativă a dialogului.")
    try:
        labels = {n.get("text", "") for n in nodes}
        require(DIALOG in labels and expected in labels and any(
            n.get("resource-id") == "android:id/button1" and n.get("text", "").casefold() == "deschide"
            for n in nodes), "Destinația nu corespunde acțiunii.")
        require(not any("://" in value or "token=" in value or "@" in value for value in labels),
                "Dialogul conține date private.")
        g.capture(name + "-confirm")
    finally:
        c.rotation.tap(node)
    button(label)
    require(DIALOG not in options.labels(), "Dialogul este încă deschis.")
    c.note("cancelled", action=name)


def exercise(owner):
    fixture = g.fixture(owner, publish=publish)
    base, household, _, _, version, link = fixture
    before = g.public_read(link, "invitation")
    invitation = before["invitation"]
    require(before["household"]["id"] == household and invitation["baseVersionId"] == version
            and invitation["settings"]["template"] == "bujor" and invitation["document"]["sections"][1:] == SECTIONS,
            "Invitația pentru grup diferă de versiunea organizatorului.")
    check_state(owner, *fixture)
    g.step("M025 · deschidere fără cont")
    g.share.private_share(link)
    c.screen("Pentru " + g.GROUP)
    c.controls(c.TITLE)
    g.capture("M025")
    faq()
    for action in ACTIONS:
        cancel_action(*action)
    c.controls("Confirmă prezența")
    check_state(owner, *fixture)
    after = g.public_read(link, "invitation")
    require(after["invitation"] == invitation and after["interaction"]["invitationOpenedAt"]
            and after["interaction"]["lastAccessedAt"], "Versiune schimbată sau deschidere neînregistrată.")
    login.qa.no_saved_session()


def run():
    w.installed_apk()
    require(g.share.PKG == c.local.PKG and g.share.local.SERIAL == c.local.SERIAL, "Expeditor QA incorect.")
    with qa.private_api(journey=True):
        c.rotation.preflight(g.HEIGHT)
        login.qa.no_saved_session()
        host, port = c.rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(c.local.EMAIL, c.local.PASSWORD) as (owner, _, messages), c.rotation.reverse(port):
            try:
                exercise(owner)
                require(qa.inbox(c.local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M025 · întrebări, contact, hartă, cadouri și videoclip, fără deschidere externă sau RSVP.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL invitație", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
