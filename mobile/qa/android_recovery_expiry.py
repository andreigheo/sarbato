"""M042 · expirarea sesiunii Android în prim-plan, înainte de reîncercarea online."""
import re
from time import monotonic
from uuid import UUID

from android_proposal_profiles import PAGE, tasks


RECOVERY = "Planul nu e gata"
RETRY = "Încearcă din nou"
CARD = "Propunerea de plan"


def _sessions(qa, owner):
    rows = qa.api._request(owner, "/me/sessions")
    current, = [row for row in rows if row["current"] is True]
    mobile, = [row for row in rows if row["current"] is False]
    peer, target = str(UUID(current["id"])), str(UUID(mobile["id"]))
    qa.require(len(rows) == 2 and peer != target and "Android" in (mobile.get("userAgent") or ""),
               "M042 — sesiunea Android nu este identificată fără echivoc.")
    return peer, target


def _login(c, qa, activity, unchanged):
    local, rotation = c.local, c.rotation
    revoked = qa.recheck.revoked
    nodes = c.screen(revoked.TITLE)
    password, = rotation.fields(nodes)
    allowed = {"", "Sarbato", "Înapoi", revoked.TITLE, "Conectează-te din nou pentru a reveni la plan.",
               revoked.NAME, "TM", local.EMAIL, "Parolă", "Arată parola", qa.actions.LOGIN, revoked.SWITCH}
    qa.require(rotation.activity() == activity and password.get("password") == "true"
               and password.get("text") == "" and password.get("content-desc") == "Parolă"
               and {local.EMAIL, revoked.NAME, qa.actions.LOGIN, revoked.SWITCH} <= {n.get("text") for n in nodes}
               and all(" ".join(n.get(k, "").split()) in allowed
                       for n in nodes for k in ("text", "content-desc", "hint")),
               "M042 — date private vizibile sau reconectare incorectă.")
    c.login.qa.no_saved_session()
    unchanged()
    c.capture("M042-expiry-protected")
    c.note("recovery-expired", protected=True, sameActivity=True)
    local.type_at(*c.intents.center(password), local.PASSWORD)
    c.sleep(1.6)
    nodes = rotation.snapshot()
    masked, = rotation.fields(nodes)
    qa.require(masked.get("password") == "true" and
               masked.get("text") in {mask * len(local.PASSWORD) for mask in "•●*"},
               "M042 — parola nu este mascată.")
    rotation.tap(qa.actions.button(nodes, qa.actions.LOGIN))


def _resume(c):
    # La revenirea în Acasă deschidem doar propunerea deja existentă.
    deadline = monotonic() + 26
    while monotonic() < deadline:
        nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
        labels = {n.get("text") for n in nodes}
        if PAGE in labels:
            return "M016"
        if {c.TITLE, "PLANUL TĂU"} <= labels:
            c.capture("M042-expiry-home")
            c.click(CARD)
            return "Acasă"
        c.sleep(.3)
    raise AssertionError("M042 — reconectarea nu a readus evenimentul sau propunerea.")


def exercise(c, qa, owner, base, expected):
    c.step("M042 · revocarea sesiunii mobile fără părăsirea paginii")
    host, port = c.rotation.API
    qa.require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1"
               and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", c.local.EMAIL)
               and qa.api._request(owner, "/me")["user"]["email"] == c.local.EMAIL,
               "M042 — instanța privată sau contul de probă nu corespunde.")
    event, = qa.api._request(owner, "/workspaces")
    qa.require(base == "/workspaces/" + str(UUID(event["id"])) and event["title"] == c.TITLE
               and event["role"] == "couple_owner" and expected["status"] == "ready_for_review",
               "M042 — alt eveniment sau altă stare a propunerii.")
    route = base + "/plan-proposals/" + str(UUID(expected["id"]))
    saved = qa.api._request(owner, route)
    rows = list(tasks(saved))
    qa.require(saved["workspaceId"] == event["id"] and saved["version"] == expected["version"] and rows,
               "M042 — versiunea inițială nu corespunde.")

    def unchanged():
        qa.require(qa.api._request(owner, base + "/plan-proposals")["items"] == [expected]
                   and qa.api._request(owner, route) == saved
                   and not qa.api._request(owner, base + "/tasks")["items"],
                   "M042 — generare, editare sau aplicare neașteptată.")

    unchanged()
    peer, target = _sessions(qa, owner)
    activity = c.rotation.activity()
    nodes = c.screen(RECOVERY)
    qa.require(any(n.get("text", "").startswith(c.TITLE + " · ") for n in nodes),
               "M042 — alt eveniment înaintea revocării.")
    qa.api._request(owner, "/me/sessions/" + target, method="DELETE", expected=204,
                    csrf=qa.workspace.csrf(owner))
    remaining, = qa.api._request(owner, "/me/sessions")
    qa.require(remaining["id"] == peer and remaining["current"] is True and c.rotation.activity() == activity,
               "M042 — revocarea în prim-plan nu s-a confirmat.")
    c.rotation.tap(qa.actions.button(c.screen(RECOVERY), RETRY))
    _login(c, qa, activity, unchanged)
    via = _resume(c)
    returned = c.screen(PAGE)
    current, replacement = _sessions(qa, owner)
    summary = f"Sarcini selectate · {sum(row['included'] for row in rows)} din {len(rows)}"
    qa.require(current == peer and replacement != target and any(n.get("text") == summary for n in returned)
               and any(n.get("class") == "android.widget.CheckBox" and n.get("text") == rows[0]["title"]
                       and n.get("checked") == str(rows[0]["included"]).lower() for n in returned),
               "M042 — sesiune nouă sau selecție inițială neconfirmată.")
    c.capture("M042-expiry-return")
    unchanged()
    c.note("recovery-reauthenticated", via=via, replaced=True, unchanged=True, proposals=1, tasks=0)
