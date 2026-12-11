#!/bin/sh
# SPDX-License-Identifier: MIT
# Pure source/fixture checks only: no SDK import, guest, server deployment or
# Yocto execution. Safe on the GitHub-hosted CI runner. Assisted-by: Briar.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
cd "$root"
python3 -c 'import yaml' || {
  echo 'PyYAML is required: install scripts/unkernel/ci-requirements.txt in a private virtual environment.' >&2
  exit 1
}
sh -n scripts/unkernel/guest-proof.sh
sh -n scripts/unkernel/build.sh
sh -n scripts/unkernel/build-userspace.sh
node --check scripts/unkernel/preview/app.mjs
python3 scripts/unkernel/test-config.py
python3 scripts/unkernel/test-build.py
python3 scripts/unkernel/test_source_identity.py
python3 scripts/unkernel/test-regression.py
python3 scripts/unkernel/test-userspace.py
python3 scripts/unkernel/test-userspace-build.py
node --test scripts/unkernel/test-runner.mjs scripts/unkernel/test-preview.mjs \
  scripts/unkernel/test-sdk-selection.mjs scripts/unkernel/test-profile-binding.mjs
