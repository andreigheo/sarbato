"""M055 · exact ordered reads for the existing synthetic Android searches."""
from uuid import UUID


def search_paths(base, term, grants):
    # Build the allowlist from the fixture, never from an intercepted request.
    workspace = str(UUID(base.split("/")[-1]))
    if (base != "/workspaces/" + workspace or term not in {"RitmQA", "LipsaRitmQA", "PoartaQA", "Verde"}
            or "planning.read" not in grants):
        raise AssertionError("M055 — eveniment, termen sau acces la căutare neconfirmat.")
    paths = (base[1:] + "/search?q=" + term,)
    if "document.read" in grants:
        paths += ("documents?workspaceId=" + workspace + "&search=" + term,)
    return paths
