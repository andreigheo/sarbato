"""M061 · inspect the wedding filter from a manual event, without opening a model."""
import json
import re
from pathlib import Path
from uuid import UUID


def _library(c, w, catalog, kind, label, covers):
    count = sum(row["event"] in (kind, "all") for row in catalog)
    total = "Un model" if count == 1 else (
        f"{count} modele" if count % 100 in range(1, 20) else f"{count} de modele")
    nodes = w.wait_page("Biblioteca de modele", label, "Temă, stil și culoare", total)
    texts = {n.get("text", "") for n in nodes}
    field, = c.rotation.fields(nodes)
    saved, = [n for n in nodes if n.get("content-desc") == "Doar modele salvate"]
    selector, = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == label]
    c.require(field.get("text", "") == "" and saved.get("selected") == "false"
              and all(n.get("enabled") == "true" for n in (field, saved, selector))
              and selector.get("clickable") == "true" and set(covers[:2]) <= texts
              and texts.isdisjoint({"Reîncarcă modelele salvate", "Reîncarcă previzualizările",
                                    "Se încarcă modelele…", "Modele salvate"}),
              "M061 — căutare, filtru, favorite sau previzualizări incorecte.")
    boxes = []
    for name in covers:
        star, = [n for n in nodes if n.get("content-desc") == "Salvează " + name]
        x, y, right, bottom = map(int, re.findall(r"-?\d+", star.get("bounds")))
        c.require(star.get("clickable") == star.get("enabled") == "true"
                  and 0 <= x < right <= 500 and 0 <= y < bottom <= 1025
                  and min(right - x, bottom - y) >= 60,
                  "M061 — marcaj de salvare indisponibil, decupat sau sub 48 dp.")
        boxes.append([x, y, right, bottom])
    c.note("library-grid", kind=kind, count=count, bookmarks=boxes)
    for left, right in zip(boxes[::2], boxes[1::2]):
        c.require(left[2] <= right[0] and left[1] == right[1], "M061 — coloane inversate sau decalate.")
    if len(boxes) == 4:
        c.require(boxes[0][3] < boxes[2][1] and boxes[0][0] == boxes[2][0]
                  and boxes[1][0] == boxes[3][0], "M061 — cele două rânduri nu sunt aliniate.")
    return nodes, selector


def check(c, w, kind, owner, base):
    qa = w.qa
    host, port = c.rotation.API
    initial = {"festival": ("Festival", ("Solar", "Jazz pe acoperiș")),
               "fundraiser": ("Strângere de fonduri", ("Cortina de aur", "Metamorfoză"))}
    c.require(kind in initial and c is w.tour and c.qa is qa and not qa.private_env()
              and c.local.PKG == "ro.sarbato.mobile.localqa" and c.rotation._verified_height == 1055
              and host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
              "M061 — este necesar un eveniment de probă pe profilul 500 × 1055.")
    label, covers = initial[kind]
    c.step("M061 · filtrul local Nuntă în bibliotecă · " + label)

    def unchanged():
        event, = qa.api._request(owner, "/workspaces")
        c.require(base == "/workspaces/" + str(UUID(event["id"])) and event["title"] == c.TITLE
                  and event["eventType"] == kind and event["status"] == "active"
                  and event["role"] == "couple_owner" and "invitation.read" in event["capabilities"],
                  "M061 — eveniment, rol sau drept de citire incorect.")
        record = qa.api._request(owner, base + "/onboarding")
        c.require(record["workspaceId"] == event["id"] and record["couple"]["eventType"] == kind
                  and qa.api._request(owner, "/me/invitation-favorites")["templateIds"] == [],
                  "M061 — evenimentul sau lista de favorite nu corespunde.")
        w.assert_empty(owner, base)
        return record

    original = unchanged()
    path = Path(__file__).resolve().parents[1] / "android/src/main/assets/catalog.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    w.enter_more()
    c.click("Studio de invitații")
    _, selector = _library(c, w, catalog, kind, label, covers)
    c.rotation.tap(selector)
    c.screen("Tipul evenimentului")
    wedding, = [n for n in c.rotation.snapshot()
                if n.get("class") == "android.widget.CheckedTextView" and n.get("text") == "Nuntă"]
    c.require(wedding.get("enabled") == "true", "M061 — filtrul Nuntă nu este disponibil.")
    c.rotation.tap(wedding)
    nodes, _ = _library(c, w, catalog, "wedding", "Nuntă",
                        ("Fir de bujor", "Limoni di Amalfi", "Sub măslini", "Sidef"))
    c.require(not any(marker in n.get(key, "") for n in nodes for key in ("text", "content-desc", "hint")
                      for marker in ("@", "token=", "://")), "M061 — captură oprită pentru protejarea datelor.")
    c.capture("M061")
    c.back()
    w.wait_page(c.TITLE, "PLANUL TĂU", "Participanți", prefix=label + " · Proprietar")
    c.require(unchanged() == original, "M061 — filtrarea a schimbat configurarea evenimentului.")
    c.note("manual-library", kind=kind, filter="wedding", favorites=0, invitations=0, returned=True)
