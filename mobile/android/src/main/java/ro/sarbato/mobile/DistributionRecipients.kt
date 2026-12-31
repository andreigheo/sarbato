package ro.sarbato.mobile

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.drawable.BitmapDrawable
import android.view.View
import android.view.WindowManager
import android.view.inputmethod.EditorInfo
import android.net.Uri
import android.os.PersistableBundle
import android.text.InputType
import android.view.Gravity
import android.widget.ImageView
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream

internal fun String.distributionCursor(cursor: String?) = this + (cursor?.let { "?cursor=" + Uri.encode(it) } ?: "")

internal fun PlanSession.distributionGroups(
    back: () -> Unit, selected: MutableMap<String, String> = linkedMapOf(),
    query: String = "", cursor: String? = null, done: (Map<String, String>) -> Unit
): Unit = with(flow) {
    load({ base ->
        fetch("$base/households?search=" + Uri.encode(query) + (cursor?.let { "&cursor=" + Uri.encode(it) } ?: "")) as JSONObject
    }) { result ->
        sectionPage("Alege grupuri", back, titleSize = if (roomyPortrait) 56 else 32)
        text(event.title)
        val search = input("Caută grup", query, limit = 180)
        button("Caută", false) { distributionGroups(back, selected, search.text.toString().trim(), done = done) }
        val count = text("Grupuri selectate · " + selected.size)
        val items = result.planItems()
        if (items.isEmpty()) text("Nu am găsit grupuri.")
        items.forEach { row ->
            val id = row.planId()
            val name = row.getString("name")
            val option = check(name + " · " + row.getInt("guestsCount"), id in selected)
            option.minimumHeight = ui.controlHeight(100)
            option.setOnCheckedChangeListener { control, checked ->
                if (checked && selected.size >= 500) {
                    control.isChecked = false
                    message("Poți selecta cel mult 500 de grupuri.")
                } else if (checked) selected[id] = name else selected.remove(id)
                count.text = "Grupuri selectate · " + selected.size
            }
            directoryDivider()
        }
        result.planString("nextCursor")?.let { next ->
            button("Pagina următoare", false) { distributionGroups(back, selected, query, next, done) }
        }
        if (cursor != null) button("Prima pagină", false) { distributionGroups(back, selected, query, done = done) }
        button("Continuă") {
            if (selected.isEmpty()) message("Selectează cel puțin un grup.") else done(selected.toMap())
        }
    }
}

private fun String.recipientSearch() = java.text.Normalizer.normalize(lowercase(planRo),
    java.text.Normalizer.Form.NFD).replace(Regex("\\p{M}+"), "")

internal fun PlanSession.recipients(version: String?, cursor: String? = null,
    query: String = "", filter: Int = 0): Unit = with(flow) {
    val labels = listOf("Toți destinatarii", "Fără acces înregistrat", "Au deschis invitația", "Au răspuns", "Fără răspuns")
    val term = query.recipientSearch()
    load({ base ->
        var after = cursor
        val seen = mutableSetOf<String>()
        val found = linkedMapOf<String, JSONObject>()
        do {
            val result = fetch("$base/invitation-recipients".distributionCursor(after)) as JSONObject
            for (row in result.planItems()) {
                val name = row.planString("householdName") ?: row.planString("guestName") ?: "Destinatar"
                if (!name.recipientSearch().contains(term)) continue
                val matches = when (filter) {
                    1 -> row.isNull("openedAt") && row.isNull("lastAccessedAt") && row.isNull("rsvpCompletedAt")
                    2 -> !row.isNull("openedAt")
                    3 -> !row.isNull("rsvpCompletedAt")
                    4 -> row.isNull("rsvpCompletedAt")
                    else -> true
                }
                if (matches) found[row.planId()] = row
            }
            after = result.planString("nextCursor")
            check(after == null || seen.add(after))
        } while (after != null && found.isEmpty())
        found.values.toList() to after
    }) { (items, next) ->
        sectionPage("Destinatari", { if (cursor == null) distributionHome() else recipients(version, null, query, filter) },
            titleSize = if (roomyPortrait) 56 else 32)
        if (version != null) {
            val banner = ui.text("Invitație publicată", 30, 610,
                explicitColor = if (ui.dark) 0xffc7e9c2.toInt() else 0xff285f32.toInt()).apply {
                gravity = Gravity.START or Gravity.CENTER_VERTICAL
                background = ui.box(if (ui.dark) 0xff213525.toInt() else 0xffe6eedf.toInt(), radius = 20)
                setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.rsvp_checked, 55), null, null, null)
                compoundDrawablePadding = ui.gap(21)
                setPaddingRelative(ui.gap(30), ui.gap(8), ui.gap(20), ui.gap(8))
                minimumHeight = ui.controlHeight(99)
            }
            ui.add(banner, ui.px(458), top = ui.gap(37))
        }
        val filterLabel = "Filtrează după acces și răspuns"
        val choice = android.widget.Spinner(activity).apply {
            id = View.generateViewId()
            adapter = ui.choiceAdapter(labels, wrapChoices = true) { setTextColor(ui.ink) }
            setSelection(filter)
            minimumHeight = ui.minTouch
            background = ui.formOutline()
        }
        val search = directorySearch("Caută în listă", query, 180, fieldHeight = 86) {
            recipients(version, null, it, choice.selectedItemPosition.takeIf { index -> index in labels.indices } ?: filter)
        }
        val panel = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            addView(ui.text(filterLabel, 22, 630).apply {
                gravity = Gravity.START
                labelFor = choice.id
            }, -1, -2)
            addView(choice, LinearLayout.LayoutParams(-1, -2).apply { topMargin = ui.gap(7) })
            addView(planAction("Aplică filtrele", false) {
                recipients(version, null, search.field.entryValue, choice.selectedItemPosition)
            }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = ui.gap(7) })
        }
        val toggle = icon(R.drawable.people_directory_filter, filterLabel) {}.apply {
            val selected = filter != 0
            background = ui.box(if (selected) ui.brandColor else ui.directoryTint, radius = 18)
            setColorFilter(if (selected) ui.paper else ui.ink)
            ui.fitIcon(this, 44)
            stateDescription = labels[filter] + " · Restrâns"
            setOnClickListener(pageClick {
                val show = panel.visibility != View.VISIBLE
                panel.visibility = if (show) View.VISIBLE else View.GONE
                if (!show) choice.setSelection(filter)
                stateDescription = labels[filter] + if (show) " · Extins" else " · Restrâns"
            })
        }
        val bar = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            addView(search.row, LinearLayout.LayoutParams(0, -2, 1f))
            addView(toggle, LinearLayout.LayoutParams(ui.minTouch, ui.minTouch).apply { marginStart = ui.gap(18) })
        }
        ui.add(bar, ui.px(458), top = ui.gap(42))
        add(panel, 12)
        if (filter != 0) text(labels[filter], true)
        if (query.isNotBlank() || filter != 0) button("Șterge filtrele", false) { recipients(version) }
        if (version == null) text("Publică invitația pentru a distribui linkuri.")
        else if (can("guest.read")) {
            button("Adaugă destinatari") {
                val intent = PlanIntent()
                distributionGroups({ recipients(version, cursor, query, filter) }) { groups ->
                    val data = body("householdIds" to JSONArray(groups.keys.toList()), "invitationVersionId" to version)
                    confirm("Creezi destinatarii?", "Un link pentru fiecare grup. Nu se trimite niciun mesaj.\n" +
                        groups.values.joinToString(", "), "Creează") {
                        load({ base ->
                            fetch("$base/invitation-recipients", "POST", data, key = intent.keyFor(data)) as JSONObject
                        }) { created ->
                            message("Destinatari noi · " + created.getInt("created"))
                            recipients(version)
                        }
                    }
                }
            }
        }
        if (items.isEmpty()) text(if (query.isBlank() && filter == 0) "Lista de destinatari este goală."
            else "Nu am găsit destinatari pentru filtrele alese.")
        items.forEach { row ->
            val name = row.planString("householdName") ?: row.planString("guestName") ?: "Destinatar"
            val status = when {
                row.planAt("rsvpCompletedAt") != null -> "A răspuns"
                row.planAt("openedAt") != null -> "Invitație deschisă"
                row.planAt("lastAccessedAt") != null -> "Link accesat"
                else -> "Fără acces înregistrat"
            }
            card(name, status + " · " + (row.planString("invitationVariantName") ?: "Versiune principală")) {
                recipient(row, name, version) { recipients(version, cursor, query, filter) }
            }.apply {
                background = null
                minimumHeight = ui.controlHeight(104)
                setPaddingRelative(ui.gap(6), ui.gap(8), ui.gap(6), ui.gap(8))
                (layoutParams as LinearLayout.LayoutParams).topMargin = 0
                (getChildAt(1) as? android.widget.TextView)?.setTextColor(ui.directoryMuted)
            }
            directoryDivider()
        }
        if (next != null) {
            button("Pagina următoare", false) { recipients(version, next, query, filter) }
        }
    }
}

private fun SarbatoApi.publishedRecipientSite(workspace: String, version: String): JSONObject {
    val site = fetch("/workspaces/$workspace/invitation-site") as? JSONObject
    if (site == null || site.planId("workspaceId") != workspace || site.planString("status") != "published" ||
        site.optJSONObject("published")?.planId() != version) throw ApiError("VERSION_CONFLICT",412)
    return site
}

// Bind a compose screen to one published version and one canonical recipient.
// No issued URL, grant or image belongs in the restoration state.
private data class RecipientTarget(
    val id: String, val revision: Int, val site: String, val published: String,
    val household: String?, val guest: String?, val variant: String?, val name: String
)

private fun JSONObject.targetFor(version: String) = RecipientTarget(
    planId(), planVersion(), planId("invitationSiteId"), version, planString("householdId"),
    planString("guestId"), planString("invitationVariantId"),
    planString("householdName") ?: planString("guestName") ?: "Destinatar"
)

private fun SarbatoApi.checkRecipient(workspace: String, target: RecipientTarget): JSONObject {
    val endpoint = "/workspaces/$workspace/invitation-recipients"
    val seen = mutableSetOf<String>()
    var cursor: String? = null
    do {
        val page = fetch(endpoint.distributionCursor(cursor)) as JSONObject
        val row = page.planItems().singleOrNull { it.planId() == target.id }
        if (row != null) {
            if (row.targetFor(target.published) != target) throw ApiError("VERSION_CONFLICT",412)
            return row
        }
        cursor = page.planString("nextCursor")
    } while (cursor != null && seen.add(cursor))
    throw ApiError("VERSION_CONFLICT",412)
}

private fun SarbatoApi.publishedVariant(workspace: String, target: RecipientTarget): JSONObject? {
    val id = target.variant ?: return null
    return (fetch("/workspaces/$workspace/invitation-site/variants") as JSONObject)
        .planItems().singleOrNull {
            it.planId() == id && it.planId("workspaceId") == workspace &&
                it.planId("invitationSiteId") == target.site && it.planString("status") == "active"
        }?.optJSONObject("published")?.takeIf { it.planString("baseInvitationVersionId") == target.published }
}

private fun SarbatoApi.checkShare(workspace: String, target: RecipientTarget, revision: String?) {
    checkRecipient(workspace,target)
    if (publishedRecipientSite(workspace,target.published).planId() != target.site ||
        target.variant != null && (revision == null || publishedVariant(workspace,target)?.planId() != revision))
        throw ApiError("VERSION_CONFLICT",412)
}

private enum class RecipientChannel { WHATSAPP, EMAIL, OTHER, COPY }

private data class RecipientNote(val target: RecipientTarget, val note: String, val channel: RecipientChannel?) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || !flow.peopleCan("invitation.manage_recipients") ||
            "invitation.read" !in flow.event.capabilities) return false
        flow.sectionPage("Distribuie", { flow.distribution() })
        flow.retainDuringRestore(this)
        flow.saveForm = { this }
        flow.button("Reîncarcă destinatarul", false) { restore(flow) }
        flow.planning {
            if (!can("invitation.manage_recipients") || !can("invitation.read")) return@planning flow.restricted()
            load({ checkRecipient(workspaceId,target) }) { row ->
                recipient(row,target.name,target.published,this@RecipientNote) { recipients(target.published) }
            }
        }
        return true
    }
}

private fun PlanSession.recipient(row: JSONObject, name: String, version: String?, retained: RecipientNote? = null,
    back: () -> Unit): Unit = with(flow) {
    if (!can("invitation.manage_recipients")) return@with restricted()
    if (version == null || !can("invitation.read")) {
        recipientDetails(row, name, null, back, null, null, null)
        return@with
    }
    val target = row.targetFor(version)
    load({
        val site = publishedRecipientSite(workspaceId,version)
        if (site.planId() != target.site) throw ApiError("VERSION_CONFLICT",412)
        val revision = publishedVariant(workspaceId,target)
        if (target.variant != null && revision == null) return@load null
        Triple(site, revision, TemplateLibrary.load(activity.applicationContext))
    }) { result ->
        if (result == null) recipientDetails(row,name,version,back,null,null,null)
        else recipientDetails(row, name, version, back, Studio(flow,result.third,result.first),
            result.first.getJSONObject("published").forAudience(result.second?.optJSONObject("overrides")),
            result.second?.planId(),retained)
    }
}

private fun PlanSession.recipientDetails(row: JSONObject, name: String, version: String?, back: () -> Unit,
    viewer: Studio?, snapshot: JSONObject?, revision: String?, retained: RecipientNote? = null): Unit = with(flow) {
    val id = row.planId()
    val variant = row.planString("invitationVariantName") ?: "Versiune principală"
    fun details() {
        row.planAt("lastAccessedAt")?.let { text("Ultimul acces · " + date(it)) }
        row.planAt("openedAt")?.let { text("Deschidere · " + date(it)) }
        row.planAt("rsvpCompletedAt")?.let { text("Răspuns · " + date(it)) }
        if (can("guest.read")) {
            row.planString("householdId")?.let { group -> button("Detalii grup", false) { household(group) } }
            row.planString("guestId")?.let { guest -> button("Detalii participant", false) { participant(guest) } }
        }
        if (version == null) return
        button("Alege varianta", false) {
            load({ base -> (fetch("$base/invitation-site/variants") as JSONObject).planItems().filter {
                it.optString("status") == "active" && it.optJSONObject("published")?.planString("baseInvitationVersionId") == version
            } }) { variants ->
                choose("Varianta invitației", listOf("Versiune principală") + variants.map { it.getString("name") }) { index ->
                    val data = body("variantId" to (variants.getOrNull(index - 1)?.planId() ?: JSONObject.NULL))
                    load({ base -> fetch("$base/invitation-recipients/$id/variant", "PUT", data, row.planVersion()) }) { back() }
                }
            }
        }
    }
    if (version == null || viewer == null || snapshot == null ||
        row.planString("householdName") == null && row.planString("guestName") == null) {
        sectionPage(name,back)
        text(variant,true)
        text(when {
            version == null -> "Publică invitația pentru a distribui linkuri."
            snapshot == null -> "Varianta atribuită nu mai este disponibilă pentru versiunea publicată. Alege altă variantă înainte de distribuire."
            else -> "Verifică destinatarul înainte de a distribui invitația."
        })
        details()
        return@with
    }
    val target = row.targetFor(version)
    var draft = retained?.note ?: "Te invităm la " + event.title + "!"
    val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
    val stacked = activity.resources.configuration.fontScale > 1.25f || ui.width / ui.density < 340f
    fun summary(compose: Boolean) {
        val size = when {
            stacked -> 145
            compose -> if (roomy) 162 else 141
            else -> if (roomy) 202 else 172
        }
        val line = LinearLayout(activity).apply {
            if (stacked) orientation = LinearLayout.VERTICAL
            gravity = if (stacked) Gravity.CENTER_HORIZONTAL else Gravity.CENTER_VERTICAL
            if (compose) {
                background = ui.box(ui.paper,ui.directoryRule,18)
                val pad = ui.px(14)
                setPadding(pad,pad,pad,pad)
            } else setPadding(0,0,0,ui.gap(if (roomy) 35 else 17))
        }
        line.addView(viewer.coverSample(snapshot,size,compactPaper = true),ui.px(size),-2)
        line.addView(LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            if (stacked) setPadding(0,ui.gap(12),0,0) else setPadding(ui.px(17),0,0,0)
            fun label(value: String, heading: Boolean = false) {
                val font = if (heading) (if (roomy) 53 else 31) else (if (roomy) 28 else 22)
                addView(ui.text(value,font,if (heading) 740 else 520,heading).apply {
                    gravity = Gravity.START
                    isAccessibilityHeading = heading
                    setPadding(0,ui.px(5),0,ui.px(5))
                },-1,-2)
            }
            label(if (compose) event.title else name,true)
            if (compose) {
                eventDate?.let { label(it.planDate()) }
                event.location?.let { label(it) }
            } else label(variant)
            label("Link personal")
            if (!compose) addView(ui.action("Copiază linkul",false) {
                shareRecipient(target,revision,RecipientChannel.COPY,"")
            }.apply {
                if (roomy) {
                    setCompoundDrawablesRelative(ui.setupIcon("copy", 38), null, null, null)
                    compoundDrawablePadding = ui.gap(8)
                }
            },-1,-2)
        },if (stacked) LinearLayout.LayoutParams(-1,-2) else LinearLayout.LayoutParams(0,-2,1f))
        add(line, if (roomy) 35 else 24)
    }
    fun homePage() = recipientDetails(row,name,version,back,viewer,snapshot,revision,RecipientNote(target,draft,null))
    fun compose(channel: RecipientChannel) {
        sectionPage("Mesaj",::homePage, titleSize = if (roomy) 62 else 32)
        val channels = listOf(RecipientChannel.WHATSAPP,RecipientChannel.EMAIL,RecipientChannel.OTHER)
        tabs(listOf("WhatsApp","Email","Alte aplicații"),channels.indexOf(channel)) { compose(channels[it]) }
        text("Către",true)
        add(ui.text(name,if (roomy) 49 else 31,730,true).apply {
            gravity = Gravity.START
            setPadding(0,0,0,ui.gap(10))
        },4)
        directoryDivider()
        val editor = input("Mesaj pentru destinatar",draft,
            InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE,1000)
        editor.minLines = 4
        if (roomy) {
            editor.minimumHeight = ui.px(156)
            editor.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(36))
        }
        editor.gravity = Gravity.TOP or Gravity.START
        editor.importantForAutofill = View.IMPORTANT_FOR_AUTOFILL_NO
        editor.imeOptions = editor.imeOptions or EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING
        editor.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) = Unit
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) = Unit
            override fun afterTextChanged(s: android.text.Editable?) { draft = s.toString() }
        })
        saveForm = { RecipientNote(target,draft,channel) }
        summary(true)
        text(when (channel) {
            RecipientChannel.WHATSAPP -> "Tu confirmi trimiterea în WhatsApp."
            RecipientChannel.EMAIL -> "Tu confirmi trimiterea în aplicația de email."
            else -> "Tu confirmi trimiterea în aplicația aleasă."
        }).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info, 43).apply { setTint(ui.ink) }, null, null, null)
            compoundDrawablePadding = ui.gap(14)
            setPadding(0, ui.gap(11), 0, 0)
        }
        text("Linkul personal se adaugă automat. Deschiderea aplicației nu confirmă livrarea.")
        peopleStretch()
        button(channel.action()) {
            val content = draft.trim()
            if (content.contains("token=",ignoreCase = true)) {
                editor.error = "Elimină linkul privat din mesaj. Aplicația adaugă linkul destinatarului ales."
                editor.requestFocus()
            } else shareRecipient(target,revision,channel,content)
        }
    }
    if (retained?.channel != null) {
        compose(retained.channel)
        return@with
    }
    sectionPage("Distribuie",back, titleSize = if (roomy) 62 else 32)
    saveForm = { RecipientNote(target,draft,null) }
    add(ui.text("Invitație publicată",if (roomy) 43 else 25,640,false,if (ui.dark) 0xffc7eec7.toInt() else 0xff205126.toInt()).apply {
        gravity = Gravity.CENTER_VERTICAL or Gravity.START
        background = ui.box(if (ui.dark) 0xff243f30.toInt() else 0xffe2efda.toInt(),radius = 14)
        val checkmark = ui.inlineIcon(R.drawable.rule_met, if (roomy) 57 else 34)
        setCompoundDrawablesRelative(checkmark,null,null,null)
        compoundDrawablePadding = ui.px(13)
        setPadding(ui.px(20),ui.px(12),ui.px(20),ui.px(12))
    },22)
    summary(false)
    directoryDivider()
    add(ui.text("Trimite invitația prin",if (roomy) 58 else 32,750,true).apply {
        gravity = Gravity.START
        isAccessibilityHeading = true
    },if (roomy) 32 else 20)
    fun android.widget.Button.channelRow(icon: Int) {
        if (!roomy) return
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(39))
        setCompoundDrawablesRelative(ui.inlineIcon(icon, 53).apply { setTint(ui.brandColor) }, null,
            ui.inlineIcon(R.drawable.people_directory_next, 37).apply { setTint(ui.ink) }, null)
        compoundDrawablePadding = ui.gap(30)
        setPaddingRelative(ui.gap(28),ui.gap(12),ui.gap(21),ui.gap(12))
        minimumHeight = ui.controlHeight(106)
        (layoutParams as LinearLayout.LayoutParams).topMargin = ui.gap(12)
    }
    button("WhatsApp",false) { compose(RecipientChannel.WHATSAPP) }.channelRow(R.drawable.program_share)
    button("Email",false) { compose(RecipientChannel.EMAIL) }.channelRow(R.drawable.mail)
    button("Arată codul QR",false) {
        confirm("Afișezi codul QR?", "Codul permite accesul la invitația pentru $name. Arată-l doar destinatarului.", "Afișează") {
            retainDuringRestore(RecipientNote(target,draft,null))
            recipientQr(target,revision,::homePage)
        }
    }.channelRow(R.drawable.eye)
    button("Distribuie mesajul") { compose(RecipientChannel.OTHER) }
    text("Linkul permite accesul la datele grupului. Distribuie-l doar destinatarului. Deschiderea unei aplicații nu confirmă livrarea.")
    details()
}

private fun RecipientChannel.action() = when (this) {
    RecipientChannel.WHATSAPP -> "Deschide WhatsApp"
    RecipientChannel.EMAIL -> "Deschide aplicația de email"
    RecipientChannel.OTHER -> "Distribuie mesajul"
    RecipientChannel.COPY -> "Copiază linkul"
}

private fun PlanSession.shareRecipient(target: RecipientTarget, revision: String?, channel: RecipientChannel,
    content: String): Unit = with(flow) {
    val copy = channel == RecipientChannel.COPY
    val whatsapp = channel == RecipientChannel.WHATSAPP
    val key = if (whatsapp) "WHATSAPP" else "MANUAL"
    val detail = if (copy) "Linkul privat va fi copiat în clipboard." else
        "Verifică destinatarul în aplicația aleasă înainte de trimitere.\n$content\nLinkul personal va fi adăugat la final."
    confirm(channel.action(), "${target.name}\n$detail", "Continuă") {
        load({ base ->
            checkShare(workspaceId,target,revision)
            val result = fetch("$base/invitation-recipients/${target.id}/access-links", "POST",
                body("channels" to JSONArray(listOf(key)))) as JSONObject
            result.planItems().single { it.getString("channel") == key }.getString("url")
                .also { require(InviteLink.parse(it)?.kind == InviteKind.GUEST) }
        }) { url ->
            if (ui.scroll.windowVisibility != View.VISIBLE) return@load
            try {
                if (copy) {
                    val clip = ClipData.newPlainText("Invitație privată", url)
                    clip.description.extras = PersistableBundle().apply { putBoolean("android.content.extra.IS_SENSITIVE", true) }
                    activity.getSystemService(ClipboardManager::class.java).setPrimaryClip(clip)
                    message("Link copiat.")
                } else {
                    val send = if (channel == RecipientChannel.EMAIL) Intent(Intent.ACTION_SENDTO,Uri.parse("mailto:"))
                        .putExtra(Intent.EXTRA_SUBJECT,event.title)
                    else Intent(Intent.ACTION_SEND).setType("text/plain")
                    send.putExtra(Intent.EXTRA_TEXT, (content + "\n" + url).trim())
                    activity.startActivity(if (whatsapp) send.setPackage("com.whatsapp")
                        else Intent.createChooser(send, "Distribuie invitația"))
                }
            } catch (_: ActivityNotFoundException) {
                message("Aplicația nu este disponibilă. Poți copia linkul.")
            } catch (_: SecurityException) {
                message(if (copy) "Telefonul nu permite copierea linkului." else "Telefonul nu permite deschiderea aplicației.")
            }
        }
    }
}

private fun SarbatoApi.recipientImage(workspace: String, id: String): ByteArray {
    val result = object : ByteArrayOutputStream() {
        override fun write(bytes: ByteArray, offset: Int, length: Int) {
            require(length in 0..(131072 - count))
            super.write(bytes,offset,length)
        }
        override fun write(value: Int) {
            require(count < 131072)
            super.write(value)
        }
        fun erase() { buf.fill(0); reset() }
    }
    return try {
        downloadRecipientQr(workspace,id,result)
        result.toByteArray()
    } finally { result.erase() }
}

private fun PlanSession.recipientQr(target: RecipientTarget, revision: String?, back: () -> Unit): Unit = with(flow) {
    load({
        checkShare(workspaceId,target,revision)
        val bytes = recipientImage(workspaceId,target.id)
        try {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeByteArray(bytes,0,bytes.size,bounds)
            check(bounds.outWidth == 720 && bounds.outHeight == 720 && bounds.outMimeType == "image/png")
            requireNotNull(BitmapFactory.decodeByteArray(bytes,0,bytes.size)) to
                java.security.MessageDigest.getInstance("SHA-256").digest(bytes)
        } finally { bytes.fill(0) }
    }) { (bitmap,digest) ->
        if (ui.scroll.windowVisibility != View.VISIBLE) return@load
        val restore = saveForm
        val roomy = roomyPortrait && activity.resources.configuration.fontScale <= 1.15f
        sectionPage("Cod QR",back, titleSize = if (roomy) 62 else 32)
        saveForm = restore
        add(ui.text(target.name,if (roomy) 77 else 39,740,true).apply {
            isAccessibilityHeading = true
        }, if (roomy) 46 else 26)
        val secure = WindowManager.LayoutParams.FLAG_SECURE
        val window = activity.window
        val alreadySecure = window.attributes.flags and secure != 0
        window.addFlags(secure)
        val code = ImageView(activity).apply {
            contentDescription = "Cod QR privat pentru ${target.name}"
            isSaveEnabled = false
            adjustViewBounds = true
            setBackgroundColor(Color.WHITE)
            setImageDrawable(BitmapDrawable(resources,bitmap).apply { setFilterBitmap(false) })
            addOnAttachStateChangeListener(object : View.OnAttachStateChangeListener {
                override fun onViewAttachedToWindow(view: View) = Unit
                override fun onViewDetachedFromWindow(view: View) {
                    setImageDrawable(null)
                    if (!alreadySecure) window.clearFlags(secure)
                }
            })
        }
        ui.add(code,ui.px(436),ui.px(436),ui.px(27))
        directoryDivider()
        text("Arată codul doar persoanelor invitate în acest grup.").apply {
            if (roomy) setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, ui.fontSp(34))
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            setCompoundDrawablesRelative(ui.inlineIcon(R.drawable.payment_info, 44).apply { setTint(ui.ink) }, null, null, null)
            compoundDrawablePadding = ui.gap(13)
            setPadding(0,ui.gap(12),0,ui.gap(14))
        }
        button("Descarcă imaginea") {
            confirm("Salvezi codul QR?", "Imaginea permite accesul la invitația pentru ${target.name}. Alege un loc privat.", "Salvează") {
                saveRecipientQr(target,revision,digest)
            }
        }
        button("Ascunde codul",false,back)
        text("Acest cod deschide invitația. Descărcarea nu înlocuiește linkul existent.")
    }
}

private fun WorkspaceFlow.saveRecipientQr(target: RecipientTarget, revision: String?, expected: ByteArray) {
    val intent = createOutput("Invitație.png","image/png").putExtra(Intent.EXTRA_LOCAL_ONLY,true)
    activity.workspaceResult(11174,intent) { uri ->
        if (!hasEvent || !peopleCan("invitation.manage_recipients") || "invitation.read" !in event.capabilities)
            return@workspaceResult restricted()
        val workspace = event.id
        writeOutput(uri) { output ->
            checkShare(workspace,target,revision)
            val bytes = recipientImage(workspace,target.id)
            try {
                check(java.security.MessageDigest.getInstance("SHA-256").digest(bytes).contentEquals(expected))
                output.write(bytes)
            } finally { bytes.fill(0) }
        }
    }
}
