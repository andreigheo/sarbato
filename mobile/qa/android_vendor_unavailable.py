"""M028 · alt cont, schimbare efectivă, expirare și retragere pe invitații locale."""
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID


UNAVAILABLE = "Invitația nu este disponibilă pentru acest cont. Verifică adresa sau cere un link nou."
SWITCH = "Schimbă contul"
CHECK = "Verifică accesul în cont"


# Restrângem modificarea la termenul primei invitații din organizația acestei rulări.
# Nici linkul, nici tokenul nu sunt transmise programului de pregătire.
EXPIRY = r"""
const fs = require('node:fs')
const env = require('dotenv').parse(fs.readFileSync('../../.env'))
const url = new URL(env.DATABASE_URL)
if ((env.NODE_ENV ?? 'development') !== 'development' ||
    (env.DATABASE_PURPOSE ?? 'persistent-runtime') !== 'persistent-runtime' ||
    url.protocol !== 'postgresql:' || url.hostname !== '127.0.0.1' || url.hash ||
    !['', '?schema=public'].includes(url.search)) process.exit(2)
const {userId, owner, viewerId, email, vendorOrganizationId, invitationId, expiresAt} =
    JSON.parse(fs.readFileSync(0,'utf8'))
if (!/^vendor[0-9a-f]{24}@qa\.test$/.test(owner) || !/^a[0-9a-f]{6}@qa\.test$/.test(email) ||
    new Set([userId,viewerId,vendorOrganizationId,invitationId]).size !== 4) process.exit(2)
const {DatabaseService} = require('./dist/common/database.service.js')
const db = new DatabaseService({NODE_ENV:'development', DATABASE_PURPOSE:'persistent-runtime',
                                DATABASE_URL:env.DATABASE_URL})
async function expire() {
    await db.onModuleInit()
    try {
        await db.withContext({userId,vendorOrganizationId}, async tx => {
            const now = new Date()
            const recent = {gte:new Date(now.getTime()-900000), lte:now}
            for (const [id,address] of [[userId,owner],[viewerId,email]]) {
                if (await tx.user.count({where:{id,email:address,status:'ACTIVE',createdAt:recent,
                    emailVerifiedAt:{not:null}}}) !== 1) throw Error()
            }
            await tx.vendorOrganization.findFirstOrThrow({where:{id:vendorOrganizationId,createdById:userId,
                displayName:'Studio Ritm',contactEmail:owner,status:'ACTIVE',deletedAt:null,createdAt:recent},
                select:{id:true}})
            const role = key => tx.vendorRoleTemplate.findUniqueOrThrow({where:{key},select:{id:true}})
            const creator = await role('vendor_owner')
            const viewer = await role('vendor_viewer')
            await tx.vendorOrganizationMembership.findFirstOrThrow({where:{vendorOrganizationId,userId,
                roleTemplateId:creator.id,status:'ACTIVE',createdAt:recent},select:{id:true}})
            if (await tx.vendorOrganizationMembership.count({where:{vendorOrganizationId}}) !== 1 ||
                await tx.vendorOrganizationInvitation.count({where:{vendorOrganizationId}}) !== 1) throw Error()
            const fixture = {id:invitationId,vendorOrganizationId,email,createdById:userId,
                roleTemplateId:viewer.id,version:1,tokenGeneration:1,status:'PENDING',createdAt:recent,
                acceptedById:null,acceptedAt:null,declinedAt:null,revokedAt:null,revokedById:null}
            const before = await tx.vendorOrganizationInvitation.findFirstOrThrow({
                where:fixture,select:{expiresAt:true,updatedAt:true}})
            if (before.expiresAt.toISOString() !== expiresAt || before.expiresAt <= now) throw Error()
            const past = new Date(now.getTime()-1000)
            const result = await tx.vendorOrganizationInvitation.updateMany({
                where:{...fixture,...before},data:{expiresAt:past,updatedAt:before.updatedAt}})
            if (result.count !== 1 || await tx.vendorOrganizationInvitation.count({
                where:{...fixture,expiresAt:past,updatedAt:before.updatedAt}}) !== 1) throw Error()
        })
    } finally { await db.onModuleDestroy() }
    process.stdout.write('expired')
}
expire().catch(() => process.exit(2))
"""


def _expire(v, owner_id, address, user_id, record):
    v.require(record["organizationName"] == v.ORGANIZATION and record["roleName"] == v.ROLE_NAME
              and record["version"] == 1, "Invitație neeligibilă pentru expirarea de test.")
    data = dict(userId=str(UUID(owner_id)), owner=address, viewerId=str(UUID(user_id)), email=v.local.EMAIL,
                vendorOrganizationId=str(UUID(record["vendorOrganizationId"])),
                invitationId=str(UUID(record["id"])), expiresAt=record["expiresAt"])
    result = subprocess.run(["node", "--input-type=commonjs", "-e", EXPIRY],
                            input=json.dumps(data).encode(), cwd=Path(__file__).resolve().parents[2] / "apps/api",
                            env={"PATH": os.environ["PATH"]}, timeout=18,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    v.require(result.returncode == 0 and result.stdout == b"expired", "Termenul sintetic nu s-a modificat.")
    v.c.note("expiry", version=1, changed="expiresAt")


def _login(v, email, password):
    c, local = v.c, v.local
    _, nodes = c.intents.wait_for(local, "TextView", v.login.TITLE, timeout=16)
    fields = v.rotation.fields(nodes)
    v.require([n.get("content-desc") for n in fields] == ["Email", "Parolă"]
              and not any(n.get("text") for n in fields) and fields[1].get("password") == "true",
              "Identitate precompletată la schimbarea contului.")
    local.type_at(*c.intents.center(fields[0]), email)
    _, field, _ = v.qa.actions.form(True, address=email)
    local.type_at(*c.intents.center(field), password)
    sleep(1.6)
    nodes, field, _ = v.qa.actions.form(True, address=email)
    v.require(field.get("text") in {mask * len(password) for mask in "•●*"}, "Parola nu e mascată.")
    v.rotation.tap(v.qa.actions.button(nodes, v.qa.actions.LOGIN))


def _open(v, link):
    v.share.private_share(link)
    v.c.screen("Folosește contul care a primit invitația în organizația furnizorului.")
    v.c.click("Verifică invitația")


def _blocked(v, email, name):
    v.c.screen(UNAVAILABLE)
    nodes = [n for n in v.local.snapshot() if n.get("package") == v.local.PKG]
    labels = [n.get(k, "") for n in nodes for k in ("text", "content-desc", "hint")]
    hidden = (v.ORGANIZATION, v.ROLE_NAME, "Acceptă invitația", "Refuză", "Recitește invitația",
              "Expiră", "token=", "://", "vendor-invitation")
    v.require({UNAVAILABLE, email, SWITCH, CHECK} <= set(labels)
              and all("@" not in s.replace(email, "") and not re.search(r"[a-zA-Z0-9_-]{43}", s)
                      and not any(value in s for value in hidden) for s in labels)
              and not any(n.get("password") == "true" for n in nodes),
              "Identitate, acțiuni sau informații nepermise pe M028.")
    v.c.capture("M028-" + name)
    v.c.note("unavailable", scenario=name, decisions=0, organizationVisible=False)


def _denied(v, account, user_id, base):
    v.no_vendor(account)
    v.require(v.qa.api._request(account, "/me")["user"]["id"] == user_id
              and not v.qa.api._request(account, "/workspaces"), "Alt cont sau acces neașteptat.")
    with account.open(Request(v.qa.api._BASE + base), timeout=12) as response:
        body = json.load(response)
        v.require(response.status == 403 and body.get("code") == "FORBIDDEN" and "data" not in body,
                  "Organizația rămâne accesibilă.")


def _confirm(v, decision):
    v.c.click("Acceptă invitația" if decision == "Acceptă" else "Refuză")
    nodes = v.c.screen(decision + " invitația?")
    v.require(any(n.get("text") == f"{v.ORGANIZATION} · {v.ROLE_NAME}\n{v.local.EMAIL}" for n in nodes),
              "Confirmarea nu identifică organizația, rolul și contul destinatarului.")


def check(v, owner, address, viewer, user_id, initial, org_id):
    c, qa, require = v.c, v.qa, v.require
    host, port = v.rotation.API
    require(not qa.private_env() and not os.getenv("ADB_TRACE") and host == "127.0.0.1" and port != 4000
            and qa.api._BASE == f"http://{host}:{port}/api/v1" and v.local.PKG == "ro.sarbato.mobile.localqa"
            and v.local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", v.local.EMAIL)
            and re.fullmatch(r"vendor[0-9a-f]{24}@qa\.test", address)
            and v.ORGANIZATION == "Studio Ritm" and v.ROLE == "vendor_viewer", "Context de test invalid.")
    base = v.BASE + "/" + str(UUID(org_id))
    owner_user = qa.api._request(owner, "/me")["user"]
    owner_id = owner_user["id"]
    org = qa.api._request(owner, base)
    require(owner_user["email"] == address and owner_id != user_id and org["id"] == org_id
            and org["displayName"] == v.ORGANIZATION and org["role"] == "vendor_owner"
            and org["status"] == "ACTIVE", "Proprietarul sau organizația nu corespund.")
    _denied(v, viewer, user_id, base)
    c.step("M028 · invitație deschisă de alt cont")
    other_email = "alt" + secrets.token_hex(8) + "@qa.test"
    password = "Test9" + secrets.token_hex(10)
    with qa.new_account(other_email, password) as (other, other_id, _):
        first, link, messages = v.invite(owner, initial, org_id)
        c.launch()
        v.rotation.tap(v.login.welcome())
        _login(v, other_email, password)
        c.screen(v.login.EMPTY)
        v.preview(other, org_id, first, link, False)
        _open(v, link)
        _blocked(v, other_email, "other-account")
        first_pair = monotonic()
        c.click(SWITCH)
        c.screen("Schimbi contul?")
        c.dialog_button("Anulează")
        _blocked(v, other_email, "switch-cancelled")
        _denied(v, other, other_id, base)
        record = v.preview(viewer, org_id, first, link, True)
        c.note("wrong-account", preview=404, recipientPreviewUnaffected=True, organization=403)

        c.step("M028 · schimbare la destinatar pe aceeași invitație")
        c.click(SWITCH)
        c.screen("Schimbi contul?")
        c.dialog_button(SWITCH)
        _login(v, v.local.EMAIL, v.local.PASSWORD)
        c.inspect_controls((v.ORGANIZATION, v.ROLE_NAME, SWITCH))
        v.capture("M028-recipient", v.ORGANIZATION, v.ROLE_NAME, v.local.EMAIL)
        _denied(v, viewer, user_id, base)
        _denied(v, other, other_id, base)
        c.note("account-switched", preview=True, membership=False)

        c.step("M028 · expirare între previzualizare și acceptare")
        _confirm(v, "Acceptă")
        _expire(v, owner_id, address, user_id, record)
        c.dialog_button("Acceptă")
        _blocked(v, v.local.EMAIL, "expired")
        v.preview(viewer, org_id, first, link, False)
        c.click(CHECK)
        c.screen(v.login.EMPTY)
        _denied(v, viewer, user_id, base)
        _open(v, link)
        _blocked(v, v.local.EMAIL, "expired-reopened")
        c.click(CHECK)
        c.screen(v.login.EMPTY)
        c.note("expiry-verified", preview=404, organization=403, reopened=True)

        c.step("M028 · retragere de către proprietar înaintea refuzului")
        second, fresh, delivered = v.invite(owner, messages, org_id)
        require(first != second and link != fresh and len(delivered) == len(initial) + 2,
                "A doua invitație nu este distinctă.")
        # Opt previzualizări pe minut pe această instanță. Lăsăm primele două să expire.
        sleep(max(0, first_pair + 61 - monotonic()))
        pending = v.preview(viewer, org_id, second, fresh, True)
        v.open_invitation(fresh)
        _confirm(v, "Refuză")
        req = Request(qa.api._BASE + base + "/invitations/" + str(UUID(second)), method="DELETE",
                      headers={"If-Match": str(pending["version"]), "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(req, timeout=12) as response:
            row = json.load(response)["data"]
            require(response.status == 200 and row["id"] == second and row["status"] == "REVOKED"
                    and row["version"] == pending["version"] + 1, "Retragere neconfirmată.")
        c.dialog_button("Refuză")
        _blocked(v, v.local.EMAIL, "revoked")
        v.preview(viewer, org_id, second, fresh, False)
        c.click(CHECK)
        c.screen(v.login.EMPTY)
        _open(v, fresh)
        _blocked(v, v.local.EMAIL, "revoked-reopened")
        c.click(CHECK)
        c.screen(v.login.EMPTY)
        for account, identity in ((other, other_id), (viewer, user_id)):
            _denied(v, account, identity, base)
        member, = qa.api._request(owner, base + "/members")["items"]
        require(member["userId"] == owner_id and member["role"] == "vendor_owner"
                and member["status"] == "ACTIVE" and qa.inbox(v.local.EMAIL) == delivered,
                "Membru sau mesaj suplimentar după retragere.")
        c.note("revocation-verified", revoke=200, version=row["version"], preview=404,
               organization=403, members=1, reopened=True, additionalMessages=0)
        v.logout()
        c.launch()
        v.login.welcome()
        v.login.qa.no_saved_session()
        c.note("logout-confirmed", coldStart=True)
