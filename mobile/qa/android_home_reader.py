"""M017 · native keyboard focus order on the applied plan with TalkBack."""
from android_profiles import talkback, _layout as ui
from android_generation_reader import hierarchy


def check(c, frame="M017"):
    first = ["ImageButton", "Button", "Button"] + (["Button"] if frame == "M017" else ["LinearLayout"] * 2)
    visited = []
    roles = None
    with talkback() as reader:
        for index in range(40):
            reader.tab()
            controls = [(kind, state) for kind, flags, state in hierarchy(reader)
                        if flags[1:2] == "F" and "C" in flags]
            current = [kind for kind, _ in controls]
            if roles is None:
                roles = current
                c.note("roles", controls=roles)
                ui.require(roles[:len(first)] == first
                           and roles[-5:] == ["Button"] * 5, "Lipsesc recomandarea sau navigarea.")
            ui.require(current == roles, "Comenzile s-au schimbat.")
            focus = [i for i, (_, state) in enumerate(controls) if state[1:2] == "F"]
            c.note("focus", expected=index, observed=focus)
            ui.require(focus == [index], "Ordine de focalizare diferită.")
            visited.extend(focus)
            if index < len(first) or index >= len(roles)-6:
                ui.capture(c.target / f"{frame}-tab-{index:02d}.png", 500, 1055)
            if len(visited) == len(roles):
                break
        ui.require(visited == list(range(len(roles))), "Parcurgere incompletă.")
        reader.check()
        c.note("navigation", count=len(visited), reader=True)
