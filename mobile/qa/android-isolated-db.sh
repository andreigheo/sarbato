#!/usr/bin/env bash
# Run once under agent-heavy. --preflight checks files only. --check provisions
# and verifies the ephemeral cluster but never starts Nest or an Android test.
if [[ ${BASH_SOURCE[0]} != "$0" ]]; then return 2; fi
set +x
set -euo pipefail
umask 077

fail() { printf 'Android PostgreSQL QA: %s\n' "$*" >&2; exit 1; }
(( $# > 0 )) || fail 'Utilizare: --preflight | --check | --platform-readonly OUTPUT | --platform-services-readonly OUTPUT | --platform-support-readonly OUTPUT | --platform-operations-readonly OUTPUT | --platform-moderation-empty OUTPUT | COMANDĂ [ARGUMENTE...]'
case "$1" in
  --preflight|--check) (( $# == 1 )) || fail 'Opțiunea nu acceptă argumente.' ;;
  --platform-readonly|--platform-services-readonly|--platform-support-readonly|--platform-operations-readonly|--platform-moderation-empty)
    (( $# == 2 )) && [[ -n $2 && ! -e $2 && ! -L $2 ]] || fail 'Este necesar un director nou pentru rezultat.' ;;
  -*) fail 'Opțiune necunoscută.' ;;
esac
(( EUID != 0 )) || fail 'PostgreSQL necesită un utilizator fără privilegii.'
root=$(cd -- "$(dirname -- "$0")/../.." && pwd -P)
prefix=$root/.local-dev/usr
bin=$prefix/lib/postgresql/18/bin
share=$prefix/share/postgresql/18
lib=$prefix/lib/x86_64-linux-gnu
package=$root/packages/database
for tool in node openssl python3 stat mktemp readlink; do
  command -v "$tool" >/dev/null || fail "Lipsește $tool."
done
for executable in "$bin"/{postgres,psql,pg_ctl,pg_controldata,initdb} "$package"/node_modules/.bin/{prisma,tsx}; do
  [[ -x $executable ]] || fail "Lipsește $executable."
done
for file in "$share"/{postgres.bki,postgresql.conf.sample,extension/{pgcrypto,vector}.control} \
    "$prefix"/lib/postgresql/18/lib/{pgcrypto,vector}.so "$package"/{prisma/schema.prisma,src/seed.ts} \
    "$root"/packages/contracts/dist/index.js; do
  [[ -s $file ]] || fail "Lipsește $file."
done
migrations=("$package"/prisma/migrations/*/migration.sql)
[[ -s ${migrations[0]} ]] || fail 'Nu am găsit migrațiile.'
unset platform_email platform_password platform_user owner_password app_password NODE_OPTIONS LD_PRELOAD DATABASE_URL DATABASE_OWNER_URL TEST_DATABASE_ADMIN_URL \
  SARBATO_QA_DATABASE_URL SARBATO_QA_DATABASE_INSTANCE
for key in "${!PG@}" "${!PRISMA_@}" "${!DATABASE_@}"; do unset "$key"; done
pg() { LD_LIBRARY_PATH="$lib" LC_ALL=C "$@"; }
for tool in postgres psql pg_ctl pg_controldata initdb; do
  [[ $(pg "$bin/$tool" --version) == *' 18.'* ]] || fail "Versiune incompatibilă pentru $tool."
done
(cd "$package" && node -e '
  if (+process.versions.node.split(".")[0] < 22) process.exit(1)
  require.resolve(".prisma/client/default", {paths:[require.resolve("@prisma/client")]})
') || fail 'Verifică Node și clientul Prisma local.'
if [[ $1 == --preflight ]]; then
  printf 'PostgreSQL 18, pgcrypto, vector și Prisma disponibile local. %d migrații. Niciun serviciu pornit.\n' "${#migrations[@]}"
  exit 0
fi

scratch=$(mktemp -d /tmp/sarbato-android-pg.XXXXXXXXXX)
data=$scratch/data
stamp=$(stat -c '%d:%i:%u:%a' -- "$scratch")
valid_dir() {
  [[ $scratch =~ ^/tmp/sarbato-android-pg\.[A-Za-z0-9]{10}$ &&
     -d $scratch && ! -L $scratch && -O $scratch && ! -L $data &&
     $(stat -c '%d:%i:%u:%a' -- "$scratch") == "$stamp" ]]
}
own_postmaster() {
  local -a info
  [[ -f $data/postmaster.pid && ! -L $data/postmaster.pid ]] || return 1
  mapfile -t info < "$data/postmaster.pid" || return 1
  [[ ${info[0]:-} =~ ^[1-9][0-9]*$ && ${info[1]:-} == "$data" &&
     ${info[3]:-} == "$port" && $(readlink "/proc/${info[0]}/exe") == "$bin/postgres" ]]
}
cleanup() {
  local status=$?
  trap - EXIT
  trap '' HUP INT TERM
  valid_dir || fail 'Identitatea directorului temporar s-a schimbat. Curățare oprită.'
  if [[ -e $data/postmaster.pid ]]; then
    own_postmaster && pg "$bin/pg_ctl" -D "$data" -w -t 25 -m fast stop >/dev/null ||
      fail "Oprire neverificată. Director păstrat pentru control: $scratch"
  fi
  valid_dir && [[ ! -e $data/postmaster.pid ]] || fail 'Ștergere nesigură. Curățare oprită.'
  rm -rf --one-file-system -- "$scratch" || fail 'Curățare incompletă.'
  exit "$status"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
valid_dir || fail 'Director temporar nevalid.'

port=$(python3 - <<'PY'
import socket
while True:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        if port >= 10000 and port not in (54339, 55432, 59000):
            print(port)
            break
PY
)
[[ $port =~ ^[0-9]{5}$ && $port != 54339 && $port != 55432 && $port != 59000 ]] || fail 'Port temporar nevalid.'
# The repository identity migration matches "e2e" before "integration".
while :; do
  name=sarbato_android_integration_$(openssl rand -hex 8)
  [[ $name == *e2e* ]] || break
done
owner_password=$(openssl rand -hex 32)
app_password=$(openssl rand -hex 32)
[[ $name =~ ^sarbato_android_integration_[a-f0-9]{16}$ &&
   $app_password =~ ^[a-f0-9]{64}$ && $owner_password =~ ^[a-f0-9]{64}$ ]] || fail 'Date temporare nevalide.'
printf '%s\n' "$owner_password" > "$scratch/owner"
pg "$bin/initdb" -D "$data" -L "$share" -U weddingos --pwfile="$scratch/owner" \
  --auth-local=scram-sha-256 --auth-host=scram-sha-256 --encoding=UTF8 --locale=C.UTF-8 \
  >"$scratch/init.log" || fail 'Inițializare nereușită.'
rm -- "$scratch/owner"
cat >> "$data/postgresql.conf" <<CONF
listen_addresses = '127.0.0.1'
port = $port
unix_socket_directories = '$scratch'
jit = off
shared_buffers = '32MB'
maintenance_work_mem = '32MB'
max_connections = 40
max_parallel_workers = 0
max_parallel_workers_per_gather = 0
max_parallel_maintenance_workers = 0
log_statement = 'none'
CONF
# Limit both roles to the local cluster and never log connection URLs.
cat > "$data/pg_hba.conf" <<HBA
host postgres,$name weddingos 127.0.0.1/32 scram-sha-256
host $name weddingos_app 127.0.0.1/32 scram-sha-256
HBA
pg "$bin/pg_ctl" -D "$data" -l "$scratch/db.log" -w -t 40 start >/dev/null ||
  fail 'Pornirea PostgreSQL temporar a eșuat.'
own_postmaster || fail 'Procesul temporar nu a fost identificat.'
sql() {
  local role=$1 database=$2
  local -x PGPASSWORD=$owner_password
  if [[ $role == weddingos_app ]]; then PGPASSWORD=$app_password; fi
  pg "$bin/psql" -X -w -Atq -v ON_ERROR_STOP=1 -h 127.0.0.1 -p "$port" -U "$role" -d "$database"
}
cluster=$(pg "$bin/pg_controldata" "$data" | awk '/^Database system identifier:/ { print $NF }')
[[ $cluster =~ ^[0-9]+$ ]] || fail 'Identificator de cluster absent.'
identity=$(sql weddingos postgres <<'SQL'
SELECT current_setting('data_directory'),inet_server_addr(),inet_server_port(),
       current_database(),current_user,system_identifier FROM pg_control_system();
SQL
)
[[ $identity == "$data|127.0.0.1|$port|postgres|weddingos|$cluster" ]] || fail 'Cluster diferit. Operație oprită.'

# The async foundation migration grants CONNECT to weddingos_worker on a
# database literally named weddingos. This placeholder never accepts clients.
sql weddingos postgres 2>"$scratch/roles.log" <<SQL || fail 'Crearea rolurilor temporare a eșuat.'
CREATE DATABASE weddingos WITH ALLOW_CONNECTIONS false;
CREATE DATABASE $name;
CREATE ROLE weddingos_app LOGIN PASSWORD '$app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
CREATE ROLE weddingos_worker NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
GRANT CONNECT ON DATABASE $name TO weddingos_app, weddingos_worker;
SQL
sql weddingos "$name" <<< 'GRANT USAGE ON SCHEMA public TO weddingos_app, weddingos_worker;'

export NODE_ENV=test DATABASE_PURPOSE=integration
(
  cd "$package"
  export DATABASE_OWNER_URL="postgresql://weddingos:$owner_password@127.0.0.1:$port/$name?schema=public"
  export DATABASE_URL="$DATABASE_OWNER_URL" CHECKPOINT_DISABLE=1 PRISMA_HIDE_UPDATE_MESSAGE=1
  node_modules/.bin/prisma migrate deploy --schema prisma/schema.prisma >"$scratch/migrate.log" 2>&1 ||
    fail "Migrațiile au eșuat $(grep -Eo 'P[0-9]{4}\b' "$scratch/migrate.log" | head -1 || true)."
  node_modules/.bin/tsx src/seed.ts >"$scratch/seed.log" 2>&1 || fail 'Seed-ul de roluri a eșuat.'
)
verified=$(sql weddingos "$name" <<'SQL'
SELECT count(*), (SELECT count(*) FROM pg_extension WHERE extname IN ('pgcrypto','vector')),
       EXISTS(SELECT FROM role_templates WHERE system)
FROM _prisma_migrations WHERE finished_at IS NOT NULL AND rolled_back_at IS NULL;
SQL
)
[[ $verified == "${#migrations[@]}|2|t" ]] || fail 'Migrații, extensii sau roluri incomplete.'
instance=$(sql weddingos_app "$name" <<SQL
SELECT database_instance_id FROM database_identities
WHERE id='singleton' AND environment='test' AND database_purpose='integration'
  AND current_user='weddingos_app' AND current_database()='$name'
  AND inet_server_addr()='127.0.0.1' AND inet_server_port()=$port
  AND EXISTS (SELECT FROM pg_roles WHERE rolname=current_user AND NOT rolsuper
              AND NOT rolbypassrls AND NOT rolcreatedb AND NOT rolcreaterole)
  AND public.weddingos_reference_data_healthy();
SQL
)
[[ $instance =~ ^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$ ]] || fail 'Identitate sau date de referință nevalide.'
own_postmaster || fail 'Instanța temporară nu mai corespunde.'
printf 'PostgreSQL QA izolat verificat cu %d migrații și acces aplicație test/integration.\n' "${#migrations[@]}"
if [[ $1 == --check ]]; then exit 0; fi
export SARBATO_QA_DATABASE_URL="postgresql://weddingos_app:$app_password@127.0.0.1:$port/$name?schema=public"
export SARBATO_QA_DATABASE_INSTANCE="$instance" DATABASE_URL="$SARBATO_QA_DATABASE_URL"
if [[ $1 == --platform-readonly || $1 == --platform-services-readonly || $1 == --platform-moderation-empty || $1 == --platform-support-readonly || $1 == --platform-operations-readonly ]]; then
  platform_test=("$root/mobile/qa/android-platform-flow.py")
  platform_fixture="$root/mobile/qa/android-platform-fixture.sql"
  if [[ $1 == --platform-operations-readonly ]]; then
    platform_fixture="$root/mobile/qa/android-platform-operations-fixture.sql"
    platform_test=("$root/mobile/qa/android-platform-operations-flow.py")
  elif [[ $1 == --platform-support-readonly ]]; then
    platform_fixture="$root/mobile/qa/android-platform-support-fixture.sql"
    platform_test=("$root/mobile/qa/android-platform-support-flow.py")
  elif [[ $1 != --platform-readonly ]]; then
    platform_fixture="$root/mobile/qa/android-platform-services-fixture.sql"
    platform_test=("$root/mobile/qa/android-platform-services-flow.py" "$1")
  fi
  # Only this explicit mode can create a synthetic reader, before Nest starts.
  # The owner connection is confined to this bootstrap step. Pass the ephemeral
  # login via an anonymous pipe, never in the command line or environment.
  own_postmaster && valid_dir || fail 'Instanța nu mai corespunde.'
  platform_email="a$(openssl rand -hex 3)@qa.test"
  platform_password="Test9$(openssl rand -hex 8)"
  platform_login() { printf '["%s","%s"]\n' "$platform_email" "$platform_password"; }
  platform_user=$(platform_login | node "$root/mobile/qa/android-isolated-account.cjs" 2>/dev/null) ||
    fail 'Nu am putut crea contul temporar de consultare.'
  [[ $platform_user =~ ^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$ ]] || fail 'Identitate QA nevalidă.'
  {
    printf '\\set expected_db %s\n\\set expected_port %s\n\\set expected_instance %s\n\\set expected_user %s\n' \
      "$name" "$port" "$instance" "$platform_user"
    if [[ $1 == --platform-moderation-empty ]]; then printf '\\set empty_queue true\n'; fi
    cat "$platform_fixture"
  } | sql weddingos "$name" 2>&1 | awk '/^verificare-[a-z]+$/ || /ERROR:/ && $NF ~ /^[A-Z0-9]{5}$/ {print $NF}' || fail 'Pregătirea profilului de consultare a eșuat.'
  unset owner_password app_password platform_user
  platform_login | python3 -B "$root/mobile/qa/android-isolated-storage.py" \
    python3 -B "${platform_test[@]}" "$2"
else
  unset owner_password app_password
  "$@"
fi
