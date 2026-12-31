"""M042 · lipsa conexiunii înainte de verificarea primei propuneri."""
from android_recovery_network import disconnected, retry_result


def saved_setup(c, owner, base, expected=None):
    def read(path):
        return c.qa.api._request(owner, base + path)

    draft = read("/onboarding")
    commercial = read("/dashboard")["commercial"]
    ledger = read("/budget")
    c.require(base == "/workspaces/" + draft["workspaceId"] and draft["status"] == "ready"
              and (expected is None or draft == expected)
              and draft["budget"]["currency"] == commercial["currency"] == "EUR"
              and draft["budget"]["budget"] == "12345.67"
              and draft["budget"]["priorities"] == ["Muzica"]
              and draft["budget"]["flexibility"] == "flexibil"
              and draft["planningPreferences"]["concern"] == "ziua"
              and draft["planningPreferences"]["aiLevel"] == "proactiv"
              and commercial["budget"]["configured"] is False
              and commercial["budget"]["targetTotalMinor"] == 1234567
              and ledger["plan"] is None and ledger["summary"] is None
              and ledger["items"] == ledger["categories"] == [],
              "M042 — estimarea, preferințele sau registrul nu corespund.")
    return draft


def before_generation(c, owner, base):
    """Disconnect before the GET that precedes the first POST, then require explicit consent again."""
    initial = saved_setup(c, owner, base)

    def empty(stage):
        saved_setup(c, owner, base, initial)
        for path in ("/plan-proposals", "/tasks"):
            c.require(c.qa.api._request(owner, base + path)["items"] == [],
                      "M042 — propunere sau sarcini premature.")
        c.note("first-check", phase=stage, unchanged=True, estimates=1, budgets=0, proposals=0, tasks=0)

    c.step("M042 · fără conexiune la prima generare")
    empty("initial")
    with disconnected(c):
        for command, name in (("Generează planul", "M042"), ("Încearcă din nou", "M042-first-retry")):
            c.click(command)
            nodes = retry_result(c) if name == "M042-first-retry" else c.screen("Planul nu e gata")
            c.require(any(n.get("text", "").startswith(c.TITLE + " · ") for n in nodes),
                      "M042 — alt eveniment după pierderea conexiunii.")
            c.controls("Încearcă din nou")
            c.capture(name)
            empty(name)
    c.step("M042 · revenire online înainte de prima generare")
    c.click("Încearcă din nou")
    c.screen("Propunerea de plan")
    c.controls("Generează planul")
    option = c.controls("Permite folosirea detaliilor evenimentului de către serviciul AI de planificare, dacă este disponibil")
    c.require(option.get("class") == "android.widget.CheckBox" and option.get("checked") == "false",
              "M042 — opțiunea pentru serviciul AI a fost activată la revenire.")
    c.capture("M042-first-online")
    empty("reconnected")
    return initial
