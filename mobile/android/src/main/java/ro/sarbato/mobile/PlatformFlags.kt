package ro.sarbato.mobile

import android.text.InputType
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.util.UUID

private const val FLAG_ROUTE = "/platform/feature-flags"
private const val FLAG_WRITE = "feature_flag.write"
private val flagScopes = linkedMapOf("PERCENTAGE" to "Procent", "WORKSPACE" to "Spațiu de lucru",
    "VENDOR_ORGANIZATION" to "Organizație", "USER" to "Utilizator", "ENVIRONMENT" to "Mediu", "GLOBAL" to "Global")

internal fun SarbatoApi.readFlag(id: String, environment: String): JSONObject {
    val result = fetch(FLAG_ROUTE) as JSONObject
    return result.platformRows().singleOrNull { it.planString("id") == id && it.planString("environment") == environment }
        ?: throw ApiError("VERSION_CONFLICT",412)
}

private fun Boolean.flagValue() = if (this) "Activat" else "Dezactivat"

private fun JSONObject.flagSummary() = listOfNotNull(flagScopes[optString("scope")],
    planString("target")?.let { if (optString("scope") == "ENVIRONMENT") it else "ID …${it.takeLast(8)}" },
    (opt("percentage") as? Number)?.let { "$it%" }, (opt("value") as? Boolean)?.flagValue(),
    platformDate("expiresAt")?.let { "Expiră · $it" }).joinToString(" · ")

internal fun PlatformDesk.editFlag(flag: JSONObject) {
    if (!allows(FLAG_WRITE) || !allows("feature_flag.read")) return flow.deniedPlatform()
    val key = flag.getString("key")
    val environment = flag.getString("environment")
    val stopped = flag.getBoolean("killSwitch")
    val back = { openRecord("feature-flags",flag) { platformList("feature-flags") } }
    with(flow) {
        platformPage("Modifică accesul",back,key)
        text("Mediu · $environment   Versiune · ${flag.planVersion()}",true)
        if (environment.equals("production",true)) text("Modificarea afectează producția.",true)
        if (flag.planAt("expiresAt")?.isBefore(Instant.now()) == true) text("Funcția are termenul expirat.")
        text(if (stopped) "Oprirea de urgență este activă. Modificările regulilor nu ridică oprirea."
            else "Oprirea de urgență este inactivă.")
        val emergency = if (stopped) "Restabilește regulile" else "Oprire de urgență"
        button(emergency,false) {
            val effect = if (stopped) "Se reactivează regulile existente pentru acest mediu."
                else "Funcția se oprește pentru toate grupurile din acest mediu."
            reviewFlag(flag,body("killSwitch" to !stopped),effect)
        }
        val description = input("Descriere",flag.getString("description"),limit = 1000)
        val current = flag.opt("defaultValue") as? Boolean
        val boolean = flag.optString("valueType") == "BOOLEAN" && current != null
        val fallback = if (boolean) check("Activată implicit pentru cei fără regulă",current == true) else null
        button("Verifică proprietățile",false) {
            val value = description.requiredText(3) ?: return@button
            val change = JSONObject()
            val effects = mutableListOf<String>()
            if (value != flag.getString("description")) {
                change.put("description",value)
                effects.add("Descriere · ${value.maskedText()}")
            }
            if (fallback != null && fallback.isChecked != current) {
                change.put("defaultValue",fallback.isChecked)
                effects.add("Valoare implicită · ${fallback.isChecked.flagValue()}")
            }
            if (change.length() == 0) return@button message("Proprietățile nu s-au schimbat.")
            reviewFlag(flag,change,effects.joinToString("\n"))
        }
        val rules = flag.platformRows("rules")
        if (!boolean || rules.size != flag.getJSONArray("rules").length() || rules.any {
                it.opt("value") !is Boolean || it.optString("scope") !in flagScopes
            }) {
            text("Pentru această configurație, regulile se pot edita în consola de administrare.")
            return@with
        }
        text("Reguli · ${rules.size}/100",true)
        rules.forEachIndexed { index, rule ->
            card("Regula ${index + 1}",rule.flagSummary()) { editRule(flag,index) }
        }
        if (rules.size < 100) button("Adaugă o regulă") { editRule(flag,null) }
    }
}

private fun PlatformDesk.editRule(flag: JSONObject, index: Int?) {
    val rows = flag.getJSONArray("rules")
    val existing = index?.let { rows.getJSONObject(it) }
    val current = existing?.getString("scope") ?: "PERCENTAGE"
    val ordered = linkedMapOf(current to flagScopes.getValue(current)).apply { putAll(flagScopes) }
    val env = flag.getString("environment")
    with(flow) {
        platformPage(if (index == null) "Regulă nouă" else "Regula ${index + 1}", { editFlag(flag) })
        text("${flag.getString("key")} · $env",true)
        val scope = chooseOption("Aplicare",ordered)
        val active = check("Activează pentru grupul ales",existing?.optBoolean("value") ?: true)
        val percent = input("Procent pentru implementare progresivă",existing?.opt("percentage")?.toString().orEmpty(),
            InputType.TYPE_CLASS_NUMBER,3)
        val target = input("ID pentru spațiu, organizație sau utilizator",existing?.planString("target").orEmpty(),limit = 160)
        text("Completează doar câmpul aferent aplicării. Regula de mediu folosește $env.")
        existing?.platformDate("expiresAt")?.let { text("Se păstrează expirarea · $it") }
        button("Verifică regula") {
            val rule = body("scope" to scope(),"value" to active.isChecked)
            existing?.planString("expiresAt")?.let { rule.put("expiresAt",it) }
            when (scope()) {
                "PERCENTAGE" -> {
                    val value = percent.clean().toIntOrNull()
                    if (value == null || value !in 0..100) {
                        percent.error = "Introdu un procent întreg între 0 și 100."
                        percent.requestFocus()
                        return@button
                    }
                    rule.put("percentage",value)
                }
                "ENVIRONMENT" -> rule.put("target",env)
                "GLOBAL" -> Unit
                else -> {
                    val raw = target.clean()
                    val id = runCatching { UUID.fromString(raw).toString() }.getOrNull()
                    if (id == null || !id.equals(raw,true)) {
                        target.error = "Introdu identificatorul UUID complet."
                        target.requestFocus()
                        return@button
                    }
                    rule.put("target",id)
                }
            }
            if (existing != null && sameFlagValue(rule,existing)) return@button message("Regula nu s-a schimbat.")
            val update = JSONArray(rows.toString()).put(index ?: rows.length(),rule)
            val summary = listOfNotNull(existing?.let { "Înainte · ${it.flagSummary()}" },
                "După · ${rule.flagSummary()}",rule.planString("target")?.takeIf { scope() != "ENVIRONMENT" }?.let { "ID · $it" },
                "Restul regulilor se păstrează în ordinea actuală.").joinToString("\n")
            reviewFlag(flag,body("rules" to update),summary)
        }
        if (existing != null) button("Elimină regula",false) {
            val update = JSONArray(rows.toString()).apply { remove(index) }
            reviewFlag(flag,body("rules" to update),"Se elimină regula ${index + 1} · ${existing.flagSummary()}")
        }
    }
}

// JSONObject equality is identity based. The server may reorder object keys, but rule order is significant.
private fun sameFlagValue(first: Any?, second: Any?): Boolean = when {
    first is JSONObject && second is JSONObject -> first.length() == second.length() &&
        first.keys().asSequence().all { second.has(it) && sameFlagValue(first.opt(it),second.opt(it)) }
    first is JSONArray && second is JSONArray -> first.length() == second.length() &&
        (0 until first.length()).all { sameFlagValue(first.opt(it),second.opt(it)) }
    else -> first == second
}

private fun PlatformDesk.reviewFlag(flag: JSONObject, change: JSONObject, effect: String) {
    val id = flag.planId()
    val version = flag.planVersion()
    val env = flag.getString("environment")
    val key = flag.getString("key")
    val title = "$key · $env"
    val back = { openRecord("feature-flags",flag) { platformList("feature-flags") } }
    with(flow) {
        platformPage("Verifică modificarea",{ editFlag(flag) },title)
        text(effect,true)
        if (!change.has("killSwitch") && flag.optBoolean("killSwitch")) text("Oprirea de urgență rămâne activă.")
        val reason = input("Motivul deciziei",limit = 1000)
        button("Confirmă modificarea") {
            val why = reason.requiredText(8) ?: return@button
            val data = JSONObject(change.toString()).put("reason",why)
            val operation = UUID.randomUUID().toString()
            confirm("Aplici în $env?", "$key\n$effect\n${why.maskedText()}","Verifică identitatea") {
                stepUp("GLOBAL_FEATURE_FLAG",back,FLAG_WRITE,title) { proof ->
                    platformPage("Se verifică modificarea",back,title)
                    text("Dacă verificarea se întrerupe, recitește configurația înainte de o nouă modificare.")
                    button("Recitește configurația",false,back)
                    authorized(FLAG_WRITE, {
                        val before = readFlag(id,env)
                        if (before.planVersion() != version || before.planString("key") != key)
                            throw ApiError("VERSION_CONFLICT",412)
                        val result = patchFeatureFlag(id,data,version,operation,proof)
                        val saved = readFlag(id,env)
                        require(result.planId() == id && result.planVersion() == version + 1 &&
                            saved.planVersion() == result.planVersion() && saved.planString("key") == key &&
                            data.keys().asSequence().all { sameFlagValue(data.opt(it),saved.opt(it)) })
                        saved.planVersion()
                    }) { updated ->
                        platformPage("Modificare confirmată",back,title)
                        text("Versiunea $updated a fost recitită din serviciu.",true)
                        text(effect)
                        button("Vezi configurația",true,back)
                        button("Vezi istoricul",false) { platformList("feature-flags",true,id,back) }
                    }
                }
            }
        }
    }
}
