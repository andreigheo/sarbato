#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
# Use the local QA dependency from pnpm when sharp is not hoisted.
if ! node -p "require.resolve('sharp')" >/dev/null 2>&1; then
    for module in node_modules/.pnpm/sharp@*/node_modules/sharp; do
        if [ -d "$module" ]; then export NODE_PATH="$PWD/$(dirname "$module")"; fi
    done
fi
exec node mobile/qa/compare.cjs "$@"
