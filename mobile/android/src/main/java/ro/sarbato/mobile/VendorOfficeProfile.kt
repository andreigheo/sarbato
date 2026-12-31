package ro.sarbato.mobile

import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import org.json.JSONArray
import org.json.JSONObject

internal fun VendorOffice.profile() {
    load({
        val result = fetch("$base/profile")
        val current = if (result === JSONObject.NULL) null else (result as JSONObject).also { require(it.vendorId == id) }
        val assets = if (current != null && documentAccess("read")) try {
            (fetch("$base/portfolio-assets") as JSONObject).planItems().also { items ->
                require(items.all { it.vendorId == id })
            }
        } catch (error: ApiError) {
            if (error.sessionExpired || error.status in listOf(403,404)) throw error
            null
        } catch (_: java.io.IOException) { null } else emptyList()
        current to assets
    }) { (current, assets) ->
        with(flow) {
            sectionPage("Profil public", { this@profile.home() })
            val published = current?.optString("publicationStatus") == "PUBLISHED"
            if (current == null) {
                text(name, true)
                text("Profilul nu este încă configurat.")
                if (can("profile.write")) button("Completează profilul") { editProfile(null) }
            } else {
                val label = current.vendorLabel()
                if (published) current.vendorCover()?.let {
                    val cover = vendorPicture(label,it)
                    if (can("profile.write")) {
                        val pencil = android.widget.ImageButton(activity).apply {
                            contentDescription = "Editează profilul și coperta"
                            setImageResource(R.drawable.workspace_edit)
                            setColorFilter(ui.brandColor)
                            val inset = (ui.minTouch - ui.gap(70)).coerceAtLeast(0) / 2
                            background = android.graphics.drawable.InsetDrawable(ui.box(ui.paper, radius = 14), inset)
                            ui.fitIcon(this, 36)
                            setOnClickListener { editProfile(current) }
                        }
                        cover.addView(pencil,android.widget.FrameLayout.LayoutParams(ui.minTouch,ui.minTouch,
                            Gravity.TOP or Gravity.END).apply { marginEnd = ui.px(14); topMargin = ui.px(14) })
                    }
                    val width = ui.px(458)
                    ui.add(cover, width, maxOf(ui.minTouch + 2 * ui.px(14), width * 296 / 458), ui.gap(16))
                }
                ui.add(ui.text(label, 49, 770, true).apply {
                    gravity = Gravity.START
                    isAccessibilityHeading = true
                }, ui.px(458), top = ui.gap(18))
                val categories = current.officeStrings("categories").mapNotNull { key ->
                    if (key == "OTHER") current.planString("customCategoryLabel") ?: vendorCategories[key]
                    else vendorCategories[key]
                }
                text(categories.joinToString(" · "))
                text(when (current.planString("publicationStatus")) {
                    "PUBLISHED" -> "Publicat"
                    "IN_REVIEW" -> "În curs de verificare"
                    "SUSPENDED" -> "Profil suspendat"
                    "UNPUBLISHED" -> "Retras din catalog"
                    else -> "Nepublicat"
                },true)
                if (can("profile.write")) button("Editează profilul", false) { editProfile(current) }
                if (documentAccess("read")) portfolioStrip(assets, published)
                text(current.getString("shortDescription"), true)
                val verification = when (current.planString("verificationStatus")) {
                    "PENDING" -> "Verificare în așteptare"
                    "REJECTED" -> "Verificare respinsă"
                    else -> current.planString("verificationLabel")
                }
                text(listOfNotNull(verification, current.planString("slug")).joinToString(" · "))
                current.planString("responseTimeLabel")?.let { text("Timp de răspuns · $it") }
                current.planAt("updatedAt")?.let { text("Ultima modificare · " + it.officeDate()) }
                if (!current.planString("coverImageUrl").isNullOrEmpty() &&
                    !current.getString("coverImageUrl").startsWith("/api/v1/marketplace/portfolio-assets/"))
                    text("Coperta are o adresă externă. Aplicația afișează numai imagini din portofoliul Sarbato.")
                current.planAt("publishedAt")?.let { text("Ultima publicare · " + it.officeDate()) }
                button(if (published) "Vezi profilul din catalog" else "Previzualizează profilul", false) {
                    profilePreview(current, published)
                }
                text(current.getString("description"))
                val contacts = listOfNotNull(current.planString("publicEmail"), current.planString("publicPhone"))
                if (contacts.isNotEmpty()) text("Contact public · " + contacts.joinToString(" · "))
            }
            if (current == null && documentAccess("read")) button("Portofoliu", false) { portfolio() }
            if (can("services.read")) button("Servicii și pachete", false) { catalog() }
            if (current != null && can("profile.publish")) {
                val label = if (published) "Retrage profilul" else "Publică profilul"
                button(label, false) {
                    confirm(label, if (published) "Profilul nu va mai fi vizibil în catalog."
                        else "Profilul, imaginile publicate și datele de contact publice vor fi vizibile în catalog.\n" +
                            listOfNotNull(current.planString("publicEmail"), current.planString("publicPhone")).joinToString(" · "), label) {
                        save(if (published) "/profile/unpublish" else "/profile/publish", row = current) { profile() }
                    }
                }
            }
        }
    }
}

internal fun VendorOffice.editProfile(current: JSONObject?, imageField: String? = null, imageUrl: String? = null) {
    with(flow) {
        screen("Editează profilul") { profile() }
        val row = current ?: JSONObject()
        fun field(label: String, key: String, length: Int, default: String = "") =
            input(label, row.planString(key) ?: default, limit = length)
        val title = field("Titlu", "headline", 180, name)
        val slug = field("Adresă în catalog", "slug", 120)
        val short = officeNote("Pe scurt", row.planString("shortDescription").orEmpty(), 500)
        val description = officeNote("Descriere", row.planString("description").orEmpty(), 10000)
        text("Categorii · alege până la 8", true)
        val selectedCategories = row.officeStrings("categories")
        val categories = vendorCategories.mapValues { (key, label) -> check(label, key in selectedCategories) }
        val extra = categories.values.drop(3).filterNot { it.isChecked }
        extra.forEach { it.visibility = View.GONE }
        lateinit var more: android.widget.Button
        more = button("Toate categoriile · ${vendorCategories.size}", false) {
            extra.forEach { it.visibility = View.VISIBLE }
            more.visibility = View.GONE
            extra.firstOrNull()?.requestFocus()
        }
        val custom = field("Altă categorie", "customCategoryLabel", 100)
        val customCaption = ui.content.getChildAt(ui.content.indexOfChild(custom) - 1)
        fun showCustom(visible: Boolean) {
            val visibility = if (visible) View.VISIBLE else View.GONE
            customCaption.visibility = visibility
            custom.visibility = visibility
        }
        val other = categories.getValue("OTHER")
        showCustom(other.isChecked || custom.text.isNotBlank())
        other.setOnCheckedChangeListener { _, checked -> showCustom(checked || custom.text.isNotBlank()) }
        val optionalStart = ui.content.childCount
        val languages = input("Limbi, separate prin virgulă", row.officeStrings("languages").joinToString(", ").ifEmpty { "ro" }, limit = 220)
        val years = input("Ani de experiență", row.moneyValue("yearsExperience")?.toString().orEmpty(), InputType.TYPE_CLASS_NUMBER, 3)
        val pricing = officeOptions("Afișarea prețului", linkedMapOf("REQUEST_QUOTE" to "La cerere",
            "STARTING_FROM" to "Începând de la", "RANGE" to "Interval", "HIDDEN" to "Ascuns"), row.planString("pricingVisibility"))
        val price = officeMoney("Preț de pornire", row, "startingPriceMinor")
        val currency = field("Monedă", "currency", 3, "RON")
        val response = field("Timp de răspuns", "responseTimeLabel", 80)
        val email = field("Email public", "publicEmail", 254)
        val phone = field("Telefon public", "publicPhone", 50)
        val logo = field("Adresă logo", "logoUrl", 2048)
        val cover = field("Adresă imagine de copertă", "coverImageUrl", 2048)
        if (imageField == "logoUrl") logo.setText(imageUrl)
        if (imageField == "coverImageUrl") cover.setText(imageUrl)
        text("Aplicația afișează imaginile din portofoliul Sarbato. Adresele externe nu sunt încărcate aici.")
        if (documentAccess("read")) portfolioChooser(logo, cover)
        if (current == null) {
            val optional = (optionalStart until ui.content.childCount).map { ui.content.getChildAt(it) }
            optional.forEach { it.visibility = View.GONE }
            lateinit var details: android.widget.Button
            details = button("Limbi, experiență, tarife, contact și imagini", false) {
                optional.forEach { it.visibility = View.VISIBLE }
                details.visibility = View.GONE
                languages.requestFocus()
            }
        }
        button("Salvează profilul") {
            val selected = categories.filterValues { it.isChecked }.keys
            val langs = languages.clean().split(",").map { it.trim() }.distinct()
            if (selected.size !in 1..8) return@button message("Alege între una și opt categorii.")
            if (langs.size !in 1..12 || langs.any { it.length !in 2..16 }) return@button message("Verifică lista de limbi.")
            if (slug.clean().length < 3 || !slug.clean().matches(Regex("[a-z0-9]+(-[a-z0-9]+)*")))
                return@button activity.editError(slug, "Folosește cel puțin trei caractere, litere mici fără diacritice, cifre și cratime.")
            if (years.clean().isNotEmpty() && (years.clean().toIntOrNull() ?: -1) !in 0..100)
                return@button activity.editError(years, "Alege o valoare între 0 și 100.")
            if (email.clean().isNotEmpty() && !isRegistrationEmail(email.clean()))
                return@button activity.editError(email, "Verifică adresa de email.")
            for (image in listOf(cover, logo)) {
                val value = image.clean()
                if (value.isNotBlank() && !validProfileImage(value))
                    return@button activity.editError(image, "Alege o imagine din portofoliu sau o adresă HTTP ori HTTPS validă.")
            }
            val payload = body("slug" to slug.clean(), "headline" to (title.requiredText(3) ?: return@button),
                "description" to (description.requiredText(1) ?: return@button), "shortDescription" to (short.requiredText(3) ?: return@button),
                "categories" to JSONArray(selected), "customCategoryLabel" to custom.officeNullable(), "languages" to JSONArray(langs),
                "yearsExperience" to (years.clean().toIntOrNull() ?: JSONObject.NULL), "pricingVisibility" to pricing(),
                "startingPriceMinor" to (price.optionalMoney() ?: return@button), "currency" to (officeCurrency(currency) ?: return@button),
                "responseTimeLabel" to response.officeNullable(), "publicEmail" to email.officeNullable(),
                "publicPhone" to phone.officeNullable(), "logoUrl" to logo.officeNullable(), "coverImageUrl" to cover.officeNullable())
            fun submit() = save("/profile", payload, current, "PUT") { profile() }
            if (current?.planString("publicationStatus") == "PUBLISHED")
                confirm("Actualizezi profilul public?", "Modificările vor fi vizibile imediat în catalog.", "Salvează") { submit() }
            else submit()
        }
    }
}

private fun VendorOffice.portfolioChooser(logo: android.widget.EditText, cover: android.widget.EditText) {
    with(flow) {
        val options = android.widget.LinearLayout(activity).apply { orientation = android.widget.LinearLayout.VERTICAL }
        button("Alege din portofoliul public", false) {
            rows("/portfolio-assets") { all ->
                options.removeAllViews()
                for (item in all) {
                    if (!item.optBoolean("published") || item.optString("sourceStatus") != "AVAILABLE" ||
                        item.optString("scanStatus") != "CLEAN" || item.optJSONObject("derivative")?.optString("status") != "AVAILABLE") continue
                    val url = item.planString("url") ?: continue
                    if (url != "/api/v1/marketplace/portfolio-assets/" + item.planId("artifactId")) continue
                    val label = item.getString("title")
                    val thumbnail = vendorPicture(item.getString("altText"), url)
                    options.addView(thumbnail, LinearLayout.LayoutParams(ui.gap(444), ui.gap(189)).apply {
                        gravity = Gravity.CENTER_HORIZONTAL
                    })
                    options.addView(ui.text(label, 22, 690, true), -1, -2)
                    fun assign(target: android.widget.EditText, action: String) {
                        options.addView(ui.action(action, false) {
                            target.setText(url)
                            target.setSelection(target.length())
                            options.removeAllViews()
                            message("Imagine aleasă. Salvează profilul pentru a aplica modificarea.")
                        }.apply { contentDescription = "$action · $label" }, -1, -2)
                    }
                    assign(cover, "Folosește drept copertă")
                    assign(logo, "Folosește drept logo")
                }
                if (options.childCount == 0) message("Publică mai întâi o imagine în portofoliul organizației.")
            }
        }
        add(options)
    }
}

private fun VendorOffice.portfolioStrip(assets: List<JSONObject>?, published: Boolean): Unit = with(flow) {
    officeRule()
    officeLink("Portofoliu", R.drawable.studio_photo) { portfolio() }
    val pictures = assets.orEmpty().filter {
        published && it.optBoolean("published") && it.assetReady() &&
            it.planString("url") == "/api/v1/marketplace/portfolio-assets/" + it.planId("artifactId")
    }
    when {
        assets == null -> text("Nu am putut încărca imaginile. Deschide portofoliul pentru a reîncerca.")
        assets.isEmpty() -> text("Nu ai imagini în portofoliu.")
        !published -> text("Imagini · ${assets.size}. Miniaturile publice apar după publicarea profilului.")
        pictures.isEmpty() -> text("Nu există încă imagini publice disponibile.")
    }
    val strip = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val width = ui.px(458)
    val gap = ui.gap(12)
    val addWidth = maxOf(ui.minTouch, ui.px(87))
    val tile = maxOf(ui.minTouch, (width - addWidth - 3 * gap) / 3)
    for (item in pictures.take(3)) {
        val photo = vendorPicture(item.getString("altText"), item.planString("url"), compact = true, initialsLimit = tile)
        photo.setOnClickListener { preview(item) { profile() } }
        strip.addView(photo, LinearLayout.LayoutParams(tile, -1).apply { marginEnd = gap })
    }
    if (documentAccess("upload")) {
        val plus = ui.action(if (pictures.isEmpty()) "Adaugă imagine" else "+", false) { choosePortfolioImage() }
        if (pictures.isNotEmpty()) {
            ui.glyph(plus, 48)
            plus.minWidth = 0
            plus.minimumWidth = 0
            plus.setPadding(0,0,0,0)
        }
        plus.contentDescription = "Adaugă imagine"
        strip.addView(plus, if (pictures.isEmpty()) -1 else addWidth, if (pictures.isEmpty()) -2 else -1)
    }
    if (strip.childCount > 0) {
        val rowHeight = if (pictures.isEmpty()) -2 else tile * 119 / 115
        val needed = pictures.size.coerceAtMost(3) * (tile + gap) + if (documentAccess("upload")) addWidth else 0
        val row = if (pictures.isNotEmpty() && needed > width) android.widget.HorizontalScrollView(activity).apply {
            addView(strip,-2,-1)
        } else strip
        ui.add(row, width, rowHeight, ui.gap(12))
    }
}
