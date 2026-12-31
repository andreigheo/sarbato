// With the workspace tsx require hook. These defaults describe the preview only.
// Each server response supplies the effective permissions used by Android.
const fs = require("node:fs");
const {defaultRoleTemplates,nonDelegableCapabilityKeys} = require("../../packages/contracts/src/index.ts");
const roles = defaultRoleTemplates.filter(r => r.key !== 'couple_owner');
if (roles.length !== 4 || roles.some(r => !r.capabilities.length)) throw Error("Invalid role templates");
fs.writeFileSync(__dirname + "/src/main/assets/role-templates.json", JSON.stringify({
  roles: Object.fromEntries(roles.map(r => [r.key, r.capabilities])), reserved: nonDelegableCapabilityKeys
}));
