package ro.sarbato.mobile

import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.widget.LinearLayout
import android.widget.Toast
import org.json.JSONObject
import java.net.URI

/** Only published, visible guest sections can offer an external action. */
internal fun InviteActivity.sectionAction(stack: LinearLayout, kind: String, row: JSONObject) {
    val endpoint = row.planString("url")
    val place = row.planString("address")
    val phone = row.planString("phone")?.replace(Regex("[ ()-]"), "")
    val uri: Uri
    val label: String
    val description: String
    if (kind == "contact") {
        if (phone == null || !phone.matches(Regex("[+]?\\d{3,15}"))) return
        uri = Uri.fromParts("tel", phone, null)
        label = "Deschide numărul în telefon"
        description = "Vei putea apela $phone din aplicația Telefon."
    } else if (kind == "locations" && endpoint == null && place != null) {
        uri = Uri.parse("geo:0,0?q=" + Uri.encode(place))
        label = "Vezi pe hartă"
        description = "Aplicația de hărți va primi destinația $place."
    } else {
        val link = (if (kind == "video") invitationVideoLink(endpoint)
            else endpoint?.let { runCatching { URI(it) }.getOrNull() }) ?: return
        if (link.scheme != "https" || link.host.isNullOrBlank() || link.rawUserInfo != null) return
        uri = Uri.parse(link.toASCIIString())
        label = when (kind) {
            "video" -> "Deschide videoclipul"
            "locations" -> "Vezi pe hartă"
            "accommodation" -> "Detalii despre cazare"
            "registry", "custom" -> row.planString("buttonLabel") ?: "Deschide linkul"
            else -> return
        }
        description = "Vei deschide un link extern către ${link.host}."
    }
    stack.addView(ui.action(label, false) {
        showDialog(AlertDialog.Builder(this).setTitle("Deschizi altă aplicație?")
            .setMessage(description).setNegativeButton("Renunță", null)
            .setPositiveButton("Deschide") { _, _ ->
                val intent = Intent(if (uri.scheme == "tel") Intent.ACTION_DIAL else Intent.ACTION_VIEW, uri)
                if (kind == "video") intent.addCategory(Intent.CATEGORY_BROWSABLE)
                try {
                    startActivity(intent)
                } catch (_: ActivityNotFoundException) {
                    Toast.makeText(this, "Nu există o aplicație compatibilă.", Toast.LENGTH_SHORT).show()
                } catch (_: SecurityException) {
                    Toast.makeText(this, "Dispozitivul nu permite deschiderea.", Toast.LENGTH_SHORT).show()
                }
            })
    }, -1, -2)
}
