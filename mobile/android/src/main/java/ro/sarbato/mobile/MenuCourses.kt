package ro.sarbato.mobile

import android.view.View
import android.widget.EditText
import org.json.JSONArray
import org.json.JSONObject

private class CourseFields(val kind: EditText, val name: EditText, val note: EditText, val views: List<View>)

internal fun WorkspaceFlow.menuCourses(menu: JSONObject?): (JSONObject) -> Boolean {
    val original = menu?.peopleItems("courses").orEmpty()
    val originalTags = menu?.peopleItems("dietaryTags").orEmpty().map { it.getString("code") }
    val rows = mutableListOf<CourseFields>()
    val parent = ui.content
    val tags = officeNote("Etichete alimentare, câte una pe rând", originalTags.joinToString("\n"), 3000)
    val insert = button("Adaugă un fel de mâncare", false) {}
    fun append(course: JSONObject?) {
        if (rows.size >= 30) return message("Un meniu poate avea cel mult 30 de feluri.")
        val start = parent.childCount
        directoryDivider()
        val kind = input("Tipul felului", course?.planString("courseType").orEmpty(), limit = 80)
        val name = input("Denumirea preparatului", course?.planString("name").orEmpty(), limit = 180)
        val note = officeNote("Descrierea preparatului, opțional", course?.planString("description").orEmpty(), 1000)
        val remove = button("Elimină preparatul", false) {}
        val views = (start until parent.childCount).map { parent.getChildAt(it) }
        val fields = CourseFields(kind, name, note, views)
        rows.add(fields)
        views.forEach {
            parent.removeView(it)
            parent.addView(it, parent.indexOfChild(insert))
        }
        remove.setOnClickListener {
            confirm("Elimini preparatul?", name.clean().ifEmpty { "Modificarea se aplică la salvarea meniului." }, "Elimină") {
                rows.remove(fields)
                fields.views.forEach { parent.removeView(it) }
                insert.requestFocus()
            }
        }
        if (course == null) kind.requestFocus()
    }
    original.forEach { append(it) }
    insert.setOnClickListener { append(null) }
    return save@{ payload ->
        val codes = tags.clean().lines().map { it.trim().uppercase() }.filter { it.isNotEmpty() }.distinct()
        if (codes.size > 30 || codes.any { it.length > 80 }) {
            tags.requestFocus()
            tags.error = "Folosește cel mult 30 de etichete, fiecare de maximum 80 de caractere."
            return@save false
        }
        if (codes != originalTags) payload.put("dietaryTags", JSONArray(codes))
        val courses = JSONArray()
        var changed = rows.size != original.size
        for ((i, row) in rows.withIndex()) {
            val kind = row.kind.requiredText(1) ?: return@save false
            val name = row.name.requiredText(1) ?: return@save false
            val previous = original.getOrNull(i)
            if (previous == null || kind != previous.planString("courseType") || name != previous.planString("name") ||
                row.note.clean() != previous.planString("description").orEmpty()) changed = true
            courses.put(body("courseType" to kind, "name" to name, "description" to row.note.officeNullable(), "position" to i))
        }
        if (changed) payload.put("courses", courses)
        true
    }
}
