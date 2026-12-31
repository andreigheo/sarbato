"""M042 → M016 · cancel once, discard local edits, then reopen after a cold start."""

PAGE = "Cu ce începeți?"
ADDED = "DecorTemporarQA"
QUESTION = "Renunți la modificări?"
DETAIL = "Pentru a salva selecția fără să aplici planul, alege „Decid mai târziu”."


def exercise(c, w, recovery):
    rows = recovery.rows
    c.require(recovery.draft["id"] == recovery.saved["onboardingDraftId"]
              and recovery.draft["version"] == recovery.saved["onboardingVersion"]
              and not any(row["title"] == ADDED for row in rows),
              "M042 — schiță diferită sau titlu de probă deja folosit.")
    # Keep the original list collapsed. The extra local row appears after the four visible choices.
    optional = next((row for row in rows[:4] if row["included"] and not row["required"]), None)
    c.require(optional is not None, "M042 — lipsește o sarcină opțională selectată în primele patru.")
    title = optional["title"]

    def check_local(stage):
        nodes = c.screen(PAGE)
        expected = [(row["title"], str(row["included"] and row["id"] != optional["id"]).lower())
                    for row in rows[:4]]
        expected.append((ADDED, "true"))
        actual = [(node.get("text"), node.get("checked")) for node in nodes
                  if node.get("class") == "android.widget.CheckBox"]
        summary = f"Sarcini selectate · {len(recovery.selected)} din {len(rows) + 1}"
        c.require(actual == expected and any(node.get("text") == summary for node in nodes),
                  "M042 — rândul local, selecția sau totalul nu s-au păstrat.")
        recovery.unchanged(stage)
        c.note("discard-local", phase=stage, added=1, excluded=1, selected=len(recovery.selected))

    def leave(action):
        c.back()
        nodes = c.screen(QUESTION)
        c.require(any(node.get("text") == DETAIL for node in nodes),
                  "M042 — nu se explică salvarea fără aplicare.")
        if action == "Anulează":
            c.capture("M042-discard-dialog")
        c.dialog_button(action)

    def reopen(stage):
        c.click("Propunerea de plan")
        nodes = c.screen(PAGE)
        recovery.selection(nodes, stage)
        c.require(not any(ADDED in node.get(key, "") for node in nodes for key in ("text", "content-desc")),
                  "M042 — sarcina abandonată a reapărut.")
        recovery.unchanged(stage)
        c.capture("M042-" + stage)

    c.step("M042 · modificări locale după recuperarea propunerii")
    c.click(title)
    c.require(c.controls(title).get("checked") == "false", "M042 — sarcina a rămas bifată.")
    c.click("Adaugă o sarcină")
    field, = c.rotation.fields(c.screen("Sarcină nouă"))
    c.require(not field.get("text"), "M042 — editorul nu este gol.")
    c.local.type_at(*c.intents.center(field), ADDED)
    c.dialog_button("Confirmă")
    check_local("discard-edited")
    c.capture("M042-discard-edited")

    c.step("M042 · anularea renunțării păstrează ambele modificări locale")
    leave("Anulează")
    check_local("discard-cancelled")
    c.capture("M042-discard-cancelled")

    c.step("M042 · renunțare explicită, fără aplicare sau salvare")
    leave("Renunță")
    w.wait_page(c.TITLE, "Propunerea de plan")
    recovery.unchanged("discard-home")
    c.capture("M042-discard-home")
    reopen("discard-reopened")

    c.step("M042 · recitirea propunerii după repornire")
    w.restore()
    w.wait_page(c.TITLE, "Propunerea de plan")
    reopen("discard-restarted")
