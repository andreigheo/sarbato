package ro.sarbato.mobile

// Pause the account screen without stopping it. This fixture has no API or storage access.
class PauseTestActivity : android.app.Activity() {
    override fun onCreate(state: android.os.Bundle?) {
        super.onCreate(state)
        setContentView(android.widget.TextView(this).apply {
            text = "Pauză de test"
            gravity = android.view.Gravity.CENTER
        })
    }
}
