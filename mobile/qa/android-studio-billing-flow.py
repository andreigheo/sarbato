#!/usr/bin/env python3
"""G19. Studio → billing → Studio with an unsaved cover and a real private PRO → FREE refresh."""
from contextlib import ExitStack, contextmanager, nullcontext
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


studio = load("android-studio-plan-flow")
billing = load("android-billing-selection-flow")
runner, model, c, w, qa, require = studio.runner, studio.model, studio.c, studio.w, studio.qa, studio.require
billing.c, billing.w, billing.qa = c, w, qa
HEIGHT = 1281
LOCAL = "AtelierLocal"
SAVED, DIRTY = "Schiță salvată", "Modificări nesalvate"
RECOVERY = "Schița este păstrată pe acest telefon."
BENEFITS = "Pachet Pro"
UNAVAILABLE = "Generarea grafică nu este disponibilă în acest atelier."
DISABLED = "Plățile online nu sunt disponibile acum."


@contextmanager
def temporary_pro(owner, base):
    # The standard fixture expires quickly at creation. Scope its cleanup to
    # the first visit so a second server read can observe the real downgrade.
    original = runner.current_fixture
    with ExitStack() as plan:
        try:
            runner.current_fixture = original[0], original[1], plan
            runner.test_plan(owner, base, "PRO")
        finally:
            runner.current_fixture = original
        yield


def audit(owner, base, expected):
    value = qa.api._request(owner, base + "/billing")
    bootstrap = qa.api._request(owner, base + "/bootstrap")
    grants = set(bootstrap["membership"]["capabilities"])
    require(base == "/workspaces/" + bootstrap["workspace"]["id"]
            and {"workspace.billing.read", "workspace.billing.manage", "invitation.read", "invitation.write"} <= grants
            and ("risk.write" in grants) == (expected == "PRO"), "Drepturi diferite de pachetul curent.")
    require(value["provider"] == "disabled" and value["checkoutAvailable"] is False
            and value["portalAvailable"] is False and value["clientToken"] is None
            and all(pack["checkoutAvailable"] is False for pack in value["messageCreditPacks"])
            and not value["transactions"] and value["messageCredits"]["purchased"] == 0,
            "Furnizor de plată activ sau istoric neașteptat.")
    subscription = value["subscription"]
    plan, = [p for p in value["plans"] if p["key"] == expected]
    require(subscription["plan"] == bootstrap["subscription"]["plan"] == expected
            and subscription["status"] == ("ACTIVE" if expected == "PRO" else "FREE")
            and subscription["entitlements"] == plan["entitlements"]
            and subscription["entitlements"]["INVITATION_STUDIO"] is True
            and value["messageCredits"]["planAllowance"] == plan["entitlements"]["MESSAGING_CREDITS"],
            "Abonamentul sau dreptul de reluare nu corespunde.")
    # Nest resets included credits to zero on downgrade, even though the
    # catalogue still describes the initial allowance of a new free account.
    credits = value["messageCredits"]
    require(credits["included"] == credits["available"] == (credits["planAllowance"] if expected == "PRO" else 0),
            "Soldul nu reflectă schimbarea de plan.")
    c.note("billing", plan=expected, available=credits["available"], transactions=0, provider="disabled")
    return value


def editor_billing(active, pro):
    c.click(studio.WORKSHOP)
    w.wait_page(studio.WORKSHOP, studio.DISABLED, studio.MANUAL)
    c.click("Pro este activ · vezi beneficiile" if active else "Vezi pachetul Pro")
    nodes = w.wait_page(BENEFITS, c.TITLE)
    require(any(n.get("text") == "Pro este activ" for n in nodes) == active, "Starea Pro afișată este depășită.")
    c.capture("benefits-" + ("pro" if active else "free"), HEIGHT)
    action = "Deschide abonamentul" if active else "Vezi prețul și opțiunile"
    c.inspect_controls([*("✓  " + item for item in pro["features"]), UNAVAILABLE, action], nodes)
    c.click(action)
    billing.overview()


def verification(account):
    plan, = [p for p in account["plans"] if p["key"] == account["subscription"]["plan"]]
    nodes = w.wait_page(billing.VERIFY, "Starea abonamentului", c.TITLE, "Pachetul actual · " + plan["name"])
    require(not any(n.get("text") in ("Pachetul este activ", "Plată înregistrată", "Plata a fost anulată")
                    for n in nodes), "Rezultat de plată inventat.")
    c.inspect_controls(("Credite disponibile · " + str(account["messageCredits"]["available"]),
                        "Cumpărate · 0", RECOVERY, "Verifică din nou", "Înapoi în editor"), nodes)


def recover():
    nodes = w.wait_page("Schiță nesalvată", c.TITLE)
    c.inspect_controls(("Vezi copia locală", "Vezi versiunea de pe server", "Continuă editarea"), nodes)
    c.click("Continuă editarea")
    c.screen(DIRTY)
    c.controls(LOCAL)


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner, dated=True)
    billing.snapshot(owner, base)
    w.assert_empty(owner, base)
    free_only = sys.argv[2:] == ["free"]
    with nullcontext() if free_only else temporary_pro(owner, base):
        account = billing.snapshot(owner, base) if free_only else audit(owner, base, "PRO")
        pro, = [p for p in account["plans"] if p["key"] == "PRO"]
        payload = dict(slug="qa-billing-" + uuid4().hex, accessPolicy="TOKEN_ONLY", defaultLanguage="ro",
                       availableLanguages=["ro"], settings=dict(template="bujor"),
                       document=dict(sections=[dict(id="hero", type="hero", visible=True, title="Copertă",
                                                    content=dict(names=c.TITLE))]))
        qa.api._request(owner, base + model.SITE + "/draft", method="PUT", body=payload, csrf=qa.workspace.csrf(owner))
        initial = model.draft(owner, base, 1)
        require(initial["draft"]["document"] == payload["document"], "Copertă inițială diferită.")
        c.step("M277 · editare locală pe Gratuit" if free_only else "M235–237 · abonament Pro temporar și modificare exclusiv pe telefon")
        model.enter_studio()
        c.screen(SAVED)
        c.click("Copertă")
        w.wait_page("Copertă", "Numele secțiunii")
        c.fill("Subtitlu", LOCAL)
        c.click("Aplică modificările")
        c.screen(DIRTY)
        c.controls(LOCAL)
        if not free_only:
            editor_billing(True, pro)
            c.click("Verifică starea plății")
            verification(account)
            c.capture("M278-pro", HEIGHT)
            require(model.draft(owner, base, 1) == initial, "Modificarea locală a fost trimisă la server.")

    if free_only:
        free = before = billing.snapshot(owner, base)
    else:
        c.step("M278 · recitirea accesului după încheierea planului temporar, fără tranzacții")
        free = audit(owner, base, "FREE")
        before = billing.snapshot(owner, base)
        c.click("Verifică din nou")
        verification(free)
        c.capture("M278", HEIGHT)
        c.click("Înapoi în editor")
        recover()
        require(model.draft(owner, base, 1) == initial, "Revenirea din verificare a salvat automat schița.")

    c.step("M277 · alegerea Pro din Studio cu plățile dezactivate")
    editor_billing(False, pro)
    major, minor = divmod(pro["amountMinor"], 100)
    price = f'{major},{minor:02d} {pro["currency"]} pe lună'
    label = pro["name"] + " · " + price
    c.click(label)
    nodes = w.wait_page(billing.SELECT, RECOVERY, "Confirmă pachetul", pro["name"], price, c.TITLE)
    c.capture("M277", HEIGHT)
    c.inspect_controls(("Participanți · " + str(free["usage"]["MAX_GUESTS"]["used"]), pro["description"],
                        "Generarea grafică nu este disponibilă în acest atelier, inclusiv cu Pro.",
                        DISABLED, "Renunță"), nodes)
    c.step("M279 · abandon înainte de checkout, reluare după HOME")
    c.click("Renunță")

    def abandoned():
        visible = w.wait_page(billing.ABANDON, "Ai renunțat la plată",
                              "Pentru această alegere nu am deschis pagina de plată.", RECOVERY, label, c.TITLE)
        c.inspect_controls(("Vezi pachetul ales", "Continuă manual"), visible)

    abandoned()
    c.capture("M279", HEIGHT)
    billing.resume()
    abandoned()
    c.capture("M279-restored", HEIGHT)
    require(billing.snapshot(owner, base) == before and model.draft(owner, base, 1) == initial,
            "Abandonul a modificat abonamentul, consumul sau schița.")
    c.click("Continuă manual")
    recover()
    c.capture("manual", HEIGHT)
    c.step("Recuperare la rece și salvare explicită după verificarea abonamentului")
    model.enter_studio()
    recover()
    require(model.draft(owner, base, 1) == initial, "Reluarea la rece a suprascris documentul.")
    c.click("Salvează schița")
    c.screen(SAVED)
    saved = model.draft(owner, base, 2)
    hero, = saved["draft"]["document"]["sections"]
    require(saved["id"] == initial["id"] and saved["version"] == initial["version"] + 1
            and hero["id"] == "hero" and hero["content"]["names"] == c.TITLE and hero["content"]["subtitle"] == LOCAL
            and saved["draft"]["settings"] == initial["draft"]["settings"] and not saved["publishedAt"],
            "Schiță greșită după revenirea la editare.")
    require(billing.snapshot(owner, base) == before and not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"],
            "Modificare neașteptată a consumului, tranzacțiilor sau distribuirii.")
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
        print("PASS Studio · abandon și reluare pe Gratuit fără checkout." if sys.argv[2:] == ["free"] else
              "PASS Studio și abonament · recitire Pro/Gratuit, abandon și reluare fără checkout.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL Studio și abonament", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
