-- Only during android-isolated-db.sh --platform-operations-readonly initialization.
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
SELECT id AS policy FROM data_retention_policies
WHERE environment='test' AND active AND key='auth-sessions' AND entity_type='sessions'
  AND version=1 AND retention_days=30 AND archive_days=7
  AND NOT EXISTS (SELECT FROM release_candidates)
  AND NOT EXISTS (SELECT FROM retention_executions)
  AND NOT EXISTS (SELECT FROM backup_runs)
  AND NOT EXISTS (SELECT FROM restore_runs)
  AND NOT EXISTS (SELECT FROM data_subject_requests)
  AND NOT EXISTS (SELECT FROM deletion_requests)
  AND NOT EXISTS (SELECT FROM legal_holds)
\gset
INSERT INTO platform_capability_grants (id, user_id, capability, granted_by)
SELECT gen_random_uuid(), :'reader'::uuid, capability, :'reader'::uuid
FROM (VALUES ('platform.dashboard.read'), ('platform.feature_flag.read'),
             ('platform.release.read'), ('platform.privacy.read')) AS grants(capability);

-- Synthetic records only. No operation requests, runnable states, artifacts,
-- active maintenance, approvals, jobs, events, or changes to seeded schedules.
INSERT INTO release_candidates
    (id,release_id,environment,status,provenance_status,build_timestamp,node_version,pnpm_version,
     migrations,checksums,test_evidence,security_scans,created_by,updated_at)
VALUES (gen_random_uuid(),'qa-local','test','DRAFT','UNKNOWN',now(),'qa','qa',
        '[]','{}','{"Probe":{"status":"FAILED"}}','{}',:'reader'::uuid,now());

INSERT INTO retention_executions
    (id,policy_id,policy_version,entity_type,requested_by,mode,status,scanned_count,candidate_count,
     idempotency_key,started_at,completed_at,created_at)
VALUES (gen_random_uuid(),:'policy'::uuid,1,'sessions',:'reader'::uuid,'DRY_RUN','COMPLETED',12,2,
        'qa-retention-record',now()-interval '10 seconds',now(),now()-interval '10 seconds');

INSERT INTO backup_runs
    (id,environment,status,requested_by,idempotency_key,backup_type,started_at,completed_at,created_at,updated_at)
VALUES (gen_random_uuid(),'test','FAILED',:'reader'::uuid,'qa-backup-record','DATABASE',
        now()-interval '423 seconds',now()-interval '300 seconds',now()-interval '423 seconds',now()-interval '300 seconds')
RETURNING id AS sample_backup
\gset
INSERT INTO backup_verifications (id,backup_run_id,status,checks,verified_at)
VALUES (gen_random_uuid(),:'sample_backup'::uuid,'FAILED','{"valid":false}',now()-interval '300 seconds');

INSERT INTO restore_runs
    (id,backup_run_id,environment,target,status,requested_by,reason,idempotency_key,
     started_at,completed_at,created_at,updated_at)
VALUES (gen_random_uuid(),:'sample_backup'::uuid,'test','QA','FAILED',:'reader'::uuid,
        'Exemplu local','qa-restore-record',now()-interval '65 seconds',now(),now()-interval '65 seconds',now())
RETURNING id AS sample_restore
\gset
INSERT INTO restore_validations (id,restore_run_id,status,checks)
VALUES (gen_random_uuid(),:'sample_restore'::uuid,'FAILED','{"valid":false}');
COMMIT;
