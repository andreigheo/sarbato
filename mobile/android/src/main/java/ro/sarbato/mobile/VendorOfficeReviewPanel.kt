package ro.sarbato.mobile

import android.view.Gravity
import android.widget.LinearLayout
import org.json.JSONObject

internal fun WorkspaceFlow.reviewPanel(review: JSONObject, version: JSONObject) {
    val author = review.planString("publicDisplayName") ?: "Organizator"
    val line = LinearLayout(activity).apply { gravity = Gravity.CENTER_VERTICAL }
    val initials = author.split(Regex("\\s+")).take(2).joinToString("") { it.take(1) }.uppercase(planRo)
    val diameter = ui.gap(102)
    line.addView(ui.text(initials,29,730,true).apply {
        background = ui.box(ui.directoryTint,radius = 48)
        fitInitials(diameter)
        importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },diameter,diameter)
    val labels = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        addView(ui.text(author,35,740,true).apply {
            gravity = Gravity.START
            isAccessibilityHeading = true
        },-1,-2)
        val state = when {
            review.planString("status") == "UNDER_REVIEW" -> "Recenzie în verificare"
            review.planString("verificationStatus") == "VERIFIED_BOOKING" -> "Rezervare verificată"
            review.planString("verificationStatus") == "ADMIN_VERIFIED" -> "Recenzie verificată"
            else -> null
        }
        if (state != null) addView(ui.text(state,20,530).apply { gravity = Gravity.START },-1,-2)
        review.planAt("publishedAt")?.let {
            addView(ui.text("Publicată · " + it.officeDate(),20,510).apply { gravity = Gravity.START },-1,-2)
        }
    }
    line.addView(labels,LinearLayout.LayoutParams(0,-2,1f).apply { marginStart = ui.gap(28) })
    add(line,35)
    val rating = version.getInt("overallRating")
    if (rating in 1..5) add(ui.text("★".repeat(rating) + "☆".repeat(5-rating),39,630,
        explicitColor = if (ui.dark) 0xffff9375.toInt() else 0xffc33e22.toInt()).apply {
        // The text below already announces the score. Keep the five symbols on one line.
        ui.glyph(this,74)
        letterSpacing = .30f
        val measured = paint.measureText(text.toString())
        if (measured > ui.px(350)) setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,
            textSize * ui.px(350) / measured)
        importantForAccessibility = android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO
    },24)
    text("$rating/5 · ${version.getString("title")}",true)
    text(version.getString("body"))
    officeRule()
}

internal fun WorkspaceFlow.reviewCriteria(review: JSONObject, version: JSONObject) {
    val categories = mapOf("QUALITY" to "Calitate", "COMMUNICATION" to "Comunicare",
        "RELIABILITY" to "Seriozitate","VALUE" to "Raport calitate-preț",
        "PROFESSIONALISM" to "Profesionalism","FLEXIBILITY" to "Flexibilitate")
    val ratings = review.planItems("criteria").filter {
        it.planString("reviewId") == review.planId() && it.planString("versionId") == version.planId() &&
            it.optInt("rating") in 1..5 && it.planString("criterion") in categories.keys
    }
    if (ratings.isNotEmpty()) {
        text("Evaluări pe criterii",true)
        ratings.forEach {
            text(categories.getValue(it.getString("criterion")) + " · " + it.getInt("rating") + "/5")
        }
    }
}
