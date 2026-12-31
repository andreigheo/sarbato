package ro.sarbato.mobile

import android.net.Uri
import android.text.InputType
import android.view.View
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.view.Gravity
import org.json.JSONArray
import org.json.JSONObject

private class GuestQuota(val available: Int) : Exception()

private class MemberFields(val first: EditText, val last: EditText, val child: CheckBox, val controls: List<View>)

// Plain values only. Keep these out of Android saved state and diagnostics.
private class GroupMemberDraft(val first: String, val last: String, val child: Boolean)

private class NewPeopleGroupDraft(
    val name: String,
    val members: List<GroupMemberDraft>,
    val email: String?,
    val move: List<SelectedGuest>?
) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || "guest.read" !in flow.event.capabilities || !flow.peopleCan("guest.write")) return false
        if (move == null && members.size !in 1..50) return false
        if (move != null && (members.isNotEmpty() || move.size !in 1..500)) return false
        flow.groupForm(move, this)
        return true
    }
}

internal fun WorkspaceFlow.newGroup(move: List<SelectedGuest>? = null) {
    if (!hasEvent || "guest.read" !in event.capabilities || !peopleCan("guest.write")) return restricted()
    groupForm(move?.toList(), null)
}

private fun WorkspaceFlow.groupForm(move: List<SelectedGuest>?, draft: NewPeopleGroupDraft?) {
    val family = peopleFamily
    sectionPage(if (move != null) "Grup nou" else if (family) "Adaugă invitat" else "Adaugă participanți",
        { if (move == null) people() else groups(move = move) })
    val fields = mutableListOf<MemberFields>()
    var changeCount: (Int) -> Unit = {}
    val paired = activity.resources.configuration.run { fontScale <= 1.2f && screenWidthDp >= 340 }
    val roomy = move == null && paired && ui.height >= ui.px(900)
    val fieldGap = if (roomy) 24 else 8
    // Share only the unused viewport height. Extra members and the IME take it back.
    if (move == null) peopleStretch(if (roomy) .085f else .07f)
    val paint = if (move == null) peopleSegments("O persoană", if (family) "Familie" else "Grup", false) { many ->
        if (many && fields.size < 2) changeCount(2)
        else if (!many && fields.size > 1) {
            val filled = fields.drop(1).any { it.first.clean().isNotEmpty() || it.last.clean().isNotEmpty() }
            if (filled) confirm("Păstrezi numai prima persoană?", "Celelalte câmpuri de nume vor fi eliminate.", "Continuă") {
                changeCount(1)
            } else changeCount(1)
        }
    } else null
    if (move == null) peopleStretch(if (roomy) .125f else .10f)
    val label = formInput(text(if (family) "Nume familie" else "Nume grup", true),
        draft?.name.orEmpty(), InputType.TYPE_CLASS_TEXT, 180).also { add(it, fieldGap) }
    if (move == null) {
        label.hint = "Opțional pentru o persoană"
        peopleStretch(if (roomy) .10f else .13f)
        text("Persoane", true)
        val counter = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            background = ui.box(PAPER, ui.directoryRule, 14)
            val side = ui.gap(if (roomy) 25 else 12)
            val vertical = ui.gap(if (roomy) 11 else 6)
            setPadding(side, vertical, side, vertical)
        }
        fun countButton(sign: String, description: String) = ui.action(sign, false) {}.apply {
            ui.glyph(this, 25)
            contentDescription = description
            background = android.graphics.drawable.InsetDrawable(ui.box(ui.directoryTint, radius = 10),
                (ui.minTouch - ui.gap(50)) / 2)
            setPadding(0, 0, 0, 0)
            minWidth = 0
            minimumWidth = 0
            minHeight = ui.minTouch
            minimumHeight = minHeight
            counter.addView(this, ui.minTouch, ui.minTouch)
        }
        val less = countButton("−", "Elimină ultima persoană")
        val count = ui.text("1", 31, 620).apply { accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
        counter.addView(count, LinearLayout.LayoutParams(0, -2, 1f))
        val more = countButton("+", "Adaugă încă o persoană")
        add(counter, if (roomy) 30 else 8)
        if (roomy) peopleStretch(.125f)
        val start = ui.content.childCount
        fun addMember() {
            val position = ui.content.childCount
            val index = fields.size + 1
            val first = input("Prenume · $index", limit = 100)
            val last = input("Nume · $index", limit = 100)
            if (paired) {
                val pair = LinearLayout(activity)
                for ((side,editor) in listOf(first,last).withIndex()) {
                    val caption = ui.content.getChildAt(ui.content.indexOfChild(editor)-1)
                    ui.content.removeView(caption)
                    ui.content.removeView(editor)
                    val column = LinearLayout(activity).apply {
                        orientation = LinearLayout.VERTICAL
                        addView(caption,-1,-2)
                        addView(editor,LinearLayout.LayoutParams(-1,-2).apply { topMargin = ui.gap(fieldGap) })
                    }
                    pair.addView(column, LinearLayout.LayoutParams(0,-2,1f).apply {
                        if (side == 1) marginStart = ui.gap(12)
                    })
                }
                add(pair,12)
            }
            val child = check("Copil · $index")
            val controls = (position until ui.content.childCount).map { ui.content.getChildAt(it) }
            val insertion = start + fields.sumOf { it.controls.size }
            if (insertion != position) {
                for ((i, view) in controls.withIndex()) {
                    ui.content.removeView(view)
                    ui.content.addView(view, insertion + i)
                }
            }
            fields += MemberFields(first, last, child, controls)
        }
        changeCount = { target ->
            while (fields.size > target) fields.removeAt(fields.lastIndex).controls.forEach { ui.content.removeView(it) }
            while (fields.size < target) addMember()
            count.text = fields.size.toString()
            less.isEnabled = fields.size > 1
            more.isEnabled = fields.size < 50
            less.alpha = if (less.isEnabled) 1f else .45f
            more.alpha = if (more.isEnabled) 1f else .45f
            paint?.invoke(fields.size > 1)
        }
        changeCount(draft?.members?.size ?: 1)
        draft?.members?.forEachIndexed { index, saved ->
            val member = fields[index]
            member.first.setText(saved.first)
            member.first.setSelection(member.first.length())
            member.last.setText(saved.last)
            member.last.setSelection(member.last.length())
            member.child.isChecked = saved.child
        }
        more.setOnClickListener {
            if (fields.size < 50) {
                changeCount(fields.size + 1)
                fields.last().first.requestFocusFromTouch()
            }
        }
        less.setOnClickListener {
            val previous = fields.last()
            if (fields.size > 1) {
                if (previous.first.clean().isBlank() && previous.last.clean().isBlank()) changeCount(fields.size - 1)
                else confirm("Elimini ultima persoană?", "Numele completat va fi pierdut.", "Elimină") { changeCount(fields.size - 1) }
            }
        }
    }
    val contact = if (move == null && "guest.read_pii" in event.capabilities) {
        if (roomy) peopleStretch(.165f)
        input("Email de contact", draft?.email.orEmpty(), type = EMAIL, limit = 320)
    } else null
    val contactError = contact?.let { editor ->
        ui.content.removeView(editor)
        val frame = android.widget.FrameLayout(activity)
        frame.addView(editor,-1,-2)
        add(frame, fieldGap)
        val issue = FormIssue(ui,editor)
        editor.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: android.text.Editable?) { issue.show(null) }
        })
        issue
    }
    saveForm = {
        NewPeopleGroupDraft(label.text.toString(), fields.map { member ->
            GroupMemberDraft(member.first.text.toString(), member.last.text.toString(), member.child.isChecked)
        }, contact?.text?.toString(), move?.toList())
    }
    peopleStretch(when {
        move != null -> 1f
        !roomy -> .70f
        contact == null -> .565f
        else -> .40f
    })
    button(if (move == null) "Adaugă în listă" else "Creează grupul") submit@{
        val missing = fields.flatMap { listOf(it.first, it.last) }.firstOrNull { it.text.isBlank() }
        if (missing != null) {
            activity.editError(missing, "Completează numele și prenumele.")
            return@submit
        }
        val email = contact?.text?.toString()?.trim().orEmpty()
        if (contact != null && email.isNotEmpty() && !isRegistrationEmail(email)) {
            contact.requestFocus()
            contactError?.show("Introdu o adresă de email validă.")
            return@submit
        }
        val members = fields.mapIndexed { i, member ->
            body("firstName" to member.first.text.toString().trim(), "lastName" to member.last.text.toString().trim(),
                "isChild" to member.child.isChecked).apply { if (i == 0 && email.isNotEmpty()) put("email", email) }
        }
        val name = label.text.toString().trim().ifBlank { members.singleOrNull()?.personName().orEmpty() }
        if (name.length !in 1..180) {
            activity.editError(label, "Introdu un nume pentru grup, de cel mult 180 de caractere.")
            return@submit
        }
        val endpoint = path("/households")
        val payload = body("name" to name)
        val intent = EventEntryIntent(activity, access.identity.userId, endpoint,
            body("group" to payload, "members" to JSONArray(members), "move" to JSONArray(move.orEmpty().map { it.id })))
        fun createGroup() {
            var groupId: String? = null
            request(call = {
                if (members.isNotEmpty() && "workspace.read" in event.capabilities) {
                    val bootstrap = fetch(path("/bootstrap")) as JSONObject
                    require(bootstrap.getJSONObject("workspace").planId() == event.id)
                    val limit = bootstrap.getJSONObject("subscription").getJSONObject("entitlements").optInt("MAX_GUESTS", -1)
                    if (limit >= 0) {
                        val summary = (fetch(path("/guests?limit=1")) as JSONObject).getJSONObject("summary")
                        val remaining = (limit - summary.getInt("totalGuests")).coerceAtLeast(0)
                        if (members.size > remaining) throw GuestQuota(remaining)
                    }
                }
                val pending = intent.pending()
                if (move != null) {
                    val recovered = checkBeforeGroupCreation(event.id, move, name, pending)
                    if (recovered != null) return@request recovered
                }
                val key = intent.key()
                val group = fetch(endpoint, "POST", payload, key = key) as JSONObject
                check(group.getString("workspaceId") == event.id)
                val id = group.getString("id")
                groupId = id
                val ids = members.mapIndexed { index, member ->
                    val data = member.put("householdId", id)
                    val person = fetch(path("/guests"), "POST", data, key = "$key-member-$index") as JSONObject
                    check(person.getString("householdId") == id)
                    person.getString("id")
                }
                if (move != null) {
                    transferParticipants(event.id, move, group, pending) { "$key-move" }
                    return@request id
                }
                val saved = fetch(endpoint + "/" + Uri.encode(id)) as JSONObject
                check(saved.peopleItems("guests").map { it.getString("id") }.containsAll(ids))
                id
            }, failure = { error ->
                val id = groupId
                when {
                    move != null && id == null && (error is SelectionChanged ||
                        error is ApiError && error.status in listOf(404, 409, 412)) -> selectionChanged()
                    error is GuestQuota -> message("Limita de participanți a planului ar fi depășită. Locuri rămase · " + error.available +
                        ". Redu numărul de persoane sau verifică abonamentul.")
                    error is ApiError && error.status == 403 -> restricted()
                    error is ApiError && error.code == "USAGE_LIMIT_REACHED" && id != null ->
                        confirm("Limita de participanți a fost atinsă", "Grupul există. Verifică membrii salvați înainte să adaugi alte persoane.",
                            "Verifică") { intent.complete(); household(id) }
                    move != null && id != null -> confirm("Grupul a fost creat",
                        "Mutarea nu a putut fi confirmată. Verifică grupul înainte de a muta din nou persoanele.",
                        "Verifică") { intent.complete(); household(id) }
                    id != null -> confirm("Grupul a fost creat", "Unii membri ar putea lipsi. Verifică lista și adaugă doar persoanele lipsă.",
                        "Verifică") { intent.complete(); household(id) }
                    else -> message((error as? ApiError)?.explanation ?: "Crearea nu a fost confirmată. Reia cu aceleași date.")
                }
            }) { id ->
                saveForm = null
                intent.complete()
                household(id)
            }
        }
        if (move == null) createGroup()
        else confirm("Creezi grupul și muți persoanele?",
            "$name · Persoane selectate · ${move.size}\nLinkurile de acces individuale existente pot fi revocate. " +
                "Dacă mutarea eșuează, grupul poate rămâne gol.", "Creează și mută") { createGroup() }
    }
}

internal fun WorkspaceFlow.participant(id: String, returnTo: (() -> Unit)? = null) {
    val endpoint = path("/guests/" + Uri.encode(id))
    request(call = {
        (fetch(endpoint) as JSONObject).also { check(it.getString("workspaceId") == event.id && it.getString("id") == id) }
    }) { guest ->
        val group = guest.getString("householdId")
        page(guest.personName(), back = returnTo ?: { household(group) }, subtitle = guest.opt("householdName") as? String)
        text(if (guest.getBoolean("isChild")) "Copil" else "Adult", true)
        guest.planString("displayName")?.takeUnless { it == guest.personName() }?.let { text("Nume afișat · $it") }
        guest.planString("relationship")?.let { text("Relație · $it") }
        guest.planString("preferredLanguage")?.let { text("Limba preferată · $it") }
        if (guest.optBoolean("isPlusOne")) text("Însoțitor")
        if (guest.optBoolean("plusOneAllowed")) text("Poate veni cu un însoțitor")
        if ("guest.read_pii" in event.capabilities) {
            (guest.opt("email") as? String)?.let { text(it) }
            (guest.opt("phone") as? String)?.let { text(it) }
        }
        (guest.opt("category") as? String)?.takeIf { it.isNotBlank() }?.let { text(it) }
        if (guest.getBoolean("needsTransport")) text("Transport solicitat")
        if (guest.getBoolean("needsAccommodation")) text("Cazare solicitată")
        if (peopleCan("guest.write")) {
            button("Editează persoana") { personEditor(group, guest) }
            button("Mută în grup", false) { groups(move = listOf(guest.selectedGuest()), returnTo = { participant(id) }) }
            button("Etichete", false) { peopleTags(listOf(id)) { participant(id) } }
        }
        if ("rsvp.read" in event.capabilities) button("Vezi răspunsurile", false) {
            peopleReplies(groupId = group, search = guest.optString("householdName"))
        }
        text("Istoricul comunicărilor", true)
        val history = guest.peopleItems("communication")
        if (history.isEmpty()) text("Nu există comunicări.")
        history.forEach { card(it.optString("summary"), it.optString("occurredAt").take(10)) }
        if (peopleCan("guest.archive")) button("Arhivează persoana", false) {
            confirm("Arhivează persoana", guest.personName() + " va fi scoasă din lista activă.", "Arhivează") {
                request(call = { fetch(endpoint, "DELETE", version = guest.getInt("version")) }) { household(group) }
            }
        }
    }
}

internal fun WorkspaceFlow.personEditor(groupId: String, guest: JSONObject? = null) {
    val id = guest?.getString("id")
    sectionPage(if (id == null) "Adaugă persoană" else if (peopleFamily) "Editează invitatul" else "Editează persoana",
        { if (id == null) household(groupId) else participant(id) })
    if (guest != null) {
        val compact = ui.height < ui.px(940) || activity.resources.configuration.fontScale > 1.15f
        val avatar = directoryAvatar(guest.personName(), if (compact) 86 else 114)
        (avatar.layoutParams as LinearLayout.LayoutParams).topMargin = ui.gap(if (compact) 6 else 14)
        ui.content.addView(avatar)
    }
    fun value(key: String) = guest?.opt(key) as? String ?: ""
    val first = input("Prenume", value("firstName"), limit = 100)
    val last = input("Nume", value("lastName"), limit = 100)
    guest?.planString("householdName")?.let { text((if (peopleFamily) "Familie" else "Grup") + " · " + it, true) }
    var child = guest?.optBoolean("isChild") == true
    lateinit var chooseType: (Boolean) -> Unit
    chooseType = peopleSegments("Adult", "Copil", child) { selected -> child = selected; chooseType(selected) }
    val pii = "guest.read_pii" in event.capabilities
    val email = if (pii) input("Email", value("email"), EMAIL, 320) else null
    val phone = if (pii) input("Telefon", value("phone"), InputType.TYPE_CLASS_PHONE, 32) else null
    val displayName = input("Nume afișat", value("displayName"), limit = 220)
    val sides = linkedMapOf("COMMON" to "Comun", "PARTNER_ONE" to "Primul partener", "PARTNER_TWO" to "Al doilea partener",
        "VENDOR" to "Furnizor", "OTHER" to "Altă parte")
    val side = if (peopleFamily) peopleChoice("Din partea cui", sides.values.toList(), sides.keys.indexOf(value("side").uppercase())) else null
    val category = input("Categorie", value("category"), limit = 80)
    val language = input("Limba preferată", guest?.planString("preferredLanguage") ?: "ro", limit = 16)
    val relationship = input("Relație", value("relationship"), limit = 80)
    val transport = check("Are nevoie de transport", guest?.optBoolean("needsTransport") == true)
    val lodging = check("Are nevoie de cazare", guest?.optBoolean("needsAccommodation") == true)
    val extra = check("Poate veni cu un însoțitor", guest?.optBoolean("plusOneAllowed") == true)
    button("Salvează") save@{
        val address = email?.text?.toString()?.trim().orEmpty()
        val number = phone?.text?.toString()?.trim().orEmpty()
        when {
            first.text.isBlank() -> activity.editError(first, "Completează prenumele.")
            last.text.isBlank() -> activity.editError(last, "Completează numele.")
            email != null && address.isNotEmpty() && !isRegistrationEmail(address) -> activity.editError(email, "Verifică adresa de email.")
            phone != null && number.isNotEmpty() && !Regex("""[+0-9][0-9 ().-]{5,31}""").matches(number) ->
                activity.editError(phone, "Verifică numărul de telefon.")
            else -> {
                val payload = body("firstName" to first.text.toString().trim(), "lastName" to last.text.toString().trim(),
                    "preferredLanguage" to (language.requiredText() ?: return@save), "relationship" to relationship.clean(),
                    "category" to category.text.toString().trim(), "isChild" to child, "plusOneAllowed" to extra.isChecked,
                    "needsTransport" to transport.isChecked, "needsAccommodation" to lodging.isChecked)
                payload.put("displayName", displayName.clean().ifBlank { null } ?: JSONObject.NULL)
                if (side != null) payload.put("side", sides.keys.elementAt(side.selectedItemPosition))
                if (pii) {
                    payload.put("email", address.ifBlank { null } ?: JSONObject.NULL)
                    payload.put("phone", number.ifBlank { null } ?: JSONObject.NULL)
                }
                if (id == null) payload.put("householdId", groupId)
                val endpoint = path("/guests")
                val intent = EventEntryIntent(activity, access.identity.userId, endpoint, payload)
                request(call = {
                    val result = if (guest == null) fetch(endpoint, "POST", payload, key = intent.key())
                        else fetch(endpoint + "/" + Uri.encode(id), "PATCH", payload, guest.getInt("version"))
                    val saved = result as JSONObject
                    require(saved.planId("workspaceId") == event.id && saved.planId("householdId") == groupId)
                    if (id != null) require(saved.planId() == id && saved.planVersion() > requireNotNull(guest).planVersion())
                    saved.planId()
                }, failure = { error ->
                    when {
                        error is ApiError && error.code == "USAGE_LIMIT_REACHED" ->
                            message("Limita de participanți a fost atinsă. Verifică abonamentul înainte de a adăuga o persoană.")
                        error is ApiError && error.status in listOf(409, 412) && id != null ->
                            confirm("Persoana a fost modificată", "Redeschizi datele curente? Anulează pentru a păstra editarea.",
                                "Redeschide") { participant(id) }
                        error is ApiError && error.status == 403 -> restricted()
                        else -> message((error as? ApiError)?.explanation ?: "Verifică persoana înainte de a relua salvarea.")
                    }
                }) { saved ->
                    if (guest == null) intent.complete()
                    participant(saved)
                }
            }
        }
    }
}

internal fun WorkspaceFlow.peopleTags(ids: List<String>, back: () -> Unit = { people() }) {
    if (!peopleCan("guest.write")) return restricted()
    val endpoint = path("/guest-tags")
    request(call = { (fetch(endpoint) as JSONObject).peopleItems() }) { tags ->
        sectionPage("Etichete", back)
        text("Persoane selectate · " + ids.size)
        fun reload() = peopleTags(ids, back)
        val name = input("Etichetă nouă", limit = 80)
        button("Creează eticheta") {
            if (name.text.isBlank()) activity.editError(name, "Introdu o etichetă.")
            else {
                val payload = body("name" to name.text.toString().trim())
                val intent = EventEntryIntent(activity, access.identity.userId, endpoint, payload)
                request(call = { fetch(endpoint, "POST", payload, key = intent.key()) }) {
                    intent.complete()
                    reload()
                }
            }
        }
        fun applyTag(tag: JSONObject, command: String) {
            val payload = body("command" to command, "guestIds" to JSONArray(ids), "tagId" to tag.getString("id"))
            val bulk = path("/guest-bulk-commands")
            val intent = EventEntryIntent(activity, access.identity.userId, bulk, payload)
            request(call = {
                val changed = fetch(bulk, "POST", payload, key = intent.key()) as JSONObject
                require(changed.getInt("affected") == ids.size)
            }) {
                intent.complete()
                back()
            }
        }
        tags.forEach { tag ->
            peopleRow(tag.getString("name"), "Editează · Persoane asociate · " + tag.getInt("assignedGuests")) {
                editPeopleTag(tag, ::reload)
            }
            button("Adaugă la selecție", false) { applyTag(tag, "ADD_TAG") }
            button("Elimină de la selecție", false) { applyTag(tag, "REMOVE_TAG") }
        }
    }
}
