"""M042 · Android Back before the runner restores its private API route."""


def back_offline(c, recovery):
    """Leave M042 offline. Call the returned function after the runner's finally."""
    retry = "Încearcă din nou"
    error = "Nu am putut încărca sumarul evenimentului."
    proposal = "Propunerea de plan"
    host, port = c.rotation.API
    c.require(host == "127.0.0.1" and port != 4000 and c.qa.api._BASE == f"http://{host}:{port}/api/v1"
              and c.local.PKG == "ro.sarbato.mobile.localqa" and c.local.SERIAL == "emulator-5580"
              and c.rotation.DEVICE_PORT == "tcp:4000", "M042 — instanța privată nu a fost identificată.")
    c.step("M042 · Înapoi din Android cât timp conexiunea lipsește")
    c.rotation.port_free()
    activity = c.rotation.activity()
    nodes = c.screen("Planul nu e gata")
    c.require(any(n.get("text", "").startswith(c.TITLE + " · ") for n in nodes),
              "M042 — alt eveniment înainte de ieșire.")
    c.back()

    def offline_home():
        # c.screen and w.wait_page intentionally reject this specific Home error.
        _, nodes = c.intents.wait_for(c.local, "TextView", error, timeout=24)
        texts = [n.get("text", "") for n in nodes]
        active = [n.get("text") for n in nodes if n.get("class") == "android.widget.Button"
                  and n.get("selected") == "true"]
        c.require(c.rotation.activity() == activity and active == ["Acasă"]
                  and all(texts.count(label) == 1 for label in (c.TITLE, error, retry))
                  and not {"Planul nu e gata", "Continuă manual", "Înapoi acasă", "PLANUL TĂU",
                           proposal, "Cu ce începeți?", "Aplică planul", "Am înțeles"}.intersection(texts)
                  and not any(row["title"] in texts for row in recovery.rows),
                  "M042 — revenire greșită sau date ale propunerii afișate fără conexiune.")
        button, = [n for n in nodes if n.get("text") == retry]
        c.require(button.get("class") == "android.widget.Button"
                  and button.get("clickable") == button.get("enabled") == "true",
                  "M042 — reîncercarea din Acasă este indisponibilă.")
        return button

    offline_home()
    c.rotation.port_free()
    c.capture("M042-back-offline")
    recovery.unchanged("back-offline")
    c.note("recovery-exit", via="android-back", offline=True, home=True, same_instance=True)

    def resume():
        c.step("M042 · reîncărcarea sumarului și redeschiderea propunerii după reconectare")
        routes = [line.split()[-2:] for line in c.local.adb("reverse", "--list").splitlines() if line.strip()]
        c.require(routes == [[c.rotation.DEVICE_PORT.encode(), f"tcp:{port}".encode()]],
                  "M042 — conexiunea privată inițială nu a revenit.")
        # Read the button again after reconnecting. Never tap stale coordinates.
        c.rotation.tap(offline_home())
        nodes = c.screen("PLANUL TĂU")
        texts = {n.get("text") for n in nodes}
        c.require(c.rotation.activity() == activity and {c.TITLE, proposal} <= texts
                  and not {error, retry, "Generează planul", "Aplică planul"}.intersection(texts),
                  "M042 — sumarul reîncărcat nu corespunde evenimentului.")
        card, = [n for n in nodes if n.get("class") == "android.widget.LinearLayout"
                 and n.get("clickable") == n.get("enabled") == "true"
                 and any(child.get("text") == proposal for child in n)]
        recovery.unchanged("back-online")
        c.capture("M042-back-online")
        c.note("recovery-home-retry", retries=1, same_instance=True, proposal_available=True)
        # The common runner checks M016's visible choices and the full document.
        c.rotation.tap(card)

    return resume
