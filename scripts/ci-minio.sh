#!/usr/bin/env bash
# The upstream Docker Hub image is unavailable. Use the same Linux build
# as local E2E, scoped to this disposable GitHub runner.
set -euo pipefail
work=$(mktemp -d "${RUNNER_TEMP:?}/sarbato-minio.XXXXXX")
cd "$work"
curl --fail --silent --show-error --location --retry 3 --max-time 120 \
  https://conda.anaconda.org/conda-forge/linux-64/minio-server-2025.10.15.17.29.55-ha770c72_1.conda \
  -o minio.conda
echo '4de06c59e37080837f9c6c3b40f1eac87c4b8dbf2f693b453de721bbe3354b72  minio.conda' | sha256sum --check
unzip -p minio.conda 'pkg-*.tar.zst' | tar --zstd -xf - bin/minio
export MINIO_ROOT_USER=weddingos MINIO_ROOT_PASSWORD=weddingos-local-storage-secret
export MINIO_BROWSER=off
port=${MINIO_CI_PORT:-59000}
nohup ./bin/minio server --address "127.0.0.1:$port" "$work/data" >server.log 2>&1 </dev/null &
pid=$!
echo "$pid" >server.pid
for attempt in {1..30}; do
  sleep 1
  kill -0 "$pid" || break
  if curl --silent --fail --max-time 2 "http://127.0.0.1:$port/minio/health/ready"; then
    exit 0
  fi
done
cat server.log >&2
exit 1
