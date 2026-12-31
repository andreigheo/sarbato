-- Only during android-isolated-db.sh --platform-readonly initialization.
-- Each \gset requires exactly one row. Any mismatch aborts the transaction.
\set ON_ERROR_STOP on
BEGIN;
\set VERBOSITY sqlstate
\echo verificare-instanta
SELECT database_instance_id AS fixture_identity FROM database_identities
WHERE id = 'singleton' AND environment = 'test' AND database_purpose = 'integration'
  AND database_instance_id = :'expected_instance'::uuid
  AND current_user = 'weddingos' AND current_database() = :'expected_db'
  AND current_database() ~ '^sarbato_android_integration_[a-f0-9]{16}$'
  AND inet_server_addr() = '127.0.0.1' AND inet_server_port() = :'expected_port'::int
  AND inet_server_port() NOT IN (5432, 54339, 55432)
  AND current_setting('data_directory') ~ '^/tmp/sarbato-android-pg\.[A-Za-z0-9]{10}/data$'
\gset

\echo verificare-cont
SELECT u.id AS reader FROM users u JOIN user_profiles p ON p.user_id = u.id
WHERE u.id = :'expected_user'::uuid AND u.email ~ '^a[0-9a-f]{6}@qa\.test$'
  AND u.created_at BETWEEN (now() AT TIME ZONE 'UTC') - interval '60 seconds' AND (now() AT TIME ZONE 'UTC') + interval '1 second'
  AND u.status = 'ACTIVE' AND u.email_verified_at IS NOT NULL AND NOT u.marketing_consent
  AND p.first_name = 'Test' AND p.last_name = 'Mobil'
  AND (SELECT count(*) FROM users) = 1 AND NOT EXISTS (SELECT FROM workspaces)
  AND NOT EXISTS (SELECT FROM platform_grants) AND NOT EXISTS (SELECT FROM platform_capability_grants)
  AND NOT EXISTS (SELECT FROM platform_admin_actions)
\gset

\echo verificare-profil
INSERT INTO platform_capability_grants (id, user_id, capability, granted_by)
SELECT gen_random_uuid(), :'reader'::uuid, capability, :'reader'::uuid
FROM (VALUES ('platform.dashboard.read'), ('platform.user.read'), ('platform.workspace.read')) AS grants(capability);
COMMIT;
