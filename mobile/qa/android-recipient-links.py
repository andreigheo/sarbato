#!/usr/bin/env python3
"""M172–174. Android-only sharing previews on one fresh TOKEN_ONLY conference."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("recipient_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require


def helper(name):
    spec = spec_from_file_location(name, Path(__file__).with_name("android-" + name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    # Share the private Nest instance. The standard guest fixture would also issue a MANUAL grant.
    module.qa = qa
    return module


distribution = helper("distribution-flow")
write = helper("guest-options-flow").write
HEIGHT = 1056
GROUP = "Grupul Albastru"
FIELD, NOTE = "Mesaj pentru destinatar", "BunVenitLaForum"
SHARE = "Distribuie mesajul"
SHOW = "Arată codul QR"
QR = "Cod QR privat pentru " + GROUP
UNOPENED = "Fără acces înregistrat · Versiune principală"


def prepare(owner):
    require(not qa.api._request(owner, "/workspaces") and not qa.inbox(distribution.ADDRESS),
            "Contul sau adresa sintetică sunt deja folosite.")
    base, grants = w.prepare(owner, dated=True)
    require({"invitation.manage_recipients", "invitation.read", "campaign.read", "rsvp.read"} <= grants,
            "Drepturi incomplete.")
    w.assert_empty(owner, base)
    form = write(owner, base, "/rsvp-form", dict(config=dict(deadline=None, languages=["ro"],
                 attendanceEnabled=True, perEventAttendance=True, allowEdits=True, plusOneQuestion=False,
                 menuSelection=False, allergyCollection=False, accessibilityCollection=False,
                 transportQuestion=False, accommodationQuestion=False, guestMessage=False)), "PUT")
    write(owner, base, "/rsvp-form/publish", {}, version=form["version"])
    hero = dict(id="hero", type="hero", title="Copertă", visible=True, content=dict(names=c.TITLE))
    draft = write(owner, base, "/invitation-site/draft", dict(slug="qa-share-" + uuid4().hex,
                  accessPolicy="TOKEN_ONLY", defaultLanguage="ro", availableLanguages=["ro"],
                  document=dict(sections=[hero]), settings=dict(template="bujor")), "PUT")
    require(draft["accessPolicy"] == "token_only" and draft["workspaceId"] == base.split("/")[-1]
            and draft["published"] is None, "Invitația pregătită nu este privată.")
    site = write(owner, base, "/invitation-site/publish", {}, version=draft["version"])
    version = str(UUID(site["published"]["id"]))
    require(site.pop("publication")["recipientCount"] == 0, "Destinatari existenți înainte de pregătire.")
    require(site["accessPolicy"] == "token_only" and site["id"] == draft["id"]
            and version == draft["draft"]["id"], "Versiune publicată neașteptată.")
    recipient, household = distribution.add_addressed_group(owner, base, version)

    def verify(qr=False):
        def read(path):
            return qa.api._request(owner, base + path)
        result = read("/invitation-recipients")
        row, = result["items"]
        require(result["nextCursor"] is None and row["id"] == recipient and row["householdId"] == household
                and row["householdName"] == GROUP and row["guestId"] is None
                and row["invitationSiteId"] == site["id"] and row["invitationVersionId"] == version
                and row["invitationVariantId"] is None and row["status"] == "ready"
                and all(row[k] is None for k in ("openedAt", "lastAccessedAt", "rsvpCompletedAt")),
                "Destinatar, acces sau stare de livrare neașteptată.")
        links = row["activeLinks"]
        if qr:
            grant, = links
            require(set(grant) == {"channel", "createdAt"} and grant["channel"] == "QR" and grant["createdAt"],
                    "Accesul QR nu aparține exclusiv grupului selectat.")
        else:
            require(links == [], "Un canal a fost creat înainte de confirmare.")
        group, = read("/rsvp-dashboard")["items"]
        require(group["householdId"] == household and len(group["members"]) == 1 and group["submission"] is None
                and not read("/campaigns")["items"] and read("/invitation-site") == site
                and not qa.inbox(distribution.ADDRESS), "Răspuns, campanie, publicare sau email neașteptat.")
        c.note("recipient", qr=qr, status="ready", opened=False, responses=0, campaigns=0)
        return row

    return verify


def safe(nodes):
    # No URL, code or UI tree is ever written to the evidence directory.
    require(not any(re.search(r"https?://|token=|[A-Za-z0-9_-]{43,}", n.get(key, ""), re.I)
                    for n in nodes for key in ("text", "content-desc")), "Date private în interfață.")


def cancel(title, positive, *details):
    nodes = c.screen("Anulează", "Button")
    safe(nodes)
    texts = [n.get("text", "") for n in nodes]
    require(title in texts and all(any(value in text for text in texts) for value in details)
            and any(n.get("resource-id") == "android:id/button1" and
                    n.get("text", "").casefold() == positive.casefold() for n in nodes),
            "Destinatar sau confirmare incorectă.")
    c.dialog_button("Anulează")


def restart():
    runner.login.stop_localqa()
    c.launch()
    c.rotation.tap(runner.login.welcome())
    w.wait_page("Evenimentele mele", c.TITLE)


def recipient_list():
    restart()
    c.click(c.TITLE)
    c.controls("PLANUL TĂU")
    w.enter_more()
    c.click("Destinatari și răspunsuri")
    w.wait_page("Distribuire", "Invitație publicată · v1")
    c.click("Destinatari și linkuri")
    w.wait_page("Destinatari", GROUP, UNOPENED)


def detail():
    nodes = w.wait_page("Distribuie", GROUP, "Link personal")
    safe(nodes)
    require(not any(n.get("content-desc") == QR for n in nodes), "Cod QR vizibil în pagina de distribuire.")
    return nodes


def secure():
    # Keep only window headers and flags in memory, scoped to the focused activity.
    windows = c.local.shell("dumpsys window windows | grep -E 'Window #[0-9]+ Window|[[:space:]]fl='")
    blocks = re.split(rb"(?m)^\s*Window #\d+ Window\{", windows)[1:]
    focus = c.local.shell("dumpsys window | grep 'mCurrentFocus=Window{'")
    key = re.search(rb"mCurrentFocus=Window\{([^}\n]+)", focus)
    require(key and c.local.PKG.encode() in key[1] and b"EntryActivity" in key[1], "Altă fereastră activă.")
    block, = [b for b in blocks if b.startswith(key[1] + b"}")]
    flags = re.search(rb"\bfl=([^\n}]*)", block)
    require(flags, "Atribute indisponibile.")
    mask = re.match(rb"0x([0-9a-fA-F]+)", flags[1])
    require(re.search(rb"\bSECURE\b", flags[1]) or (mask and int(mask[1], 16) & 0x2000),
            "Fereastra cu codul QR nu are FLAG_SECURE.")


def show_qr():
    c.click(SHOW)
    c.screen("Afișezi codul QR?")
    c.dialog_button("Afișează")
    nodes = w.wait_page("Cod QR", GROUP)
    safe(nodes)
    image, = [n for n in nodes if n.get("content-desc") == QR and n.get("class") == "android.widget.ImageView"]
    x, y, right, bottom = map(int, re.findall(r"-?\d+", image.get("bounds")))
    require(0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT and min(right - x, bottom - y) >= 180
            and image.get("clickable") == "false", "Imagine QR inaccesibilă sau interactivă.")
    secure()
    c.note("M174", secure=True, width=right-x, height=bottom-y, accessibility=True)
    c.inspect_controls(("Arată codul doar persoanelor invitate în acest grup.", "Descarcă imaginea",
                        "Ascunde codul"), nodes)


def exercise(owner):
    c.sign_in()
    verify = prepare(owner)
    initial = verify()
    c.step("M172 · verificarea grupului")
    recipient_list()
    c.click(GROUP)
    nodes = detail()
    require(verify() == initial, "Simpla deschidere a creat acces.")
    if not qr_only:
        exercise_messages(nodes, verify, initial)
    exercise_qr(verify, initial)


def exercise_messages(nodes, verify, initial):
    c.capture("M172", HEIGHT)
    c.inspect_controls(("Invitație publicată", "Copiază linkul", "WhatsApp", "Email", SHOW, SHARE), nodes)
    c.click("Copiază linkul")
    cancel("Copiază linkul", "Continuă", GROUP, "Linkul privat va fi copiat în clipboard.")
    require(verify() == initial, "Anularea copierii a modificat destinatarul.")

    c.step("M173 · editare și anularea fiecărei distribuiri")
    c.click("WhatsApp")
    w.wait_page("Mesaj", GROUP, "Către")
    old = "Te invităm la " + c.TITLE + "!"
    field = c.controls(FIELD, editor=True)
    require(field.get("text") == old, "Mesaj inițial diferit.")
    c.rotation.tap(field)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(old)))
    c.fill(FIELD, NOTE)
    nodes = c.rotation.snapshot()
    safe(nodes)
    require(not any(n.get("content-desc") == QR for n in nodes) and verify() == initial,
            "Acces generat în editorul de mesaj.")
    c.capture("M173", HEIGHT)
    c.inspect_controls(("Link personal", "Tu confirmi trimiterea în WhatsApp.",
                        "Linkul personal se adaugă automat. Deschiderea aplicației nu confirmă livrarea."), nodes)
    for action in ("Deschide WhatsApp", "Deschide aplicația de email", SHARE):
        if action == "Deschide aplicația de email":
            c.click("Email")
        if action == SHARE:
            c.back()
            detail()
            c.click(SHARE)
            w.wait_page("Mesaj", GROUP, "Către")
        require(c.controls(FIELD, editor=True).get("text") == NOTE, "Mesajul editat nu s-a păstrat.")
        c.click(action)
        cancel(action, "Continuă", GROUP, NOTE, "Linkul personal va fi adăugat la final.")
        require(c.controls(FIELD, editor=True).get("text") == NOTE and verify() == initial,
                "Destinatar sau mesaj schimbat după anulare.")
    c.back()
    detail()


def exercise_qr(verify, initial):
    c.step("M174 · anulare înainte de generare, acces QR fără export și reutilizare")
    c.click(SHOW)
    cancel("Afișezi codul QR?", "Afișează", GROUP)
    require(verify() == initial, "Anularea afișării a generat deja acces.")
    show_qr()
    generated = verify(qr=True)
    require(dict(generated, activeLinks=[]) == initial, "Generarea a modificat alte date.")
    c.click("Descarcă imaginea")
    cancel("Salvezi codul QR?", "Salvează", GROUP)
    c.click("Ascunde codul")
    detail()
    show_qr()
    c.back()
    detail()
    require(verify(qr=True) == generated, "Al doilea acces a înlocuit codul sau a înregistrat o livrare.")

    c.step("M174 · recitire după repornire")
    recipient_list()
    require(verify(qr=True) == generated, "Starea QR diferă după repornire.")
    restart()
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    qr_only = sys.argv[2:] == ["qr"]
    if len(sys.argv) != 2 and not qr_only:
        sys.exit("android-recipient-links.py OUTPUT [qr]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS", "M174" if qr_only else "M172–174", "· un singur acces QR, fără livrare, export sau acces de invitat.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M172–174", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
