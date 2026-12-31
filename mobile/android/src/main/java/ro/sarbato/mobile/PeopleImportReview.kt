package ro.sarbato.mobile

import android.net.Uri
import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONObject

private fun SarbatoApi.readImportRows(endpoint: String, expected: Int): List<JSONObject> {
    val rows = mutableListOf<JSONObject>()
    val cursors = mutableSetOf<String>()
    var cursor: String? = null
    do {
        val result = fetch("$endpoint/rows" + (cursor?.let { "?cursor=" + Uri.encode(it) } ?: "")) as JSONObject
        rows.addAll(result.peopleItems())
        cursor = result.planString("nextCursor")
        check(rows.size <= expected && (cursor == null || cursors.add(cursor)))
    } while (cursor != null)
    check(rows.size == expected && rows.map { it.planId() }.toSet().size == expected)
    check(rows.withIndex().all { (i,row) -> row.getInt("rowNumber") == i + 2 && row.planVersion() >= 1 })
    return rows
}

internal fun WorkspaceFlow.reviewImport(id: String) {
    if (!peopleCan("guest.import")) return restricted()
    val endpoint = path("/guest-imports/" + Uri.encode(id))
    request(call = {
        val data = fetch(endpoint) as JSONObject
        check(data.planId("workspaceId") == event.id && data.planId() == id)
        if (!data.importExpired() && data.optString("status") in setOf("ready_for_review","completed"))
            ImportReview(this@reviewImport,data,readImportRows(endpoint,data.getInt("totalRows")).toMutableList())
        else null
    },failure = { importError(id,it) }) { review ->
        if (review == null) importStatus(id) else review.summary()
    }
}

private fun JSONObject.issues(): List<String> {
    val errors = getJSONArray("validationErrors")
    return List(errors.length()) { i ->
        when (errors.optString(i)) {
            "NAME_REQUIRED" -> "Lipsește numele sau prenumele"
            "EMAIL_INVALID" -> "Adresă de email incompletă"
            else -> "Date nevalide"
        }
    }
}

private fun JSONObject.nameForImport() = getJSONObject("normalizedData").personName().ifBlank { "Nume lipsă" }

private enum class ReviewFilter(val label: String) {
    ALL("Toate rândurile"), PENDING("De rezolvat"), INVALID("Date invalide"),
    DUPLICATE("Dubluri"), NEW("Persoane noi"), EXISTING("Existente"), OMITTED("Omise")
}

/** A decision updates a row version, independently from the batch version. */
private class ImportReview(val flow: WorkspaceFlow, val data: JSONObject, val rows: MutableList<JSONObject>) {
    val id = data.planId()
    val endpoint = flow.path("/guest-imports/" + Uri.encode(id))
    val completed = data.optString("status") == "completed"
    private val shared = mutableMapOf<String,MutableSet<Int>>()
    private val errors = rows.associate { it.planId() to it.issues() }
    private var filter = ReviewFilter.ALL
    private var pageStart = 0

    // A phone or address can belong to more than one person. Only flag later occurrences.
    private fun identifyContacts() {
        shared.clear()
        val seen = mutableMapOf<String,Int>()
        for (row in rows) {
            if (row.optString("decision") == "skip" || invalid(row)) continue
            val person = row.getJSONObject("normalizedData")
            for (field in listOf("email","phone")) {
                val value = person.planString(field)?.lowercase() ?: continue
                val earlier = seen.putIfAbsent("$field:$value",row.getInt("rowNumber")) ?: continue
                shared.getOrPut(row.planId()) { linkedSetOf() }.add(earlier)
            }
        }
    }
    private fun invalid(row: JSONObject) = !errors[row.planId()].isNullOrEmpty()
    private fun duplicate(row: JSONObject) = !row.isNull("duplicateGuestId") || row.planId() in shared
    private fun pending(row: JSONObject): Boolean {
        if (completed) return false
        val choice = row.planString("decision")
        return choice !in setOf("skip","create_new","merge_with_existing") ||
            invalid(row) && choice != "skip" || choice == "merge_with_existing" && row.isNull("duplicateGuestId") ||
            (invalid(row) || duplicate(row)) && row.planVersion() == 1
    }
    private fun decision(row: JSONObject) = when {
        pending(row) -> "Verifică"
        row.optString("decision") == "skip" -> "Omis"
        row.optString("decision") == "merge_with_existing" -> "Persoană existentă"
        else -> "Persoană nouă"
    }
    private fun reason(row: JSONObject) = when {
        invalid(row) -> errors.getValue(row.planId()).joinToString(" · ")
        !row.isNull("duplicateGuestId") -> "Posibilă dublură"
        row.planId() in shared -> "Contact comun cu rândul " + shared.getValue(row.planId()).first()
        else -> "Date valide"
    }

    private fun indicator(label: String, ok: Boolean = false): Unit = with(flow) {
        val group = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
        val ink = if (ok) { if (ui.dark) 0xff9edb9a.toInt() else 0xff166512.toInt() } else ui.ink
        val tint = when {
            ok && ui.dark -> 0xff23442c.toInt()
            ok -> 0xffd5e8d0.toInt()
            ui.dark -> 0xff592c2b.toInt()
            else -> 0xffffdfd6.toInt()
        }
        group.addView(ui.text(if (ok) "✓" else "!",28,760).apply {
            ui.glyph(this, 28)
            background = ui.box(tint,radius=30)
            setTextColor(ink)
            importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
        },ui.gap(46),ui.gap(46))
        group.addView(ui.text(label,26,680).apply {
            gravity = Gravity.START
            setTextColor(ink)
        },LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(16) })
        group.setPadding(0,0,0,ui.gap(5))
        add(group,12)
    }

    fun summary(): Unit = with(flow) {
        if (!peopleCan("guest.import") || event.id != data.planId("workspaceId")) return@with restricted()
        if (data.importExpired()) return@with importStatus(id)
        identifyContacts()
        sectionPage(if (completed) "Raportul importului" else "Verificare", { importStatus(id) })
        val unresolved = rows.filter(::pending)
        val accepted = rows.count { !pending(it) && it.optString("decision") != "skip" }
        val skipped = rows.size - accepted - unresolved.size
        indicator(if (completed) "Rânduri importate · " + data.getInt("committedRows") else "$accepted gata de import",true)
        val duplicates = unresolved.count { duplicate(it) && !invalid(it) }
        val invalid = unresolved.count(::invalid)
        if (duplicates > 0) indicator(if (duplicates == 1) "O posibilă dublură" else "$duplicates posibile dubluri")
        if (invalid > 0) indicator(if (invalid == 1) reason(unresolved.first(::invalid)) else "$invalid rânduri nevalide")
        if (skipped > 0) text("Rânduri omise · $skipped")
        directoryDivider()
        if (unresolved.isNotEmpty()) {
            text("Probleme de rezolvat",true)
            for (row in unresolved.take(4)) {
                peopleRow(row.nameForImport(),reason(row),true) { detail(row,false) }
            }
        } else {
            text("Persoane noi · " + rows.count { it.optString("decision") == "create_new" })
            text("Înregistrări existente păstrate · " + rows.count { it.optString("decision") == "merge_with_existing" })
            if (!completed && accepted == 0) text("Ai omis toate rândurile. Revizuiește deciziile înainte de import.")
        }
        text(data.getString("sourceFileName") + " · " + rows.size + " rânduri")
        button("Toate rândurile",false) { filter = ReviewFilter.ALL; pageStart = 0; list() }
        if (!completed) button("Schimbă coloanele",false) { importStatus(id,true) }
        peopleStretch()
        when {
            completed -> button("Vezi participanții") { people() }
            unresolved.isNotEmpty() -> button("Rezolvă problemele") { detail(unresolved.first(),true) }
            accepted > 0 -> button("Confirmă importul") { commit(accepted) }
            else -> Unit
        }
    }

    private fun list(): Unit = with(flow) {
        identifyContacts()
        sectionPage("Toate rândurile",::summary)
        val filters = ReviewFilter.values().filterNot { completed && it == ReviewFilter.PENDING }
        val choice = peopleChoice("Afișează",filters.map { it.label },filters.indexOf(filter))
        button("Aplică filtrul",false) { filter = filters[choice.selectedItemPosition]; pageStart = 0; list() }
        val visible = rows.filter { row -> when (filter) {
            ReviewFilter.ALL -> true
            ReviewFilter.PENDING -> pending(row)
            ReviewFilter.INVALID -> invalid(row)
            ReviewFilter.DUPLICATE -> duplicate(row)
            ReviewFilter.NEW -> !pending(row) && row.optString("decision") == "create_new"
            ReviewFilter.EXISTING -> !pending(row) && row.optString("decision") == "merge_with_existing"
            ReviewFilter.OMITTED -> !pending(row) && row.optString("decision") == "skip"
        } }
        if (visible.isEmpty()) {
            pageStart = 0
            text("Nu există rânduri pentru acest filtru.")
        }
        else {
            pageStart = minOf(pageStart, (visible.size-1)/30*30)
            text("Rândurile " + (pageStart + 1) + "–" + minOf(visible.size,pageStart+30) + " din " + visible.size)
        }
        for (row in visible.drop(pageStart).take(30)) {
            card("Rândul " + row.getInt("rowNumber") + " · " + row.nameForImport(),
                reason(row) + " · " + decision(row)) { detail(row,false,true) }
        }
        if (pageStart > 0) button("Pagina anterioară",false) { pageStart -= 30; list() }
        if (pageStart + 30 < visible.size) button("Pagina următoare",false) { pageStart += 30; list() }
        button("Înapoi la verificare",false,::summary)
    }

    private fun editable(current: JSONObject) {
        if (current.planId() != id || current.planId("workspaceId") != data.planId("workspaceId") ||
            current.planVersion() != data.planVersion() || current.optString("status") != "ready_for_review" ||
            current.importExpired()) throw ApiError("VERSION_CONFLICT",412)
    }

    private fun detail(row: JSONObject, continuous: Boolean, fromList: Boolean = false): Unit = with(flow) {
        if (!peopleCan("guest.import") || event.id != data.planId("workspaceId")) return@with restricted()
        val number = row.getInt("rowNumber")
        val normalized = row.getJSONObject("normalizedData")
        val existingId = row.planString("duplicateGuestId")
        val matches = shared[row.planId()].orEmpty()
        val pii = "guest.read_pii" in event.capabilities
        fun backToRows() = if (fromList) list() else summary()
        fun decide(value: String) {
            if (completed) return
            val payload = body("decision" to value)
            if (value == "MERGE_WITH_EXISTING") payload.put("mergeGuestId",requireNotNull(existingId))
            request(call = {
                editable(fetch(endpoint) as JSONObject)
                val saved = fetch("$endpoint/rows/" + row.planId(),"PATCH",payload,row.planVersion()) as JSONObject
                require(saved.planId() == row.planId() && saved.getInt("rowNumber") == number &&
                    saved.planVersion() > row.planVersion() && saved.optString("decision").equals(value,true) &&
                    saved.planString("duplicateGuestId") == existingId)
                saved
            },failure = { importError(id,it) }) { saved ->
                rows[number - 2] = saved
                identifyContacts()
                val next = if (continuous) rows.firstOrNull(::pending) else null
                if (next == null) backToRows() else detail(next,true)
            }
        }
        fun describe(source: String, person: JSONObject, chosen: Boolean) {
            val panel = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL
                background = ui.box(PAPER,if (chosen) PLUM else ui.directoryRule,16)
                setPadding(ui.gap(18),ui.gap(14),ui.gap(18),ui.gap(16))
            }
            panel.addView(ui.text(source + if (chosen) " · Selectată" else "",24,680,true).apply {
                gravity = Gravity.START
            })
            val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
            val name = person.personName().ifBlank { "Nume lipsă" }
            line.addView(directoryAvatar(name))
            val details = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
            details.addView(ui.text(name,24,680).apply { gravity = Gravity.START })
            val fields = mutableListOf<String>()
            (person.planString("household") ?: person.planString("householdName"))?.let { fields.add(it) }
            if (pii) {
                val email = person.planString("email")
                val phone = person.planString("phone")
                if (email != null) fields.add(if ('@' in email) email.take(1) + "***@" + email.substringAfter('@') else "Email incomplet")
                if (phone != null) fields.add(if (phone.length >= 6) "***" + phone.takeLast(3) else "Telefon incomplet")
            }
            if (fields.isNotEmpty()) details.addView(ui.text(fields.joinToString("\n"),20,480).apply { gravity = Gravity.START })
            line.addView(details,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(14) })
            panel.addView(line,LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(12) })
            add(panel)
        }
        fun show(existing: JSONObject?) {
            sectionPage(if (duplicate(row)) "Posibilă dublură" else "Rândul $number",::backToRows)
            val chosen = !pending(row)
            val choice = row.optString("decision")
            var matched = existing != null
            if (existing != null) {
                describe("În listă",existing,chosen && choice == "merge_with_existing")
                if (pii) {
                    val same = listOf("email","phone").filter { key ->
                        normalized.planString(key)?.equals(existing.planString(key),true) == true
                    }
                    matched = same.isNotEmpty()
                    text(when {
                        same.size == 2 -> "Adresa de email și telefonul coincid."
                        "email" in same -> "Adresa de email coincide."
                        "phone" in same -> "Numărul de telefon coincide."
                        else -> "Contactul s-a schimbat. Verifică persoana înainte de a alege."
                    })
                }
            } else if (existingId != null) text("Nu poți verifica persoana din listă. Verifică accesul sau remapează coloanele.")
            for (prior in matches) describe("Din fișier · rândul $prior",rows[prior - 2].getJSONObject("normalizedData"),false)
            describe("Din fișier · rândul $number",normalized,chosen && choice == "create_new")
            if (matches.isNotEmpty()) text("Mai multe rânduri au un contact comun. Adaugă separat doar dacă sunt persoane diferite.")
            if (chosen) text("Decizie · " + decision(row),true)
            if (pii && !completed) {
                val contact = listOfNotNull(normalized.planString("email"),normalized.planString("phone"))
                if (contact.isNotEmpty()) button("Verifică datele de contact",false) {
                    message("Din fișier · rândul $number\n" + contact.joinToString("\n"))
                }
            }
            if (invalid(row)) {
                val mapping = data.getJSONObject("mapping")
                for (error in errors.getValue(row.planId())) text(error,true)
                val keys = row.getJSONArray("validationErrors")
                val columns = (0 until keys.length()).flatMap { i -> when (keys.optString(i)) {
                    "EMAIL_INVALID" -> listOf("email")
                    "NAME_REQUIRED" -> listOf("firstName","lastName")
                    else -> emptyList()
                } }.mapNotNull { mapping.planString(it) }
                if (columns.isNotEmpty()) text("Verifică în fișier · " + columns.joinToString(", "))
            }
            if (completed) return
            if (invalid(row)) {
                text("Corectează rândul în fișier și alege versiunea corectată, schimbă potrivirea coloanelor sau omite rândul.")
                button("Schimbă coloanele",false) { importStatus(id,true) }
                button("Alege fișierul corectat",false) { importPage() }
            } else {
                if (matched) text("Păstrarea persoanei din listă nu îi modifică numele, grupul sau datele de contact.")
                else if (existingId != null) button("Reverifică dublurile",false) { importStatus(id,true) }
                peopleStretch()
                if (matched) button("Păstrează înregistrarea existentă") { decide("MERGE_WITH_EXISTING") }
                button(if (duplicate(row)) "Adaugă separat" else "Adaugă persoana",existing == null) { decide("CREATE_NEW") }
            }
            button("Omite rândul",false) { decide("SKIP") }
        }
        if (existingId == null || "guest.read" !in event.capabilities) show(null)
        else request(call = {
            val existing = fetch(path("/guests/" + Uri.encode(existingId))) as JSONObject
            require(existing.planId("workspaceId") == event.id && existing.planId() == existingId)
            existing
        },failure = { error ->
            if (error is ApiError && error.status == 404) show(null) else importError(id,error)
        }) { show(it) }
    }

    private fun unchanged(index: Int, actual: JSONObject): Boolean {
        val old = rows[index]
        return actual.planId() == old.planId() && actual.planVersion() == old.planVersion() &&
            actual.planString("decision") == old.planString("decision") &&
            actual.planString("duplicateGuestId") == old.planString("duplicateGuestId") &&
            sameStudioValue(actual.getJSONObject("normalizedData"), old.getJSONObject("normalizedData"))
    }

    private fun verifyResults(saved: List<JSONObject>) {
        val created = mutableSetOf<String>()
        val existing = rows.mapNotNull { it.planString("duplicateGuestId") }.toSet()
        saved.forEachIndexed { index, row ->
            check(unchanged(index, row))
            when (row.getString("decision")) {
                "skip" -> check(row.isNull("resultGuestId"))
                "merge_with_existing" -> check(row.planId("resultGuestId") == row.planId("duplicateGuestId"))
                "create_new" -> {
                    val guest = row.planId("resultGuestId")
                    check(guest !in existing && created.add(guest))
                }
                else -> error("Decizie de import necunoscută")
            }
        }
    }

    private fun commit(accepted: Int): Unit = with(flow) {
        if (completed || accepted < 1 || rows.any(::pending)) return@with
        val created = rows.count { it.optString("decision") == "create_new" }
        val kept = rows.count { it.optString("decision") == "merge_with_existing" }
        val summary = listOf(event.title,data.getString("sourceFileName"),"Persoane noi · $created",
            "Înregistrări existente păstrate · $kept","Rânduri omise · " + (rows.size - accepted),
            "Importul nu trimite invitații.").joinToString("\n")
        confirm("Confirmă importul",summary,"Importă") {
            if (!peopleCan("guest.import") || event.id != data.planId("workspaceId")) return@confirm restricted()
            val version = data.planVersion()
            val intent = EventEntryIntent(activity,access.identity.userId,"$endpoint/commit",body("version" to version))
            request(call = {
                editable(fetch(endpoint) as JSONObject)
                val current = readImportRows(endpoint,rows.size)
                if (current.indices.any { !unchanged(it, current[it]) || !current[it].isNull("resultGuestId") })
                    throw ApiError("VERSION_CONFLICT",412)
                // A lost response must never trigger a second commit. Read the
                // batch and all row outcomes, including the omitted entries.
                try {
                    val response = fetch("$endpoint/commit","POST",JSONObject(),version,intent.key()) as JSONObject
                    val saved = response.getJSONObject("import")
                    check(saved.planId() == id && saved.planId("workspaceId") == event.id &&
                        saved.getString("status") == "completed" && response.getInt("committedRows") == accepted)
                } catch (error: java.io.IOException) {
                    if (error is ApiError && error.status in 400..499) throw error
                }
                val result = fetch(endpoint) as JSONObject
                check(result.planId() == id && result.planId("workspaceId") == event.id &&
                    result.planVersion() == version + 1 && result.getString("status") == "completed" &&
                    result.getInt("committedRows") == accepted && result.getInt("totalRows") == rows.size)
                verifyResults(readImportRows(endpoint, rows.size))
            },failure = { error ->
                if (error is ApiError && error.code == "USAGE_LIMIT_REACHED")
                    message("Limita de participanți ar fi depășită. Omite unele rânduri sau verifică abonamentul.")
                else importError(id,error)
            }) { intent.complete(); importStatus(id) }
        }
    }
}
