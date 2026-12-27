import type { PrismaClient } from "@weddingos/database";

export async function assertDestructiveDatabasePurpose(
  database: PrismaClient,
  expectedPurpose: "integration" | "e2e" | "restore-target",
) {
  const rows = await database.$queryRaw<
    Array<{
      environment: string;
      databasePurpose: string;
      databaseInstanceId: string;
    }>
  >`SELECT environment,
           database_purpose AS "databasePurpose",
           database_instance_id::text AS "databaseInstanceId"
    FROM database_identities WHERE id = 'singleton'`;
  const identity = rows[0];
  if (
    !identity ||
    identity.environment !== "test" ||
    identity.databasePurpose !== expectedPurpose
  ) {
    throw new Error(
      `DESTRUCTIVE_DATABASE_IDENTITY_REFUSED expected=${expectedPurpose} actual=${identity?.databasePurpose ?? "missing"}`,
    );
  }
  return identity;
}

export async function cleanIntegrationDatabase(database: PrismaClient) {
  await assertDestructiveDatabasePurpose(database, "integration");
  const tables = await database.$queryRaw<Array<{ tablename: string }>>`
    SELECT tablename FROM pg_tables
    WHERE schemaname = 'public'
      AND tablename NOT IN ('_prisma_migrations', 'database_identities', 'role_templates', 'vendor_role_templates', 'subscription_products', 'subscription_plans', 'subscription_prices', 'subscription_plan_entitlements', 'platform_fee_policies', 'platform_roles', 'legal_documents', 'legal_document_versions', 'consent_purposes', 'data_retention_policies', 'data_retention_rules', 'platform_feature_flags')
  `;
  if (!tables.length) throw new Error("No integration tables found");
  const quoted = tables
    .map(({ tablename }) => `"public"."${tablename.replaceAll('"', '""')}"`)
    .join(", ");
  await database.$executeRawUnsafe(
    `TRUNCATE TABLE ${quoted} RESTART IDENTITY CASCADE`,
  );
  const [reference] = await database.$queryRaw<
    Array<{ healthy: boolean }>
  >`SELECT public.weddingos_reference_data_healthy() AS healthy`;
  if (!reference?.healthy)
    throw new Error("Integration reference data missing after reset");
}
