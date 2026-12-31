"""M022/M023 · private partial draft with a fixed date. Never complete the event setup."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from android_profiles import _layout as ui, profile
from android_event_identity_profiles import BASE
from android_home_layout import walk
spec = spec_from_file_location("summary", Path(__file__).with_name("android-setup-summary.py"))
summary = module_from_spec(spec)
spec.loader.exec_module(summary)
runner, resume, c, w, qa, require = summary.runner, summary.resume, summary.c, summary.w, summary.qa, summary.require


def resume_after_remote_save(owner, base, draft, label, frame):
    """Update only the synthetic draft while Android still shows the previous step."""
    from urllib.request import Request
    route = base + "/onboarding"
    require(qa.api._request(owner, route) == draft, "Schița s-a schimbat înaintea probei.")
    if frame == "M022":
        change = dict(currentStep=5, location=dict(country="România", city="Brașov", venueSelected=False, confirmed=True),
                      guests=dict(guestCount="86", confirmed=True))
    else:
        require(frame == "M023" and draft["currentStep"] == 5
                and all(draft[k].get("confirmed") is True for k in summary.prefs.FIRST[:4])
                and not any(draft[k].get("confirmed") for k in
                            ("budget", "style", "existingProgress", "planningPreferences")),
                "M023 — schița nu are exact doi pași completați.")
        change = dict(currentStep=7, budget=dict(budget="50000", currency="RON", confirmed=True),
                      style=dict(styles=["garden", "traditional"], confirmed=True))
    request = Request(qa.api._BASE + route, method="PATCH", data=json.dumps(change).encode(),
                      headers={"Content-Type": "application/json", "If-Match": str(draft["version"]),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "Salvarea în cealaltă sesiune a eșuat.")
        saved = json.load(response)["data"]
    require(saved == dict(draft, **change, version=draft["version"] + 1, updatedAt=saved["updatedAt"]),
            "Conținut neașteptat după salvare.")
    c.note("remote-save", initial=draft["version"], saved=saved["version"])
    if frame == "M023":
        w.wait_page(c.TITLE, "Ai completat 2 din 4 pași", label)
    c.click(label)
    if frame == "M022":
        nodes = c.screen("Pasul 3 din 4")
        require("Bugetul și stilul" in {n.get("text") for n in nodes} and len(c.rotation.fields(nodes)) == 1
                and any(n.get("content-desc") == "Monedă · RON" for n in nodes),
                "Nu s-a deschis editorul de buget.")
        c.note("resume", previous=2, actual=3)
    else:
        summary.prefs.page(started=False)
        c.note("resume", previous=3, actual=4)
    c.capture(frame + "-after-remote-save")
    return saved


def exercise(owner):
    mode = sys.argv[2]
    frame, count, label, align = ("M022", 1, "Reia de la locație", "Poți începe deja") if mode.startswith("first-") else (
        "M023", 2, "Reia de la buget", "Continuă configurarea")
    name = mode.split("-", 1)[1]
    actions = (label, "Adaugă invitați", "Explorează modelele") if count == 1 else (
        label, "Lista de invitați", "Modele de invitații")
    c.step(frame + " · pregătirea schiței")
    c.sign_in()
    base, saved = summary.prepare(owner, steps=count)
    resume.restore_setup(label)
    c.inspect_controls(actions)
    c.capture(frame)
    if count == 2:
        import android_resume_geometry
        android_resume_geometry.check_second(c)
    c.step(frame + " · " + name)
    require(ui.display() == BASE, "Profil inițial diferit.")
    if mode == "second-focus":
        import android_resume_focus
        android_resume_focus.check_second(c)
    elif mode == "second-inflight":
        import android_resume_inflight
        android_resume_inflight.check_second(c, qa, base, saved)
    elif name == "reader":
        import android_home_reader
        android_home_reader.check(c, frame)
    elif name in ("offline", "expiry"):
        if name == "offline":
            from android_proposal_offline import resume_offline
            resume_offline(c, runner.rotation, frame)
        else:
            from android_proposal_expiry import reauthenticate
            reauthenticate(c, qa, owner, label)
        w.wait_page(c.TITLE, label)
        c.inspect_controls(actions)
        c.capture(frame + "-restored")
    elif name == "remote":
        require(mode in ("first-remote", "second-remote"), "Altă pagină.")
        saved = resume_after_remote_save(owner, base, saved, label, frame)
    elif name == "links":
        resume.wedding_shortcuts(owner, base, saved, steps=count)
        c.click(label)
        c.screen("Locul și invitații" if count == 1 else "Bugetul și stilul")
        c.capture(frame + "-resumed")
    else:
        with profile(name):
            c.screen(c.TITLE)
            walk(c, name, frame, actions, align)
    require(ui.display() == BASE, "Profil nerestaurat.")
    summary.audit(owner, base, saved)
    c.failure_logout()
    c.login.qa.no_saved_session()
    c.note("logout", success=True)


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise)
        print("PASS", sys.argv[2], "schiță intactă.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
