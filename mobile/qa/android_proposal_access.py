"""M016 · partner loses membership while the local proposal is in the background."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
from urllib.request import Request
import json
import secrets
from android_proposal_profiles import tasks, tap, ui


def run(runner, generate, *, applied=False):
    frame = "M017" if applied else "M016"
    c, qa, w, rotation, login = runner.c, runner.qa, runner.w, runner.rotation, runner.login
    local = c.local
    spec = spec_from_file_location("team", Path(__file__).with_name("android-studio-revocation.py"))
    team = module_from_spec(spec)
    spec.loader.exec_module(team)
    team.c, team.qa, team.local = c, qa, local
    w.installed_apk()
    ui.require(not qa.private_env(), "Mailpit local necesar.")
    with qa.private_api(journey=True):
        rotation.preflight(1055)
        login.qa.no_saved_session()
        host, port = rotation.API
        ui.require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                   "Instanță privată neidentificată.")
        address = "owner" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16)) as (owner, _, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (partner, user, initial), rotation.reverse(port):
            membership = None

            def invite(base):
                nonlocal membership
                membership, _ = team.invite(owner, partner, user, base, initial)
                return partner

            try:
                if applied:
                    base, label = generate(owner, partner, invite)
                    route = base + "/dashboard"
                    saved = qa.api._request(owner, route)
                    before = qa.api._request(owner, base + "/tasks")["items"]
                    ui.require(before and saved["nextBestAction"]["title"] == label, "Recomandare diferită.")
                    c.capture("M017-access-before")
                else:
                    base, proposal = generate(owner, invite)
                    route = base + "/plan-proposals/" + str(UUID(proposal["id"]))
                    saved = qa.api._request(owner, route)
                    before = []
                    label = next(t["title"] for t in list(tasks(saved))[:4] if not t["required"])
                    tap(c.controls(label).attrib)
                    ui.require(c.controls(label).get("checked") == "false", "Debifare nereușită.")
                    c.capture("M016-access-edit")
                c.step(frame + " · retragerea accesului în fundal")
                local.shell("input", "keyevent", "KEYCODE_HOME")
                c.sleep(2)
                ui.require(b"mStopped=true" in local.shell("dumpsys", "activity", login.roles.ENTRY),
                           "Aplicația este încă activă.")
                team.revoke(owner, partner, user, base, membership)
                with partner.open(Request(qa.api._BASE + route), timeout=12) as response:
                    payload = json.load(response)
                    ui.require(response.status == 403 and payload.get("code") == "FORBIDDEN"
                               and "data" not in payload, "Acces la propunere după revocare.")
                local.shell("am", "start", "-W", *login.roles.LAUNCH)

                def hidden(title):
                    nodes = c.screen(title)
                    ui.require(not rotation.fields(nodes) and not any(m in n.get(k, "") for n in nodes
                               for k in ("text", "content-desc") for m in (c.TITLE, label, "Sarcini selectate",
                               "Cu ce începeți?", "Aplică planul", "PLANUL TĂU", "Vezi locații")), "Propunere vizibilă după revocare.")

                hidden(team.DENIED)
                c.capture(frame + "-access-denied")
                c.click("Înapoi la evenimente")
                hidden(login.EMPTY)
                login.stop_localqa()
                c.launch()
                rotation.tap(login.welcome())
                hidden(login.EMPTY)
                c.capture(frame + "-access-restarted")
                c.click("Deconectare")
                login.welcome()
                login.qa.no_saved_session()
                after = qa.api._request(owner, route)
                unchanged = (after["nextBestAction"]["taskId"] == saved["nextBestAction"]["taskId"]
                             if applied else after == saved)
                ui.require(unchanged and qa.api._request(owner, base + "/tasks")["items"] == before,
                           "Propunere sau sarcini schimbate.")
                c.note("verified", status=403, restart=True, unchanged=True)
            except (Exception, SystemExit):
                c.failure_logout()
                raise
            finally:
                login.stop_localqa()
