#!/usr/bin/env python3
"""G20 access regression against the private launch API. No invitation or report writes."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.error import HTTPError
from urllib.request import Request

sys.dont_write_bytecode = True
spec = spec_from_file_location("beta_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, login, local, require = runner.c, runner.w, runner.qa, runner.login, runner.local, runner.require


def retired(owner):
    # apps/api/test/openapi.spec.ts requires these routes to be absent.
    # A changed release needs its own positive fixture. Never seed a grant here.
    for path in ("/beta/status", "/beta/feedback"):
        url = qa.api._BASE + path
        try:
            result = owner.open(Request(url), timeout=12)
        except HTTPError as error:
            result = error
        with result as response:
            require(response.geturl() == url and response.status == 404,
                    "Contractul beta s-a schimbat. Verifică accesul înainte de a continua.")
            c.note("retired", route=path, status=response.status)


def check_settings():
    w.enter_more()
    c.click("Setări și cont")
    top = w.wait_page("Setări și cont", "Profil", "Preferințe")
    c.controls("Deconectare")
    bottom = [n for n in local.snapshot() if n.get("package") == local.PKG]
    labels = [n.get("text", "").strip() for n in bottom]
    require("Sesiuni active" in labels and "Deconectare" in labels, "Secțiunea cont nu este vizibilă.")
    for node in top + bottom:
        for value in (node.get("text", ""), node.get("content-desc", "")):
            require("beta" not in value.casefold() and "Codul invitației" not in value,
                    "Opțiunea beta este vizibilă fără acces.")
    require(not any("@" in value or "://" in value for value in labels)
            and not runner.rotation.fields(bottom), "Captură oprită din motive de confidențialitate.")
    c.note("hidden", controlsChecked=["Sesiuni active", "Deconectare"])


def exercise(owner):
    c.step("contract beta retras în NestJS local")
    c.sign_in()
    retired(owner)
    base, _ = w.prepare(owner)
    w.restore()
    c.step("setări fără acces la programul beta")
    check_settings()
    c.capture("01-settings-without-beta")
    c.back()
    w.more()
    c.step("restricția persistă după repornire")
    w.restore()
    check_settings()
    retired(owner)
    w.assert_empty(owner, base)
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise)
        print("PASS G20 acces indisponibil, setări, repornire și deconectare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL G20", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
