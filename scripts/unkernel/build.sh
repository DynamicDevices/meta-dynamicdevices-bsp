#!/bin/sh
# SPDX-License-Identifier: MIT
# Run inside the approved ai-tools builder, never on the developer laptop.
# Assisted-by: Briar.
set -eu
# Full BitBake environments may contain credentials. Do not inherit a public umask.
umask 077
case ${1:-} in preflight|image) mode=$1 ;; *) echo 'Usage: build.sh preflight|image NEW_RESULTS_DIRECTORY' >&2; exit 2 ;; esac
test "$#" -eq 2
results=$(realpath -m "$2")
test ! -e "$results"
mkdir "$results"
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
cd "$root"
python3 scripts/unkernel/source_identity.py "$root" > "$results/source.json"
command -v kas >/dev/null
kas --version > "$results/kas-version.txt"
# Keep the full environment private. Never evaluate a saved environment as shell.
printf 'BUILD_PHASE=kas-resolve\n'
kas shell kas/unkernel-lmp-base.yml -c 'bitbake -e dd-unkernel-lmp-image' \
  > "$results/image.env"
python3 scripts/unkernel/check-config.py "$results/image.env" \
  > "$results/resolved-config.json"
python3 scripts/unkernel/source_identity.py "$root" > "$results/source-after-preflight.json"
cmp "$results/source.json" "$results/source-after-preflight.json"
printf 'PREFLIGHT=kas-lmp-base-systemd-ext4\n'
if [ "$mode" = preflight ]; then exit 0; fi
printf 'BUILD_PHASE=kas-image\n'
kas build kas/unkernel-lmp-base.yml
python3 scripts/unkernel/source_identity.py "$root" > "$results/source-after-build.json"
cmp "$results/source.json" "$results/source-after-build.json"
deploy=${KAS_BUILD_DIR:-$root/build}/tmp/deploy/images/unkernel-lmp
image=$deploy/dd-unkernel-lmp-image-unkernel-lmp.rootfs.ext4
if [ ! -s "$image" ]; then image=$deploy/dd-unkernel-lmp-image-unkernel-lmp.ext4; fi
test -s "$image"
install -m 0644 "$image" "$results/dd-unkernel-lmp-image.ext4"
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
for manifest in "$deploy"/dd-unkernel-lmp-image-unkernel-lmp*.manifest; do
  test -f "$manifest"
  cp "$manifest" "$results/"
done
printf 'BUILD_PHASE=kas-complete\n'
