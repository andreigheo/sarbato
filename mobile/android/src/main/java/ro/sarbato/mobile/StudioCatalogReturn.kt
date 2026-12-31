package ro.sarbato.mobile

// Keep only choices, never a cached invitation, access grant, or favorite list.
internal data class CatalogReturn(
    val fromPlan: Boolean,
    val query: String,
    val typed: String,
    val type: String,
    val favorites: Boolean,
    val offset: Int,
    val filters: StudioFilters,
    val anchor: String? = null,
    val editing: StudioFilters? = null,
    val editingType: String = type
) : WorkspaceDraft {
    override fun restore(flow: WorkspaceFlow): Boolean {
        if (!flow.hasEvent || "invitation.read" !in flow.event.capabilities) return false
        flow.resumeReadOnReturn(this) { flow.studio(fromPlan, this) }
        return true
    }

    fun open(studio: Studio) {
        studio.filters = filters
        if (editing != null) studio.editFilters(this)
        else studio.catalog(query, type, favorites, offset, typed, anchor)
    }
}
