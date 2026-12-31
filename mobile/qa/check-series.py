#!/usr/bin/env python3
"""Verifică documentele și probele cadrelor selectate, fără verdict vizual."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
import runpy
from urllib.parse import unquote, urlsplit

QA = Path(__file__).resolve().parent
ROOT = QA.parents[1]
DESIGN = QA.parent / "design-qa.md"
REGISTER = ROOT / "docs/mobile/ECRANE.md"
EVIDENCE = runpy.run_path(str(QA / "check-evidence.py"))


def links(text, source):
    for angle, plain in EVIDENCE["LINK"].findall(text):
        url = urlsplit(angle or plain)
        if not (url.scheme or url.netloc) and url.path and not url.path.startswith("/"):
            yield (source.parent / unquote(url.path)).resolve()


def decision(text):
    # M002 starts with a historical "În lucru" followed by a dated verdict.
    status = ""
    for line in text.splitlines():
        if re.match(r"^\*\*(Verdict Android|Confirmare vizuală)\b", line, re.I):
            line = line[2:].partition("**")[2].strip()
            status = ""
        line = re.sub(r"^(?:- )?\*\*Decizie\*\*\s*[—:-]\s*", "", line, flags=re.I)
        match = re.match(r"^(?:\*\*)?(Confirmat QA Android|Confirmat|În verificare|În lucru|"
                         r"În așteptare|Blocat|Referință)(?=\.|\*\*| pentru |$)", line, re.I)
        if match:
            status = match[1]
    return status


def status_key(status):
    return status.casefold().removesuffix(" qa android")


def integrity(frame, section):
    output = StringIO()
    with redirect_stdout(output):
        failed = EVIDENCE["check"](frame)
    lines = output.getvalue().splitlines()
    errors = [line for line in lines if line.startswith("Eroare — ")]
    if frame == "M001":
        # check() expects a standalone report. Waive only that exact error.
        missing = "Eroare — raport.md lipsește sau este gol"
        if section and missing in errors:
            errors.remove(missing)
            failed = bool(errors)
        for target in links(section, DESIGN):
            if not target.is_relative_to(ROOT) or not target.is_file() or not target.stat().st_size:
                errors.append(f"Eroare — legătură invalidă în design-qa.md — {target}")
    else:
        for line in lines:
            if line.startswith("Notă — "):
                print(line)
    for error in errors:
        print(error)
    return bool(failed or errors)


def check_frame(frame, design, registry):
    sections = [s for s in re.split(r"(?m)^##[ \t]+", design)[1:] if re.match(rf"{frame}\b", s)]
    section = sections[0] if len(sections) == 1 else ""
    rows = [line.strip().strip("|").split("|") for line in registry.splitlines()
            if re.match(rf"^\|\s*\[{frame}\]", line)]
    row = rows[0] if len(rows) == 1 and len(rows[0]) == 8 else []
    report = DESIGN if frame == "M001" else QA / frame / "raport.md"
    issues = []
    if not section:
        issues.append("secțiune absentă sau duplicată în design-qa.md")
    elif report != DESIGN and report not in links(section, DESIGN):
        issues.append("design-qa.md nu trimite la fișa cadrului")
    if not row:
        issues.append("rând absent, duplicat sau invalid în ECRANE.md")
    elif report not in links(row[5], REGISTER):
        issues.append("coloana Android nu trimite la fișa cadrului")

    text = section
    if report != DESIGN:
        text = report.read_text(encoding="utf-8") if report.is_file() else ""
    recorded = decision(text)
    registered = row[-1].strip() if row else ""
    if not recorded or not registered:
        issues.append("decizie absentă sau nerecunoscută")
    elif status_key(recorded) != status_key(registered):
        issues.append("decizii diferite între fișă și registru")
    print(f"{frame} · fișă {recorded or '—'} · registru {registered or '—'}")
    failed = integrity(frame, section)
    for issue in issues:
        print("Eroare —", issue)
    return bool(failed or issues)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", nargs="+", metavar="Mxxx")
    frames = list(dict.fromkeys(parser.parse_args().frames))
    if not all(re.fullmatch(r"M[0-9]{3}", frame) for frame in frames):
        parser.error("Folosește identificatori de forma M005.")
    try:
        design = DESIGN.read_text(encoding="utf-8")
        registry = REGISTER.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        parser.exit(1, f"Eroare — {error}\n")
    failures = 0
    for frame in frames:
        try:
            failures += check_frame(frame, design, registry)
        except (OSError, ValueError) as error:
            print(f"{frame} · eroare — {error}")
            failures += 1
    print(f"{len(frames)} cadre · {failures} cu erori documentare · fără verdict vizual")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
