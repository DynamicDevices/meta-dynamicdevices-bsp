#!/bin/sh
# SPDX-License-Identifier: MIT
# Run inside the approved ai-tools builder, never on the developer laptop.
# Assisted-by: Briar.
set -eu
# Full BitBake environments may contain credentials. Do not inherit a public umask.
umask 077
case ${1:-} in preflight|image) mode=$1 ;; *) echo 'Usage: build.sh preflight|image NEW_RESULTS_DIRECTORY' >&2; exit 2 ;; esac
test "$#" -eq 2
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
KAS_BUILD_DIR=${KAS_BUILD_DIR:-$root/build}
KAS_WORK_DIR=${KAS_WORK_DIR:-$root}
KAS_REPO_REF_DIR=${KAS_REPO_REF_DIR:-$root}
# kas runs after cd: relative values must not acquire a different meaning.
for kas_path in "$KAS_BUILD_DIR" "$KAS_WORK_DIR" "$KAS_REPO_REF_DIR"; do
  case "$kas_path" in /*) ;; *) echo 'KAS paths must be absolute' >&2; exit 2 ;; esac
done
# Validate raw paths before realpath can hide an unexpected symlink.
python3 "$root/scripts/unkernel/private-workspace.py" "$0" "$root" "$2" \
  "${KAS_BUILD_DIR:-$root/build}" "${KAS_WORK_DIR:-$root}" \
  "${KAS_REPO_REF_DIR:-$root}"
KAS_WORK_DIR=${KAS_WORK_DIR:-$root}
test "$(realpath -e -- "$KAS_WORK_DIR")" = "$root" || {
  echo 'KAS_WORK_DIR must be the bound source checkout' >&2; exit 2;
}
export KAS_WORK_DIR
KAS_BUILD_DIR=$(realpath -m -- "$KAS_BUILD_DIR")
KAS_WORK_DIR=$(realpath -e -- "$KAS_WORK_DIR")
KAS_REPO_REF_DIR=$(realpath -m -- "$KAS_REPO_REF_DIR")
export KAS_BUILD_DIR KAS_WORK_DIR KAS_REPO_REF_DIR
results=$(realpath -m "$2")
test ! -e "$results"
mkdir "$results"
cd "$root"
python3 scripts/unkernel/source_identity.py "$root" > "$results/source.json"
command -v kas >/dev/null
kas --version > "$results/kas-version.txt"
# Keep the full environment private. Never evaluate a saved environment as shell.
printf 'BUILD_PHASE=kas-resolve\n'
(umask 022; exec kas shell kas/arm64-unkernel-base.yml -c 'bitbake -e dd-unkernel-lmp-image') \
  > "$results/image.env"
python3 scripts/unkernel/check-config.py "$results/image.env" \
  > "$results/resolved-config.json"
python3 scripts/unkernel/source_identity.py "$root" > "$results/source-after-preflight.json"
cmp "$results/source.json" "$results/source-after-preflight.json"
printf 'PREFLIGHT=kas-lmp-base-systemd-ext4\n'
if [ "$mode" = preflight ]; then exit 0; fi
printf 'BUILD_PHASE=kas-image\n'
(umask 022; exec kas build kas/arm64-unkernel-base.yml)
python3 scripts/unkernel/source_identity.py "$root" > "$results/source-after-build.json"
cmp "$results/source.json" "$results/source-after-build.json"
deploy=${KAS_BUILD_DIR:-$root/build}/tmp/deploy/images/arm64-unkernel
image=$deploy/dd-unkernel-lmp-image-arm64-unkernel.rootfs.ext4
if [ ! -s "$image" ]; then image=$deploy/dd-unkernel-lmp-image-arm64-unkernel.ext4; fi
test -s "$image"
install -m 0600 "$image" "$results/dd-unkernel-lmp-image.ext4"
(cd "$results" && sha256sum dd-unkernel-lmp-image.ext4 > image.sha256)
python3 - "$results" <<'PY'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
receipt = json.loads((root / 'source.json').read_text())
receipt.update(schema=1, imageSha256=(root / 'image.sha256').read_text().split()[0])
with (root / 'build.json').open('x') as stream:
    json.dump(receipt, stream, sort_keys=True)
    stream.write('\n')
PY
for manifest in "$deploy"/dd-unkernel-lmp-image-arm64-unkernel*.manifest; do
  test -f "$manifest"
  cp "$manifest" "$results/"
done
printf 'BUILD_PHASE=kas-complete\n'
