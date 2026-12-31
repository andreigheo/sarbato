"""M026 · un refuz Android și o acceptare în a doua sesiune a aceluiași cont sintetic."""
from contextlib import closing
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
from threading import Event, Thread
from time import monotonic
from urllib.request import Request
from uuid import UUID, uuid4


# Citire cu drepturile proprietarului, exclusiv în spațiul nou al acestei probe.
# Nu selectăm tokenul, metadatele auditului sau alte detalii ale sesiunilor.
READBACK = r"""
const fs = require('node:fs')
const env = require('dotenv').parse(fs.readFileSync('../../.env'))
const url = new URL(env.DATABASE_URL)
if ((env.NODE_ENV ?? 'development') !== 'development' ||
    (env.DATABASE_PURPOSE ?? 'persistent-runtime') !== 'persistent-runtime' ||
    url.protocol !== 'postgresql:' || url.hostname !== '127.0.0.1' || url.hash ||
    !['', '?schema=public'].includes(url.search)) process.exit(2)
const {ownerId, viewerId, workspaceId, invitationId, email, title, accept, decline, membership} =
    JSON.parse(fs.readFileSync(0,'utf8'))
if (!/^a[0-9a-f]{6}@qa\.test$/.test(email) || !/^Echipa[0-9a-f]{8}$/.test(title) ||
    new Set([ownerId, viewerId, workspaceId, invitationId]).size !== 4) process.exit(2)
const {DatabaseService} = require('./dist/common/database.service.js')
const db = new DatabaseService({NODE_ENV:'development', DATABASE_PURPOSE:'persistent-runtime',
                                DATABASE_URL:env.DATABASE_URL})
async function read() {
    await db.onModuleInit()
    try {
        return await db.withContext({userId:ownerId,workspaceId}, async tx => {
            const recent = {gte:new Date(Date.now()-900000), lte:new Date()}
            const owner = await tx.user.findFirstOrThrow({
                where:{id:ownerId,status:'ACTIVE',createdAt:recent}, select:{email:true}})
            if (!/^owner[0-9a-f]{24}@qa\.test$/.test(owner.email)) throw Error()
            await tx.user.findFirstOrThrow({where:{id:viewerId,email,status:'ACTIVE',createdAt:recent},
                                            select:{id:true}})
            await tx.workspace.findFirstOrThrow({where:{id:workspaceId,title,status:'ACTIVE',
                createdById:ownerId,deletedAt:null,createdAt:recent},select:{id:true}})
            await tx.workspaceMembership.findFirstOrThrow({where:{workspaceId,userId:ownerId,
                roleTemplate:{key:'couple_owner'},status:'ACTIVE',createdAt:recent},select:{id:true}})
            const inv = await tx.teamInvitation.findFirstOrThrow({
                where:{id:invitationId, workspaceId, email, invitedById:ownerId, createdById:ownerId,
                       roleTemplate:{key:'viewer'}, createdAt:recent},
                select:{status:true,version:true,acceptedById:true,acceptedAt:true,declinedAt:true,
                        revokedAt:true,updatedById:true}
            })
            const member = await tx.workspaceMembership.findUnique({
                where:{workspaceId_userId:{workspaceId,userId:viewerId}},
                select:{id:true,status:true,roleTemplate:{select:{key:true}}}
            })
            const accepted = 'membership.invitation_accepted.v1'
            const declined = 'membership.invitation_declined.v1'
            const events = await tx.auditEvent.findMany({
                where:{workspaceId,action:{in:[accepted,declined]}},
                select:{action:true,actorUserId:true,entityType:true,entityId:true,
                        correlationId:true,outcome:true}
            })
            return {status:inv.status,version:inv.version,acceptedAt:!!inv.acceptedAt,
                acceptedBy:inv.acceptedById === null ? null : inv.acceptedById === viewerId,
                declinedAt:!!inv.declinedAt,revokedAt:!!inv.revokedAt,updatedByViewer:inv.updatedById === viewerId,
                hasMembership:!!member,matchingMembership:!!member && member.status === 'ACTIVE' &&
                    member.roleTemplate.key === 'viewer' && member.id === membership,
                acceptedEvents:events.filter(e => e.action === accepted).length,
                declinedEvents:events.filter(e => e.action === declined).length,
                matchingAudit:events.every(e => e.actorUserId === viewerId && e.outcome === 'SUCCESS' &&
                    (e.action === accepted ?
                        e.entityType === 'workspace_membership' && e.entityId === membership && e.correlationId === accept :
                        e.entityType === 'team_invitation' && e.entityId === invitationId && e.correlationId === decline))}
        })
    } finally { await db.onModuleDestroy() }
}
read().then(v => process.stdout.write(JSON.stringify(v))).catch(() => process.exit(2))
"""


def _readback(t, owner_id, viewer_id, invitation, result):
    args = dict(ownerId=owner_id, viewerId=viewer_id, workspaceId=invitation["workspaceId"],
                invitationId=invitation["id"], email=t.local.EMAIL, title=t.c.TITLE,
                accept=result["accept"], decline=result["decline"], membership=result.get("membership"))
    proc = subprocess.run(["node", "--input-type=commonjs", "-e", READBACK],
                          input=json.dumps(args).encode(), cwd=Path(__file__).resolve().parents[2] / "apps/api",
                          env={"PATH": os.environ["PATH"]}, timeout=18,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    t.require(proc.returncode == 0, "Citirea invitației și a istoricului a eșuat.")
    state = json.loads(proc.stdout)
    t.c.note("decision-readback", **state)
    return state


def _decisions(t, viewer, viewer_id, token, owner_id, pending):
    """Redirecționează răspunsurile Nest intacte. Fiecare sesiune trimite o singură decizie."""
    host, port = t.rotation.API
    invitation = "/team-invitations/" + token
    ready, start, done, failed = Event(), Event(), Event(), Event()
    result = dict(accept=str(uuid4()), androidPosts=0, apiPosts=0)
    request = Request(t.qa.api._BASE + invitation + "/accept", method="POST",
                      headers={"Accept": "application/json", "X-Correlation-ID": result["accept"],
                               "X-CSRF-Token": t.qa.workspace.csrf(viewer)})
    reads = []

    class Relay(HTTPServer):
        def handle_error(self, *_):
            failed.set()
            done.set()

    class Handler(BaseHTTPRequestHandler):
        timeout = 12

        def log_message(self, *_):
            pass

        def dispatch(self):
            self.close_connection = True
            decline = self.command == "POST" and self.path == "/api/v1" + invitation + "/decline"
            read = self.command == "GET" and self.path in (
                "/api/v1/workspaces", "/api/v1/me", "/api/v1/auth/csrf")
            t.require((decline or read) and self.headers.get_all("Host") == ["127.0.0.1:4000"]
                      and "Cookie" in self.headers and "Transfer-Encoding" not in self.headers
                      and self.headers.get("Content-Length", "0") == "0" and not failed.is_set(),
                      "Cerere localQa neașteptată.")
            headers = {k: self.headers[k] for k in ("Host", "Cookie", "X-CSRF-Token", "Content-Type",
                       "Accept", "User-Agent", "X-Correlation-ID") if k in self.headers}
            with closing(HTTPConnection(host, port, timeout=10)) as conn:
                if decline:
                    result["androidPosts"] += 1
                    t.require(result["androidPosts"] == 1 and headers.get("X-CSRF-Token")
                              and reads == ["workspaces", "me", "csrf"], "Confirmare neașteptată.")
                    result["decline"] = str(UUID(headers["X-Correlation-ID"]))
                    ready.set()
                    t.require(start.wait(5), "A doua sesiune nu este pregătită.")
                    result["androidStart"] = monotonic()
                conn.request(self.command, self.path, headers=headers)
                with conn.getresponse() as response:
                    data = response.read()
                    if decline:
                        result.update(androidEnd=monotonic(), android=response.status, refusal=json.loads(data))
                    elif not result["androidPosts"]:
                        key = self.path.rsplit("/", 1)[1]
                        value = json.loads(data)["data"]
                        t.require(response.status == 200 and
                                  (key != "me" or value["user"]["id"] == viewer_id) and
                                  (key != "workspaces" or value == []), "Alt cont sau acces preexistent.")
                        reads.append(key)
                    self.send_response_only(response.status)
                    for k, v in response.getheaders():
                        if k.lower() not in ("connection", "transfer-encoding", "content-length", "keep-alive"):
                            self.send_header(k, v)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(data)
            if decline:
                done.set()

        do_GET = do_POST = dispatch

    with Relay((host, 0), Handler) as server, t.rotation.reverse(server.server_port):
        thread = Thread(target=server.serve_forever, args=(.1,), daemon=True)
        thread.start()
        try:
            t.c.sleep(7)  # Lasă conexiunea precedentă de previzualizare să se închidă.
            t.c.dialog_button("Refuză")
            t.require(ready.wait(18) and not failed.is_set(), "Nu a sosit decizia de pe Android.")
            result["apiPosts"] += 1
            result["apiStart"] = monotonic()
            start.set()
            with viewer.open(request, timeout=10) as response:
                payload = json.load(response)
                result.update(apiEnd=monotonic(), api=response.status, acceptance=payload)
                if response.status == 201:
                    result["membership"] = str(UUID(payload["data"]["membershipId"]))
            t.require(done.wait(12) and not failed.is_set(), "Livrarea răspunsului Android a eșuat.")
            # Măsurăm serviciul chiar dacă mesajul primit pe Android este neașteptat.
            state = _readback(t, owner_id, viewer_id, pending, result)
            if result["android"] in (201, 409):
                t.c.screen(t.USED if result["android"] == 409 else "Evenimentele mele")
        finally:
            server.shutdown()
            thread.join()
            t.c.note("decision-requests", androidPosts=result["androidPosts"], apiPosts=result["apiPosts"],
                     declineStatus=result.get("android"), acceptStatus=result.get("api"), failed=failed.is_set())
    t.require(not failed.is_set() and result["androidPosts"] == result["apiPosts"] == 1,
              "Trimitere repetată sau cerere neconfirmată.")
    return result, state


def _verify(t, owner, viewer, owner_id, viewer_id, workspace, membership, token):
    base = "/workspaces/" + workspace
    if not membership:
        t.empty_account(token)
        t.audit(owner, owner_id, viewer, viewer_id, base, False)
        return
    t.c.screen("Evenimentele mele")
    t.c.inspect_controls((t.c.TITLE, t.ROLE))
    team = t.qa.api._request(owner, base + "/members")
    event, = t.qa.api._request(viewer, "/workspaces")
    member, = [m for m in team["members"] if m["userId"] == viewer_id]
    scoped = t.qa.api._request(viewer, base + "/bootstrap")["membership"]
    grants = set(scoped["capabilities"])
    t.require(len(team["members"]) == 2 and not team["invitations"]
              and event["id"] == workspace and member["status"] == "active"
              and member["id"] == scoped["id"] == membership
              and event["role"] == member["role"] == scoped["roleTemplate"] == "viewer"
              and grants == set(member["capabilities"]) and {"workspace.read", "task.read"} <= grants
              and not grants.intersection({"task.write", "team.invite", "team.remove", "team.update_role"})
              and t.qa.api._request(viewer, "/me/preferences")["lastActiveWorkspaceId"] == workspace,
              "Rolul efectiv nu corespunde acceptării.")
    t.c.note("access-verified", members=2, workspaces=1, role="viewer", bootstrap=200)


def check(t, owner, owner_id, viewer, viewer_id, initial):
    c, qa, require = t.c, t.qa, t.require
    host, port = t.rotation.API
    require(not qa.private_env() and not os.getenv("ADB_TRACE") and host == "127.0.0.1" and port != 4000
            and qa.api._BASE == f"http://{host}:{port}/api/v1" and t.local.PKG == "ro.sarbato.mobile.localqa"
            and t.local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", t.local.EMAIL)
            and re.fullmatch(r"Echipa[0-9a-f]{8}", c.TITLE), "Context de test incorect.")
    c.step("M026 · o invitație sintetică, două sesiuni ale destinatarului")
    with t.rotation.reverse(port):
        c.sign_in()
        workspace = t.team.studio.create_workspace(owner, event_date="2027-09-12")
        link = t.team.invitation(owner, initial, workspace)
        token = link.partition("?token=")[2]
        delivered = qa.inbox(t.local.EMAIL)
        pending, = t.audit(owner, owner_id, viewer, viewer_id, "/workspaces/" + workspace, True)
        sessions = qa.api._request(viewer, "/me/sessions")
        require(re.fullmatch(r"[A-Za-z0-9_-]{43}", token) and len(delivered) == len(initial) + 1
                and pending["version"] == 1 and len(sessions) == 2 and sum(s["current"] for s in sessions) == 1
                and any(not s["current"] and "Android" in (s.get("userAgent") or "") for s in sessions),
                "Invitația sau cele două sesiuni nu s-au confirmat.")
        t.open_link(link)
        c.controls(c.TITLE)
        t.safe_nodes(token)
        c.capture("M026")
        t.confirmation(token)
        c.capture("M026-confirm")

    c.step("M026 · refuz din telefon și acceptare în a doua sesiune")
    result, state = _decisions(t, viewer, viewer_id, token, owner_id, pending)
    overlap = min(result["apiEnd"], result["androidEnd"]) - max(result["apiStart"], result["androidStart"])
    c.note("request-overlap", overlapping=overlap > 0, milliseconds=round(overlap * 1000, 3))
    accepted = result["api"] == 201
    with t.rotation.reverse(port):
        if result["android"] == 409:
            c.controls(t.CHECK)
            require(not any(n.get("text") in (t.ROLE, "Refuză", "Acceptă invitația", "Recitește invitația")
                            for n in t.safe_nodes(token)), "Alt răspuns disponibil după decizie.")
            c.capture("M026-conflict")
            c.click(t.CHECK)
        c.step("M026 · rol efectiv și repornire")
        t.rejected(viewer, "/team-invitations/" + token, 409, "TOKEN_INVALID")
        for phase in ("access", "restart"):
            if phase == "restart":
                t.login.stop_localqa()
                c.launch()
                t.rotation.tap(t.login.welcome())
            _verify(t, owner, viewer, owner_id, viewer_id, workspace, result.get("membership"), token)
            t.safe_nodes(token)
            c.capture("M026-" + phase)
        c.click("Deconectare")
        t.login.welcome()
        t.login.qa.no_saved_session()
        require(qa.inbox(t.local.EMAIL) == delivered, "Mesaj suplimentar după decizie.")
        c.note("logout-confirmed", additionalMessages=0)

    require(overlap > 0 and sorted((result["api"], result["android"])) == [201, 409]
            and result["accept"] != result["decline"], "Deciziile nu au avut un singur succes concurent.")
    winner, other = (result["acceptance"], result["refusal"]) if accepted else (
        result["refusal"], result["acceptance"])
    require(other.get("code") == "TOKEN_INVALID" and "data" not in other and
            (winner["data"]["workspaceId"] == workspace if accepted else winner["data"]["declined"] is True),
            "Răspunsurile nu identifică decizia finală.")
    require(state["status"] == ("ACCEPTED" if accepted else "DECLINED")
            and state["version"] == pending["version"] + 1 and state["updatedByViewer"]
            and not state["revokedAt"] and state["acceptedAt"] is accepted and state["declinedAt"] is not accepted
            and state["acceptedBy"] is (True if accepted else None)
            and state["hasMembership"] is accepted and state["matchingMembership"] is accepted
            and state["acceptedEvents"] == int(accepted) and state["declinedEvents"] == int(not accepted)
            and state["matchingAudit"], "Invitația, istoricul și accesul nu corespund unei singure decizii.")
