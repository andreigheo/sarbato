package ro.sarbato.mobile

import org.json.JSONObject

// Both dashboard and calendar aggregate entries from independently protected resources.
internal fun calendarSourceAllowed(item: JSONObject, can: (String) -> Boolean): Boolean =
    can("calendar.read") && when (item.planString("sourceType")) {
        "native_event", "wedding_event" -> true
        "task_start", "task_due" -> can("task.read")
        "milestone" -> can("timeline.read")
        "payment_schedule" -> can("payment.read")
        "booking" -> can("booking.read")
        "contract" -> can("contract.read")
        "signature_envelope" -> can("signature.read")
        "payment_checkout" -> can("online_payment.read")
        else -> false
    }
