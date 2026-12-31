package ro.sarbato.mobile

import android.util.TypedValue
import android.widget.TextView

/** For standalone symbols with separate spoken labels, never for words or editable content. */
internal fun EntryUi.glyph(view: TextView, size: Int) {
    view.setTextSize(TypedValue.COMPLEX_UNIT_PX, iconPx(size).toFloat())
}
