"""Finish an interrupted, dedicated localQa journey using only its confirmed synthetic title."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from hashlib import sha256
import re
import socket
import errno
import time
import sys
import json
import os
import struct
import subprocess
from uuid import UUID

spec = spec_from_file_location("work", Path(__file__).with_name("android-workspace-tour.py"))
w = module_from_spec(spec)
spec.loader.exec_module(w)
c = w.tour
port = int(sys.argv[1])
title = sys.argv[2]
w.installed_apk()
if port == 0 and re.fullmatch(r"finished-[A-Za-z0-9]{6}", title):
    run = Path("/tmp") / ("sarbato-registration-" + title.split("-")[1])
    probe = run / "reschedule-flow"
    w.require(not run.is_symlink() and not probe.is_symlink() and
              run.stat().st_uid == probe.stat().st_uid == os.getuid() and
              (probe/"reopened.png").is_file() and (probe/"audit.json").is_file() and
              (run/"device-settings.txt").read_text().splitlines() == ["0","1.0","no","0"] and
              w.local.shell("wm","size").split()[-1] == b"500x1055" and
              w.local.shell("wm","density").split()[-1] == b"200" and
              not w.local.adb("reverse","--list").strip(), "Profil final neconfirmat.")
    w.login.qa.no_saved_session()
    print("Sesiune închisă, fără releu. Se restabilește ecranul.")
    sys.exit(0)
guest_reveal = re.fullmatch(r"(?:reveal|panels)-[A-Za-z0-9]{6}",title)
schedule = re.fullmatch(r"(?:schedule|moments|catalog|estimate)-[A-Za-z0-9]{6}",title)
options = re.fullmatch(r"options-([A-Za-z0-9]{6})-(Forumul[0-9a-f]{8})", title)
profile_run = re.fullmatch(r"professional-([A-Za-z0-9]{6})-(Forum[0-9a-f]{8})", title)
if profile_run:
    run = Path("/tmp") / ("sarbato-registration-" + profile_run[1])
    probe = run / "vendor-profile-flow"
    marker = run / "vendor-profile-flow.event"
    title = profile_run[2]
    w.require(port > 1024 and all(not p.is_symlink() and p.stat().st_uid == os.getuid()
              for p in (run,probe,marker,run/"device-settings.txt",probe/"private-profile.png"))
              and run.stat().st_mode & 0o077 == 0 and marker.read_text().strip() == title
              and (probe/"private-profile.png").is_file() and not (probe/"audit.json").exists()
              and (run/"device-settings.txt").read_text().splitlines() == ["0","1.0","no","0"]
              and w.local.shell("wm","size").split()[-1] == b"500x1055"
              and w.local.shell("wm","density").split()[-1] == b"200",
              "Profilul profesional de test nu a putut fi confirmat.")
if options:
    # Only the interrupted organizer profile, with the exact title transcribed
    # from M178 by the operator. This fixture has neither a plan nor an .event file.
    run = Path("/tmp") / ("sarbato-registration-" + options[1])
    probe = run / "guest-options-organizer"
    settings = run / "device-settings.txt"
    frames = ("M178.png", "M179.png", "M180.png", "M180-summary.png")
    w.require(1024 < port < 65536 and port not in (4000, 59000)
              and all(not p.is_symlink() and p.stat().st_uid == os.getuid() for p in (run, probe, settings))
              and run.stat().st_mode & 0o077 == 0 and settings.is_file()
              and settings.read_text().splitlines() == ["0","1.0","no","0"]
              and not list(run.glob("fixture-*")) and not list(run.glob("*.event"))
              and 0 <= time.time() - settings.stat().st_mtime < 3600,
              "Directorul probei RSVP nu este confirmat.")
    names = {p.name for p in probe.iterdir()}
    w.require(names and names == set(frames[:len(names)]), "Dovezi RSVP lipsă sau amestecate.")
    for frame in frames[:len(names)]:
        image = probe / frame
        w.require(not image.is_symlink() and image.is_file() and image.stat().st_uid == os.getuid()
                  and image.stat().st_mtime >= settings.stat().st_mtime,
                  "Captură RSVP externă sau anterioară probei.")
        with image.open("rb") as source:
            w.require(source.read(24) == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">II", 500, 1058),
                      "Captura RSVP nu corespunde profilului.")
    w.require(not any(other != settings and other.stat().st_mtime >= settings.stat().st_mtime
                      for other in Path("/tmp").glob("sarbato-registration-*/device-settings.txt")
                      if not other.parent.is_symlink() and not other.is_symlink() and other.stat().st_uid == os.getuid()),
              "Există o rulare Android mai recentă.")
    w.require(w.local.shell("wm","size").split()[-1] == b"500x1058"
              and w.local.shell("wm","density").split()[-1] == b"200"
              and w.local.shell("settings","get","system","font_scale").strip() == b"1.0"
              and w.local.shell("settings","get","global","animator_duration_scale").strip() == b"0"
              and w.local.shell("cmd","uimode","night").split()[-1] == b"no"
              and w.local.shell("settings","get","secure","show_ime_with_hard_keyboard").strip() == b"0",
              "Profilul Android al organizatorului diferă.")
    title = options[2]
elif schedule and title.startswith("estimate-"):
    run = Path("/tmp") / ("sarbato-registration-" + title.split("-")[1])
    probe = run / "setup-budget"
    settings = run / "device-settings.txt"
    names = {"M012.png","M012-eur.png","M012-advanced.png","M012-resumed.png"}
    w.require(1024 < port < 65536 and port not in (4000,59000)
              and all(not p.is_symlink() and p.stat().st_uid == os.getuid() for p in (run,probe,settings))
              and run.stat().st_mode & 0o077 == 0 and not list(run.glob("*.event"))
              and not list(run.glob("fixture-*")) and 0 <= time.time()-settings.stat().st_mtime < 3600
              and settings.read_text().splitlines() == ["0","1.0","no","0"]
              and {p.name for p in probe.iterdir()} == names
              and all(p.is_file() and not p.is_symlink() for p in probe.iterdir())
              and w.local.shell("wm","size").split()[-1] == b"500x1055",
              "Probă de estimare neconfirmată.")
elif schedule:
    run = Path("/tmp") / ("sarbato-registration-" + title.split("-")[1])
    moments = title.startswith("moments-")
    catalog = title.startswith("catalog-")
    probe = run / ("catalog-combined" if catalog else "moments-editor-flow" if moments else "reschedule-flow")
    if catalog:
        w.require(run.stat().st_mode & 0o077 == 0 and not list(run.glob("*.event")) and
                  0 <= time.time() - (run/"device-settings.txt").stat().st_mtime < 3600 and
                  all((probe / name).is_file() and not (probe / name).is_symlink()
                      for name in ("conference.png","M115.png","M115-combined.png","M115-theme.png")),
                  "Probă de catalog neconfirmată.")
    proof = (run/"device-settings.txt").read_text().splitlines() == ["0","1.0","no","0"] if moments or catalog else all(
        (probe / (frame + ".png")).is_file() for frame in ("M199","M200","M201-cancel","M201"))
    w.require(1024 < port < 65536 and not run.is_symlink() and not probe.is_symlink() and
              run.stat().st_uid == probe.stat().st_uid == os.getuid() and proof and
              not (probe/"audit.json").exists() and not list(run.glob("fixture-*")) and
              w.local.shell("wm","size").split()[-1] == b"500x1056", "Probă de program neconfirmată.")
elif re.fullmatch(r"(?:family|extended)-[A-Za-z0-9]{6}", title):
    run = Path("/tmp") / ("sarbato-registration-" + title.split("-")[1])
    extended = title.startswith("extended-")
    probe = run / ("guest-extended" if extended else "guest-options-flow")
    expected = {"M070.png", "M071.png", "M181.png", "M182.png"} if extended else set()
    settings = run / "device-settings.txt"
    w.require(1024 < port < 65536 and port not in (4000, 59000)
              and all(not p.is_symlink() and p.stat().st_uid == os.getuid() for p in (run,probe,settings))
              and run.stat().st_mode & 0o077 == 0
              and settings.read_text().splitlines() == ["0","1.0","no","0"]
              and 0 <= time.time() - settings.stat().st_mtime < 3600
              and not list(run.glob("fixture-*")) and not list(run.glob("*.event"))
              and all((probe/name).is_file() and not (probe/name).is_symlink() for name in expected)
              and {p.name for p in probe.iterdir()} <= (expected | {"M072.png","expired.png"} if extended else {"M181.png","M182.png","M183.png"})
              and w.local.shell("wm","size").split()[-1] == b"500x1056"
              and w.local.shell("wm","density").split()[-1] == b"200",
              "Probă M181–183 neconfirmată.")
    try:
        w.login.qa.no_saved_session()
        guest_reveal = True
    except Exception:
        # A termination during sign-in, before the synthetic event exists.
        visible = {n.get("text") for n in w.local.snapshot() if n.get("package") == w.local.PKG}
        w.require(not any(probe.iterdir()) and {w.login.EMPTY, "Deconectare", "TM"} <= visible,
                  "Contul gol de test nu este vizibil.")
        title = w.login.EMPTY
elif guest_reveal:
    run = Path("/tmp") / ("sarbato-registration-" + title.split("-")[1])
    probe = run / ("guest-panels" if title.startswith("panels-") else "guest-reveal-flow")
    w.require(1024 < port < 65536 and not run.is_symlink() and not probe.is_symlink()
              and run.stat().st_uid == probe.stat().st_uid == os.getuid()
              and (probe/"M286.png").is_file() and (probe/"M287.png").is_file()
              and not (probe/"audit.json").exists()
              and w.local.shell("wm","size").split()[-1] == b"500x1281", "Probă M286–287 neconfirmată.")
    w.login.qa.no_saved_session()
elif re.fullmatch(r"canvas-(?:profiles|talkback|tabs|conflict|name|return|expiry)-[A-Za-z0-9]{6}",title):
    kind, suffix = title.rsplit("-",1)
    run = Path("/tmp") / ("sarbato-registration-" + suffix)
    probe = run / kind
    marker = run / "device-settings.txt"
    w.require(1024 < port < 65536 and port not in (4000,59000)
              and all(not item.is_symlink() and item.stat().st_uid == os.getuid()
                      for item in (run,probe,marker))
              and run.stat().st_mode & 0o077 == 0 and probe.is_dir()
              and set(run.iterdir()) == {probe,marker} and not (probe/"audit.json").exists()
              and marker.read_text().splitlines() == ["0","1.0","no","0"]
              and 0 <= time.time()-marker.stat().st_mtime < 3600
              and not any(other.stat().st_mtime > marker.stat().st_mtime
                          for other in Path("/tmp").glob("sarbato-registration-*/device-settings.txt")
                          if not other.is_symlink() and not other.parent.is_symlink()
                          and other.stat().st_uid == os.getuid())
              and w.local.shell("wm","size").split()[-1] == b"500x1055"
              and w.local.shell("wm","density").split()[-1] == b"200",
              "Proba M062 întreruptă nu a putut fi confirmată.")
    # failure_logout also checks the event label before using the in-app logout.
    title = "Ana & Mihai"
elif re.fullmatch(r"venue-[A-Za-z0-9]{6}", title):
    run = Path("/tmp") / ("sarbato-registration-" + title.split("-")[1])
    probe = run / "generation-venue"
    marker = run / "generation-venue.event"
    settings = run / "device-settings.txt"
    w.require(1024 < port < 65536 and port not in (4000, 59000)
              and all(not item.is_symlink() and item.stat().st_uid == os.getuid()
                      for item in (run, probe, marker, settings))
              and run.stat().st_mode & 0o077 == 0 and set(run.iterdir()) == {probe, marker, settings}
              and re.fullmatch(r"Forum[0-9a-f]{8}", marker.read_text().strip())
              and settings.read_text().splitlines() == ["0","1.0","no","0"]
              and 0 <= time.time() - settings.stat().st_mtime < 3600
              and (probe/"M017.png").is_file() and not (probe/"audit.json").exists()
              and w.local.shell("wm","size").split()[-1] == b"500x1055"
              and w.local.shell("wm","density").split()[-1] == b"200", "Probă M017 neconfirmată.")
    title = "Ana & Mihai"
elif re.fullmatch(r"location-[A-Za-z0-9]{6}", title):
    run = Path("/tmp") / ("sarbato-registration-" + title.split("-")[1])
    probe = run / "location-flow"
    w.require(1024 < port < 65536 and not run.is_symlink() and not probe.is_symlink()
              and run.stat().st_uid == probe.stat().st_uid == os.getuid()
              and not (probe/"audit.json").exists() and not list(run.glob("fixture-*"))
              and (run/"device-settings.txt").read_text().splitlines() == ["0","1.0","no","0"]
              and w.local.shell("wm","size").split()[-1] == b"500x1056", "Probă M141 neconfirmată.")
    title = "Ana & Mihai"
elif re.fullmatch(r"(?:preflight|coverphoto|creative)-[A-Za-z0-9]{6}",title):
    run = Path("/tmp") / ("sarbato-registration-" + title.split("-")[1])
    cover = title.startswith("coverphoto-")
    creative = title.startswith("creative-")
    probe = run / ("creative-flow" if creative else "cover-photo-flow" if cover else "preflight-flow")
    evidence = ("M127.png", "M128.png", "M129.png", "M127-applied.png") if cover else ("M113.png","M113-actions.png")
    if creative:
        evidence = ("M064.png","M064-reference.png","M114-pro.png","M114-unavailable.png")
        w.require((run/"device-settings.txt").read_text().splitlines() == ["0","1.0","no","0"] and
                  run.stat().st_mode & 0o077 == 0 and not list(run.glob("fixture-*")) and
                  0 <= time.time() - (run/"device-settings.txt").stat().st_mtime < 3600, "Probă atelier neconfirmată.")
    size = b"500x1056" if cover else b"500x1055"
    w.require(1024 < port < 65536 and not run.is_symlink() and not probe.is_symlink()
              and run.stat().st_uid == probe.stat().st_uid == os.getuid()
              and all((probe / item).is_file() for item in evidence)
              and not (probe/"audit.json").exists()
              and w.local.shell("wm","size").split()[-1] == size, "Probă de invitație neconfirmată.")
    title = "Ana & Mihai"
else:
    w.require(re.fullmatch(r"(Studio|Forum|Echipa)[0-9a-f]{8}", title) and (port == 0 or 1024 < port < 65536), "Profil neconfirmat.")
routes = w.local.adb("reverse", "--list").strip().splitlines()
storage = [route for route in routes if route.split()[-2:] == [b"tcp:59000", b"tcp:59000"]]
if options:
    w.require(not storage and len(routes) == 1, "Altă probă are o redirecționare activă.")


def guide_fixture():
    if not re.fullmatch(r"Forum[0-9a-f]{8}", title):
        return None
    plans = list(Path("/tmp").glob(f"sarbato-registration-*/fixture-{title}.json"))
    if len(plans) != 1 or not (plans[0].parent / "guest-guide-flow").is_dir():
        return None
    plan, = plans
    root = plan.parent
    probe, marker = root / "guest-guide-flow", root / "guest-guide-flow.event"
    settings = root / "device-settings.txt"
    w.require(all(not p.is_symlink() and p.stat().st_uid == os.getuid()
                  for p in (root, probe, plan, marker, settings))
              and root.stat().st_mode & 0o077 == 0 and plan.is_file() and marker.is_file()
              and marker.read_text().strip() == title and not (probe / "audit.json").exists()
              and settings.read_text().splitlines() == ["0","1.0","no","0"]
              and w.local.shell("wm","size").split()[-1] == b"500x1056"
              and w.local.shell("wm","density").split()[-1] == b"200",
              "Profilul ghidului privat nu corespunde.")
    user, workspace, tier, recorded = json.loads(plan.read_text())
    w.require(tier == "PRO" and recorded == title and str(UUID(user)) == user
              and str(UUID(workspace)) == workspace and 0 <= time.time() - plan.stat().st_mtime < 3600,
              "Planul ghidului privat nu corespunde.")
    if storage:
        image = probe / "M185-member.png"
        w.require(port not in (0, 4000, 59000) and not image.is_symlink() and image.is_file()
                  and image.stat().st_uid == os.getuid() and image.stat().st_mtime >= plan.stat().st_mtime,
                  "Lipsește dovada M185 înaintea deschiderii selectorului.")
        with image.open("rb") as stream:
            w.require(stream.read(24) == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">II", 500, 1056),
                      "Profil incorect pentru M185.")
    else:
        w.require(not any((root / f"guest-guide-flow.source{i}.json").exists() for i in (1, 2)),
                  "Jurnale de imagini fără releul de stocare.")
    w.login.qa.no_saved_session()
    return plan


def clean_guide_sources(plan):
    # Only URIs journaled by this guide, never a MediaStore collection or filename search.
    # Pin the outputs of gallery.test_pattern() and palette.make_png() independently.
    allowed = ("e03e37c724ad42df742ce693311342d81a06e5b3b169454db3a7d816fb648bce",
               "c5ebd290bf3216fb21f27370b4aae170c9b5df73793a0fd1e8e9d93d1f73471d")
    workspace = json.loads(plan.read_text())[1]
    verified = {}

    def present(uri, name, digest):
        row = w.local.shell("content", "query", "--uri", uri, "--projection", "_display_name").strip()
        if row == b"No result found.":
            return False
        w.require(row == b"Row: 0 _display_name=" + name.encode("ascii")
                  and sha256(w.local.adb("exec-out", "content", "read", "--uri", uri)).hexdigest() == digest,
                  "Sursa PNG a fost înlocuită sau modificată.")
        return True

    for slot, digest in enumerate(allowed, 1):
        record = plan.parent / f"guest-guide-flow.source{slot}.json"
        w.require(not record.is_symlink(), "Jurnal PNG extern.")
        if not record.exists():
            continue
        w.require(record.is_file() and record.stat().st_uid == os.getuid()
                  and record.stat().st_mtime >= plan.stat().st_mtime, "Jurnal PNG neconfirmat.")
        entry = json.loads(record.read_text())
        uri, name = entry["uri"], entry["name"]
        w.require(entry == dict(title=title, workspace=workspace, port=port, name=name, uri=uri, digest=digest)
                  and re.fullmatch(r"content://media/external_primary/downloads/[1-9][0-9]*", uri)
                  and re.fullmatch(r"QA[0-9a-f]{12}4[0-9a-f]{3}\.png", name)
                  and uri not in verified, "Altă imagine, probă sau instanță NestJS.")
        verified[uri] = record, name, digest, present(uri, name, digest)
    for uri, (record, name, digest, exists) in verified.items():
        w.require(w.local.adb("reverse", "--list").strip().splitlines() == routes
                  and present(uri, name, digest) == exists, "Sursa sau releul s-a schimbat.")
        if exists:
            w.local.shell("content", "delete", "--uri", uri)
            w.require(not present(uri, name, digest), "Sursa PNG nu a fost curățată.")
        record.unlink()
    print("Ghid privat · jurnale PNG închise", len(verified))


guide = guide_fixture()


def verified_storage_test(journal):
    if guide == journal:
        return True
    root = journal.parent
    plan, recorded = json.loads(journal.read_text())[2:]
    if recorded != title:
        return False
    if plan == "PLUS":
        return (root / "documents-flow").is_dir()
    if plan != "PRO":
        return False
    for mode, height, image in (("gallery-moderation", 1055, "M105-list.png"),
                                ("gallery-flow", 1056, "M226.png")):
        marker, probe = root / (mode + ".event"), root / mode
        if marker.is_file() and not marker.is_symlink() and marker.stat().st_uid == os.getuid() and \
                marker.read_text().strip() == title and not probe.is_symlink() and (probe / image).is_file() and \
                not (probe / "audit.json").exists() and w.local.shell("wm","size").split()[-1] == f"500x{height}".encode():
            return True
    return False


if storage:
    pending = list(Path("/tmp").glob(f"sarbato-registration-*/fixture-{title}.json"))
    w.require(len(storage) == 1 and len(pending) == 1 and title.startswith("Forum")
              and not pending[0].is_symlink() and not pending[0].parent.is_symlink()
              and pending[0].stat().st_uid == pending[0].parent.stat().st_uid == os.getuid()
              and verified_storage_test(pending[0])
              and [r.split()[-2:] for r in routes if r not in storage] == [[b"tcp:4000", f"tcp:{port}".encode()]],
              "Mapare pentru stocare neconfirmată.")
if port == 0:
    # Relay already retired by an earlier cleanup; require the interrupted local fixture.
    pending = list(Path("/tmp").glob(f"sarbato-registration-*/fixture-{title}.json"))
    w.require(not routes and len(pending) == 1 and not pending[0].is_symlink()
              and not pending[0].parent.is_symlink() and pending[0].stat().st_uid == os.getuid()
              and pending[0].parent.stat().st_uid == os.getuid(), "Reluare neconfirmată.")
else:
    w.require(storage or len(routes) == 1 and routes[0].split()[-2:] == [b"tcp:4000", f"tcp:{port}".encode()], "Alt releu.")
    with socket.socket() as stale:
        deadline = time.monotonic() + 70
        while True:
            try:
                stale.bind(("127.0.0.1", port))
                break
            except OSError as exc:
                if options or guide or exc.errno != errno.EADDRINUSE or time.monotonic() >= deadline:
                    raise
                time.sleep(3)
        w.require(w.local.adb("reverse", "--list").strip().splitlines() == routes, "Releul s-a schimbat.")
        if options:
            # Refuse to replace a different journey, even with a dead relay.
            visible = {node.get("text", "").strip() for node in w.local.snapshot()
                       if node.get("package") == w.local.PKG}
            markers = {title, "Formular RSVP", "Întrebare nouă", "Test formular", "Testează formularul",
                       "Verifică răspunsul de test", "Testez un grup care permite însoțitor",
                       "Înapoi la formular", "Publică schița salvată", "Răspuns și modificări",
                       "Întrebări pentru cei care participă", "Formular publicat · v2"}
            summary = any(text.startswith(w.SESSION + " · ") and
                          text.endswith("Test local. Nu s-a trimis niciun răspuns.") for text in visible)
            w.require((visible.intersection(markers) or summary) and {p.name for p in probe.iterdir()} == names
                      and not any(re.fullmatch("Forumul[0-9a-f]{8}", text) and text != title for text in visible)
                      and w.local.adb("reverse", "--list").strip().splitlines() == routes,
                      "Proba RSVP nu mai este în prim-plan.")
        if storage:
            if guide:
                clean_guide_sources(guide)
            w.local.adb("reverse", "--remove", "tcp:59000")
            print("Maparea temporară MinIO a fost eliminată.")
        w.local.adb("reverse", "--remove", w.rotation.DEVICE_PORT)
if guest_reveal:
    w.login.stop_localqa()
    w.login.qa.no_saved_session()
    w.rotation.port_free()
    print("PASS · vizualizator închis, fără sesiune sau redirecționare rămasă.")
    sys.exit(0)
c.TITLE = title
provider = "Atelier" + title[-8:] if profile_run else None
if re.fullmatch(r"Forum[0-9a-f]{8}", title):
    probes = list(Path("/tmp").glob(f"sarbato-registration-*/fixture-{title}.json"))
    if len(probes) == 1 and (probes[0].parent/"vendor-contract-flow.organization").is_file():
        root = probes[0].parent
        marker = root / "vendor-contract-flow.organization"
        w.require(not root.is_symlink() and not marker.is_symlink() and
                  marker.stat().st_uid == root.stat().st_uid == os.getuid() and
                  (root/"vendor-contract-flow.event").read_text().strip() == title and
                  (root/"vendor-contract-flow").is_dir() and
                  json.loads(probes[0].read_text())[2:] == ["PRO",title], "Alt profil de furnizor.")
        provider = marker.read_text().strip()
        w.require(re.fullmatch(r"AtelierQA[0-9a-f]{10}",provider), "Organizație de test neconfirmată.")
with w.qa.private_api(journey=True):
    profile = w.local.shell("wm","size").split()[-1].decode()
    w.require(profile in {"500x1050","500x1052","500x1054","500x1055","500x1056","500x1057","500x1058","500x1281"}, "Profil nerecunoscut.")
    w.rotation.preflight(int(profile.split("x")[1]), logout_only=True)
    with w.rotation.reverse(w.rotation.API[1]):
        if storage:
            for _ in range(4):
                visible = {n.get("package") for n in w.local.snapshot() if n.get("package")}
                if not visible or not visible <= {"com.google.android.documentsui","com.android.documentsui"}:
                    break
                c.back()
                time.sleep(.5)
        if provider:
            try:
                w.login.qa.no_saved_session()
            except Exception:
                w.login.stop_localqa()
                c.launch()
                w.rotation.tap(w.login.welcome())
                c.screen("Unde vrei să intri?")
                c.click("Cont de furnizor")
                w.wait_page("Organizațiile mele", provider, "Furnizor · Proprietar")
                c.click("Înapoi la spațiile mele")
                c.screen("Unde vrei să intri?")
                c.click("Deconectare")
                w.login.welcome()
        elif options:
            c.launch()
            w.rotation.tap(w.login.welcome())
            nodes = w.wait_page("Evenimentele mele", title, "Deconectare")
            labels = [node.get("text", "") for node in nodes]
            w.require(labels.count(title) == 1 and "TM" in labels and w.login.EMPTY not in labels
                      and len([n for n in nodes if n.get("content-desc") == "Setările contului"]) == 1,
                      "Identitatea organizatorului sintetic diferă.")
            c.click("Deconectare")
            w.login.welcome()
        elif schedule:
            c.launch()
            w.rotation.tap(w.login.welcome())
            nodes = c.screen("Evenimentele mele")
            matches = [n for n in nodes if re.fullmatch("Forum[0-9a-f]{8}", n.get("text") or "")]
            w.require(len(matches) == 1, "Cont de test neașteptat.")
            c.click("Deconectare")
            w.login.welcome()
        else:
            c.failure_logout()
    w.login.stop_localqa()
    w.login.qa.no_saved_session()
    w.rotation.port_free()
    if not options and title.startswith("Forum"):
        journals = list(Path("/tmp").glob(f"sarbato-registration-*/fixture-{title}.json"))
        w.require(len(journals) <= 1, "Jurnale de test ambigue.")
        if journals:
            journal, = journals
            w.require(not journal.parent.is_symlink() and not journal.is_symlink()
                      and journal.parent.stat().st_uid == os.getuid()
                      and journal.stat().st_uid == os.getuid(), "Jurnal extern.")
            user, event, plan, recorded = json.loads(journal.read_text())
            w.require(recorded == title and plan in ("PRO", "PLUS"), "Alt profil de test.")
            if (journal.parent / "import-flow").is_dir() and profile == "500x1281":
                status = subprocess.run(["node", str(Path(__file__).with_name("android-import-status.cjs")),
                                         str(UUID(user)), str(UUID(event)), title],
                                        env={"PATH": os.environ["PATH"]}, timeout=18,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                if status.returncode == 0:
                    (journal.parent / "import-flow" / "interrupted-job.json").write_bytes(status.stdout)
            result = subprocess.run(["node", str(Path(__file__).with_name("android-test-plan.cjs")),
                                     "finish", str(UUID(user)), str(UUID(event)), plan, title],
                                    env={"PATH": os.environ["PATH"]}, timeout=18,
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            w.require(result.returncode == 0 and result.stdout == b"ok", "Planul de test nu s-a închis.")
            journal.unlink()
            print("Planul sintetic a revenit la Gratuit.")
print("PASS · sesiune localQa închisă, fără redirecționare rămasă.")
