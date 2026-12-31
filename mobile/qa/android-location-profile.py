"""M011 · inspect a private wedding on all profiles without writing."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("summary", Path(__file__).with_name("android-setup-summary.py"))
summary = module_from_spec(spec)
spec.loader.exec_module(summary)
runner, resume, c, w, qa, require = summary.runner, summary.resume, summary.c, summary.w, summary.qa, summary.require

def exercise(owner):
    import android_location_profiles
    c.step("M011 · profilurile formularului de nuntă")
    c.sign_in()
    base, saved = summary.prepare(owner)
    c.rotation.tap(summary.reopen()[1])
    c.screen(summary.ROWS[1][0])
    c.capture("M011")
    android_location_profiles.check(c)
    require(qa.api._request(owner, base + "/onboarding") == saved, "Salvare prematură.")
    c.failure_logout()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M011 · profiluri și TalkBack fără rescriere.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M011", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
