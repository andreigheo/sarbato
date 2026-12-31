#!/usr/bin/env python3
"""M026 · same Mailpit invitation, first a different QA account, then the intended recipient after expiry."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("decline", Path(__file__).with_name("android-team-decline.py"))
decline = module_from_spec(spec)
spec.loader.exec_module(decline)
team, c, qa, login = decline.team, decline.c, decline.qa, decline.login
local, rotation, require, HEIGHT = decline.local, decline.rotation, decline.require, decline.HEIGHT
OTHER = "alt" + secrets.token_hex(8) + "@qa.test"
OWNER = "owner" + secrets.token_hex(12) + "@qa.test"
WRONG = "Invitația este pentru altă adresă. Folosește contul care a primit mesajul."
EXPIRED = "Invitația a expirat. Cere o invitație nouă organizatorului."


# Use a bound UPDATE in the same DatabaseService and RLS context as the owner.
# Prisma updateMany would also mutate @updatedAt. Keep both updatedAt and version intact.
EXPIRY_PROGRAM = r"""
const fs = require('node:fs')
const env = require('dotenv').parse(fs.readFileSync('../../.env'))
const url = new URL(env.DATABASE_URL)
if ((env.NODE_ENV ?? 'development') !== 'development' ||
    (env.DATABASE_PURPOSE ?? 'persistent-runtime') !== 'persistent-runtime' ||
    url.protocol !== 'postgresql:' || url.hostname !== '127.0.0.1' || url.hash ||
    !['', '?schema=public'].includes(url.search)) process.exit(2)
const {userId, recipientId, otherId, workspaceId, invitationId, email, owner, other,
       title, version, expiresAt} = JSON.parse(fs.readFileSync(0,'utf8'))
if (!/^owner[0-9a-f]{24}@qa\.test$/.test(owner) || !/^a[0-9a-f]{6}@qa\.test$/.test(email) ||
    !/^alt[0-9a-f]{16}@qa\.test$/.test(other) || !/^Echipa[0-9a-f]{8}$/.test(title) ||
    version !== 1 || new Set([userId,recipientId,otherId,workspaceId,invitationId]).size !== 5) process.exit(2)
const {DatabaseService} = require('./dist/common/database.service.js')
const db = new DatabaseService({NODE_ENV:'development', DATABASE_PURPOSE:'persistent-runtime',
                                DATABASE_URL:env.DATABASE_URL})
async function expire() {
    await db.onModuleInit()
    try {
        await db.withContext({userId,workspaceId}, async tx => {
            const now = new Date()
            const recent = {gte:new Date(now.getTime()-900000), lte:now}
            for (const [id,address] of [[userId,owner],[recipientId,email],[otherId,other]]) {
                const count = await tx.user.count({where:{id,email:address,status:'ACTIVE',
                    createdAt:recent,emailVerifiedAt:{not:null}}})
                if (count !== 1) throw Error()
            }
            const workspace = await tx.workspace.count({where:{id:workspaceId,title,status:'ACTIVE',
                createdById:userId,deletedAt:null,createdAt:recent}})
            const member = await tx.workspaceMembership.count({where:{workspaceId,userId,
                roleTemplate:{key:'couple_owner'},status:'ACTIVE',createdAt:recent}})
            if (workspace !== 1 || member !== 1 ||
                await tx.workspaceMembership.count({where:{workspaceId}}) !== 1) throw Error()
            const before = await tx.teamInvitation.findFirstOrThrow({
                where:{id:invitationId, workspaceId, email, invitedById:userId, createdById:userId,
                       updatedById:userId, status:'PENDING', version, roleTemplate:{key:'viewer'},
                       createdAt:recent, acceptedById:null, acceptedAt:null, revokedAt:null, declinedAt:null},
                select:{createdAt:true,updatedAt:true,expiresAt:true,roleTemplateId:true}
            })
            if (before.expiresAt.toISOString() !== expiresAt || before.expiresAt <= now) throw Error()
            const expired = new Date(now.getTime()-1000)
            const rows = await tx.$executeRaw`
                UPDATE "team_invitations" SET "expires_at" = ${expired}
                WHERE "id" = ${invitationId}::uuid AND "workspace_id" = ${workspaceId}::uuid
                  AND "email" = ${email} AND "role_template_id" = ${before.roleTemplateId}::uuid
                  AND "created_by" = ${userId}::uuid AND "invited_by" = ${userId}::uuid
                  AND "updated_by" = ${userId}::uuid AND "status" = 'PENDING' AND "version" = ${version}
                  AND "accepted_at" IS NULL AND "accepted_by" IS NULL
                  AND "revoked_at" IS NULL AND "declined_at" IS NULL
                  AND "created_at" = ${before.createdAt} AND "created_at" >= ${recent.gte}
                  AND "updated_at" = ${before.updatedAt} AND "expires_at" = ${before.expiresAt}
            `
            if (rows !== 1 || await tx.teamInvitation.count({where:{id:invitationId,workspaceId,
                email,version,status:'PENDING',expiresAt:expired,updatedAt:before.updatedAt}}) !== 1) throw Error()
        })
    } finally { await db.onModuleDestroy() }
    process.stdout.write('expired')
}
expire().catch(() => process.exit(2))
"""


def expire_fixture(owner_id, viewer_id, other_id, workspace, invitation):
    host, port = rotation.API
    require(not qa.private_env() and host == "127.0.0.1" and port != 4000
            and qa.api._BASE == f"http://{host}:{port}/api/v1"
            and invitation["workspaceId"] == workspace and invitation["workspaceTitle"] == c.TITLE
            and invitation["role"] == "viewer" and invitation["status"] == "pending"
            and invitation["email"] == local.EMAIL and invitation["version"] == 1,
            "Invitație neeligibilă pentru expirarea de test.")
    ids = [str(UUID(v)) for v in (owner_id, viewer_id, other_id, workspace, invitation["id"])]
    data = dict(zip(("userId", "recipientId", "otherId", "workspaceId", "invitationId"), ids))
    data.update(owner=OWNER, email=local.EMAIL, other=OTHER, title=c.TITLE, version=invitation["version"],
                expiresAt=invitation["expiresAt"])
    # The program is constant. The invitation URL, password and token never reach Node.
    result = subprocess.run(["node", "--input-type=commonjs", "-e", EXPIRY_PROGRAM],
                            input=json.dumps(data).encode(), cwd=Path(__file__).resolve().parents[2] / "apps/api",
                            env={"PATH": os.environ["PATH"]}, timeout=18, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL)
    require(result.returncode == 0 and result.stdout == b"expired", "Expirare sintetică neconfirmată.")


def sign_in_other(password):
    c.launch()
    rotation.tap(login.welcome())
    _, nodes = c.intents.wait_for(local, "TextView", login.TITLE)
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and not any(n.get("text") for n in fields) and fields[1].get("password") == "true",
            "Formular de conectare incorect.")
    local.type_at(*c.intents.center(fields[0]), OTHER)
    _, field, _ = qa.actions.form(True, address=OTHER)
    local.type_at(*c.intents.center(field), password)
    c.sleep(1.6)
    nodes, field, _ = qa.actions.form(True, address=OTHER)
    require(field.get("text") in {mask * len(password) for mask in "•●*"}, "Parola nu este mascată.")
    rotation.tap(qa.actions.button(nodes, qa.actions.LOGIN))
    c.screen(login.EMPTY)


def logout():
    c.click("Deconectare")
    for _ in range(40):
        if not login.persistence.preference():
            break
        c.sleep(.25)
    login.qa.no_saved_session()


def no_disclosure(token, address):
    nodes = decline.safe_nodes(token)
    visible = [n.get(key, "") for n in nodes for key in ("text", "content-desc")]
    hidden = (OWNER, c.TITLE, decline.ROLE, "Acceptă invitația", "Refuză", "Rolul tău", "Test Mobil",
              local.EMAIL if address == OTHER else OTHER)
    require(address in visible and not any(value in text for text in visible for value in hidden),
            "Cont diferit sau informații de eveniment expuse.")


def exercise(owner, owner_id, viewer, viewer_id, initial, other, other_id, password):
    c.step("M026 · invitație nouă, cont conectat diferit de destinatar")
    workspace = team.studio.create_workspace(owner)
    base = "/workspaces/" + workspace
    link = team.invitation(owner, initial, workspace)
    token = link.partition("?token=")[2]
    require(re.fullmatch(r"[A-Za-z0-9_-]{43}", token), "Link de test invalid.")
    delivered = qa.inbox(local.EMAIL)
    invitation, = decline.audit(owner, owner_id, viewer, viewer_id, base, True)
    sign_in_other(password)
    decline.open_link(link)
    c.screen(WRONG)
    c.inspect_controls(("Schimbă contul", "Înapoi la cont"))
    no_disclosure(token, OTHER)
    c.capture("M026-other-account", HEIGHT)
    c.click("Schimbă contul")
    c.screen("Schimbi contul?")
    c.dialog_button("Anulează")
    c.screen(WRONG)
    no_disclosure(token, OTHER)
    c.click("Înapoi la cont")
    decline.empty_account(token)
    require(qa.api._request(other, "/workspaces") == [] and qa.api._request(other, "/me")["user"]["id"] == other_id,
            "Contul nepotrivit a primit acces.")
    decline.rejected(other, base + "/bootstrap", 403, "FORBIDDEN")
    logout()
    require(decline.audit(owner, owner_id, viewer, viewer_id, base, True) == [invitation],
            "Invitația a fost modificată de alt cont.")
    c.step("M026 · expirare limitată la invitația proprie, redeschidere de destinatar")
    expire_fixture(owner_id, viewer_id, other_id, workspace, invitation)
    c.sign_in()
    decline.open_link(link)
    c.screen(EXPIRED)
    c.controls(decline.CHECK)
    no_disclosure(token, local.EMAIL)
    require(not any(n.get("text") == "Recitește invitația" for n in decline.safe_nodes(token)),
            "Reîncercare oferită pentru un link expirat.")
    c.capture("M026-expired", HEIGHT)
    decline.rejected(viewer, "/team-invitations/" + token, 410, "TOKEN_EXPIRED")
    c.click(decline.CHECK)
    decline.empty_account(token)
    result = qa.api._request(owner, base + "/members")
    member, = result["members"]
    expired, = result["invitations"]
    require(member["userId"] == owner_id and member["role"] == "couple_owner"
            and expired["expiresAt"] != invitation["expiresAt"]
            and expired == dict(invitation, expiresAt=expired["expiresAt"], status="expired"),
            "Altă modificare în echipă în afara expirării.")
    for session in (other, viewer):
        require(qa.api._request(session, "/workspaces") == [] and
                qa.api._request(session, "/me/preferences")["lastActiveWorkspaceId"] is None,
                "Acces acordat sau eveniment activ.")
        decline.rejected(session, base + "/bootstrap", 403, "FORBIDDEN")
    require(qa.inbox(local.EMAIL) == delivered, "Mesaj suplimentar în Mailpit.")
    c.note("expired", status=410, code="TOKEN_EXPIRED", deniedAccounts=2, members=1)
    logout()
    c.launch()
    login.welcome()
    login.qa.no_saved_session()


def run():
    team.load("android-workspace-tour").installed_apk()
    require(not os.getenv("ADB_TRACE") and not qa.private_env()
            and local.PKG == team.share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS, "Profil localQa incorect.")
    password = "Test9" + secrets.token_hex(10)
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(OWNER, "Test9" + secrets.token_hex(16)) as (owner, owner_id, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (viewer, viewer_id, initial), \
                qa.new_account(OTHER, password) as (other, other_id, _), rotation.reverse(port):
            try:
                exercise(owner, owner_id, viewer, viewer_id, initial, other, other_id, password)
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M026 · cont nepotrivit, destinatar corect după expirare, 410 și 403 fără acces.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M026", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        with (c.target / "audit.json").open("x", encoding="utf-8") as file:
            json.dump(c.diagnostics, file, ensure_ascii=False, indent=2)
