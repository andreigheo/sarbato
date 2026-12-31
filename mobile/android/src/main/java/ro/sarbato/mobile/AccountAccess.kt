package ro.sarbato.mobile

import org.json.JSONObject

/** The registration choice only determines the empty state. Never derive membership from it. */
internal enum class AccountDestination {
    EVENTS, CREATE_EVENT, INVITATIONS, VENDOR_SETUP, VENDOR, PLATFORM, CHOOSE_CONTEXT
}

internal class SessionIdentity(val name: String, val email: String, val userId: String)

internal class AccountAccess(
    val identity: SessionIdentity,
    val workspaces: List<WorkspaceSummary>,
    val vendor: Boolean,
    val platform: Boolean,
    val theme: String,
    val destination: AccountDestination
) {
    companion object {
        fun resolve(me: JSONObject, events: List<WorkspaceSummary>): AccountAccess {
            val user = me.getJSONObject("user")
            check(user.getBoolean("emailVerified"))
            val identity = SessionIdentity(
                listOf(user.getString("firstName"), user.getString("lastName")).joinToString(" ").trim(),
                user.getString("email"), user.getString("id")
            )
            val contexts = me.getJSONObject("contexts")
            val vendor = contexts.getBoolean("vendorOrganizations")
            val platform = contexts.getBoolean("platform")
            // /me counts active memberships, including those of soft-deleted events.
            // A positive account flag alone is never permission to show a workspace.
            val accessible = if (contexts.getBoolean("workspaces")) {
                events.filter { it.status != "suspended" && "workspace.read" in it.capabilities }
            } else emptyList()
            val hasEvents = accessible.isNotEmpty()
            check(!platform || me.getJSONArray("globalCapabilities").length() > 0)
            val destination = when {
                listOf(hasEvents, vendor, platform).count { it } > 1 -> AccountDestination.CHOOSE_CONTEXT
                platform -> AccountDestination.PLATFORM
                vendor -> AccountDestination.VENDOR
                hasEvents -> AccountDestination.EVENTS
                else -> when (me.getJSONObject("preferences").getString("registrationIntent")) {
                    "SERVICE_PROVIDER" -> AccountDestination.VENDOR_SETUP
                    "INVITED_MEMBER" -> AccountDestination.INVITATIONS
                    "EVENT_ORGANIZER" -> AccountDestination.CREATE_EVENT
                    else -> error("Intenție de înregistrare necunoscută.")
                }
            }
            return AccountAccess(identity, accessible, vendor, platform, me.getJSONObject("preferences").optString("theme","light"), destination)
        }
    }
}
