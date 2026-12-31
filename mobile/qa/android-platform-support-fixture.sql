-- Only during android-isolated-db.sh --platform-support-readonly initialization.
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
SELECT 1 AS pristine WHERE NOT EXISTS (SELECT FROM platform_support_cases)
  AND NOT EXISTS (SELECT FROM platform_support_notes)
  AND NOT EXISTS (SELECT FROM platform_incidents)
  AND NOT EXISTS (SELECT FROM security_alerts)
\gset
INSERT INTO platform_capability_grants (id, user_id, capability, granted_by)
SELECT gen_random_uuid(), :'reader'::uuid, capability, :'reader'::uuid
FROM (VALUES ('platform.support.read'), ('platform.security.read')) AS grants(capability);

-- Seed only, before Nest starts. No actions, provider contacts, events or jobs.
INSERT INTO platform_support_cases (id,type,subject,description,updated_at)
VALUES (gen_random_uuid(),'ACCOUNT_ACCESS','Acces local','Exemplu local qa@example.test 0000000000',now())
RETURNING id AS sample_case
\gset
INSERT INTO platform_support_notes (id,case_id,author_user_id,body,private,updated_at)
VALUES (gen_random_uuid(),:'sample_case'::uuid,:'reader'::uuid,'Mesaj local qa@example.test 0000000000',true,now());
INSERT INTO platform_support_cases (id,type,status,subject,description,created_at,resolved_at,closed_at,updated_at)
VALUES (gen_random_uuid(),'DOCUMENT','CLOSED','Document arhivat','Document revizuit',
        now()-interval '2 days',now()-interval '1 day',now()-interval '1 day',now()-interval '1 day');
INSERT INTO platform_incidents (id,title,summary,severity,status,started_at,resolved_at,created_at,updated_at)
VALUES (gen_random_uuid(),'Încărcare locală','Exemplu local qa@example.test 0000000000','MEDIUM','DETECTED',
        now(),null,now(),now()),
       (gen_random_uuid(),'Transfer arhivat','Transfer revizuit','LOW','RESOLVED',
        now()-interval '2 days',now()-interval '1 day',now()-interval '2 days',now()-interval '1 day');
INSERT INTO security_alerts (id,type,severity,status,dedupe_key,title,summary,occurrence_count,
                             first_seen_at,last_seen_at,resolved_at,created_at,updated_at)
VALUES (gen_random_uuid(),'QA','MEDIUM','OPEN','qa-current','Semnal local','Exemplu local qa@example.test 0000000000',
        3,now()-interval '1 hour',now(),null,now()-interval '1 hour',now()),
       (gen_random_uuid(),'QA','LOW','RESOLVED','qa-archive','Semnal arhivat','Semnal revizuit',
        1,now()-interval '2 days',now()-interval '1 day',now()-interval '1 day',now()-interval '2 days',now()-interval '1 day');
COMMIT;
