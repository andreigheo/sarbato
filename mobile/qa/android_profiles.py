"""Contexte QA pentru AVD Sarbato după pregătirea din android-registration.sh."""
from contextlib import contextmanager
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
from types import SimpleNamespace

__all__ = ("profile", "talkback")


def _load(name):
    path = Path(__file__).with_name(f"android-registration-{name}.py")
    spec = spec_from_file_location(f"_android_registration_{name}", path)
    if spec is None or spec.loader is None:
        raise ImportError(str(path))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_layout = _load("layout")
_access = _load("accessibility")


@contextmanager
def profile(name):
    """Aplică profilul cerut și expune utilitarele de măsurare și captură."""
    if name not in _layout.PROFILES:
        raise ValueError(f"Profil necunoscut — {name}")
    original = _layout.display()
    try:
        _layout.configure(_layout.PROFILES[name])
        yield _layout
    finally:
        _layout.configure(original)


def _check_reader():
    _access.require(_access.bound() and _access.get("secure", _access.TOUCH) == "1",
                    "TalkBack sau explorarea tactilă este inactivă.")
    window = _access.shell("dumpsys", "window")
    _access.require(any("mCurrentFocus=" in line and f" {_access.PKG}/" in line
                        for line in window.splitlines()), "Sarbato nu este în prim-plan.")


def _tab():
    _check_reader()
    _access.shell("input", "keyevent", "KEYCODE_TAB")
    sleep(.9)
    _check_reader()


@contextmanager
def talkback():
    """Activează TalkBack pe pagina curentă. Evită UI Automator în acest bloc."""
    original = _access.save_settings()
    try:
        _access.start_reader_on_device()
        _check_reader()
        yield SimpleNamespace(tab=_tab, check=_check_reader, bound=_access.bound,
                              adb=_access.adb, shell=_access.shell)
    finally:
        _access.restore(original)
