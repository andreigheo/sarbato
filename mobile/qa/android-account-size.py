"""M004–M007. Reuse Android checks and one offline email verification journey."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import signal
import sys

from android_profiles import _load


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    roles = _load("roles")
    password, code = load("password"), load("code")
    password.form.preflight()
    code.privacy.offline()

    def role():
        roles.start()
        rows = roles.open_roles(0)
        roles.ui.capture(out / "M004.png", 500, 1055)
        roles.click(rows[1])
        roles.registration(1)
        print("PASS M004 · trei opțiuni, alegere și revenire", flush=True)

    def rules():
        password.reference(out / "M005.png")
        print("PASS M005 · validare și ștergere", flush=True)

    failures = []
    checks = [("M004", role), ("M005", rules)]
    if sys.argv[2:] != ["form"]:
        checks.append(("M006/M007", lambda: code.exercise(out, capture_empty=True)))
    for frame, check in checks:
        try:
            check()
        except RuntimeError as error:
            failures.append(frame)
            print(f"FAIL {frame} · {error}", flush=True)
        finally:
            roles.shell("am", "force-stop", roles.local.PKG)
    if failures:
        sys.exit("Verificări incomplete " + ", ".join(failures))


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    run(Path(sys.argv[1]))
