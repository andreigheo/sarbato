"use strict";
// Only the disposable PostgreSQL cluster created by android-isolated-db.sh.
function config() {
  const url = process.env.SARBATO_QA_DATABASE_URL ?? "";
  const instance = process.env.SARBATO_QA_DATABASE_INSTANCE ?? "";
  if (!/^postgresql:\/\/weddingos_app:[a-f0-9]{64}@127\.0\.0\.1:[1-9]\d{3,4}\/sarbato_android_integration_[a-f0-9]{16}\?schema=public$/.test(url) ||
      !/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(instance) ||
      ["5432", "54339", "55432"].includes(new URL(url).port)) throw Error("Invalid QA cluster");
  return {NODE_ENV:"test", DATABASE_PURPOSE:"integration", DATABASE_URL:url};
}
config.verify = async db => {
  const expected = new URL(config().DATABASE_URL);
  const rows = await db.$queryRaw`SELECT database_instance_id::text AS identity,
    current_database() AS name, current_user::text AS role, inet_server_port() AS port
    FROM database_identities WHERE id='singleton' AND database_purpose='integration'
      AND environment='test'`;
  if (rows.length !== 1 || rows[0].identity !== process.env.SARBATO_QA_DATABASE_INSTANCE ||
      rows[0].role !== expected.username || "/" + rows[0].name !== expected.pathname ||
      String(rows[0].port) !== expected.port) throw Error("Unexpected QA cluster");
};
module.exports = config;
