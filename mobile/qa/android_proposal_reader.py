"""M016 · native keyboard sequence with TalkBack, including edit buttons."""
from android_profiles import talkback, _layout as ui
from android_generation_reader import hierarchy


def exercise(c, labels, total):
    c.step("M016 · Tab și TalkBack")
    with talkback() as reader:
        # Hidden rows in the collapsed group still exist in the native hierarchy.
        kinds = ["ImageButton"] + ["CheckBox", "ImageButton"] * total + ["Button"] * 5
        order = list(range(9)) + list(range(len(kinds)-5, len(kinds)))
        for index, expected in enumerate(order):
            reader.tab()
            controls = [(kind, state) for kind, flags, state in hierarchy(reader)
                        if flags[1:2] == "F" and "C" in flags and kind in ("ImageButton", "CheckBox", "Button")]
            actual = [kind for kind, _ in controls]
            if actual != kinds:
                c.note("hierarchy", roles=actual)
                raise AssertionError("Structură nativă diferită.")
            focused = [i for i, (_, state) in enumerate(controls) if state[1:2] == "F"]
            c.note("focus", expected=expected, observed=focused, label=labels[index])
            ui.require(focused == [expected], "Ordine de navigare incorectă.")
            ui.capture(c.target / f"M016-tab-{index:02d}.png", 500, 1055)
            reader.check()
