#!/bin/sh
# SPDX-License-Identifier: MIT
# Approved remote builder only; outer privacy controls unchanged. Assisted-by: Briar.
set -eu
umask 077
test "$#" -eq 3 || { echo 'Usage: build-userspace.sh preflight|image MACHINE NEW_RESULTS_DIRECTORY' >&2; exit 2; }
case "$1" in preflight|image) mode=$1 ;; *) exit 2 ;; esac
case "$2" in imx8mm-jaguar-dt510|imx93-jaguar-eink) machine=$2 ;; *) exit 2 ;; esac
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
KAS_WORK_DIR=${KAS_WORK_DIR:-$root}
KAS_REPO_REF_DIR=${KAS_REPO_REF_DIR:-$root}
# kas runs after cd: reject relative values before validating their raw paths.
for kas_path in "${KAS_BUILD_DIR:-}" "$KAS_WORK_DIR" "$KAS_REPO_REF_DIR"; do
  case "$kas_path" in /*) ;; *) echo 'KAS paths must be absolute' >&2; exit 2 ;; esac
done
# Refuse the generic/default/production build directory, even inside the boundary.
test -n "${KAS_BUILD_DIR:-}"
case "$KAS_BUILD_DIR" in /*/unkernel-test-"$machine") ;; *) echo 'A dedicated absolute profile KAS_BUILD_DIR is required' >&2; exit 2 ;; esac
python3 "$root/scripts/unkernel/private-workspace.py" "$0" "$root" "$3" \
  "$KAS_BUILD_DIR" "${KAS_WORK_DIR:-$root}" "${KAS_REPO_REF_DIR:-$root}"
KAS_WORK_DIR=${KAS_WORK_DIR:-$root}
test "$(realpath -e -- "$KAS_WORK_DIR")" = "$root" || {
  echo 'KAS_WORK_DIR must be the bound source checkout' >&2; exit 2;
}
export KAS_WORK_DIR
KAS_BUILD_DIR=$(realpath -m -- "$KAS_BUILD_DIR")
KAS_WORK_DIR=$(realpath -e -- "$KAS_WORK_DIR")
KAS_REPO_REF_DIR=$(realpath -m -- "$KAS_REPO_REF_DIR")
export KAS_BUILD_DIR KAS_WORK_DIR KAS_REPO_REF_DIR
results=$(realpath -m "$3")
test ! -e "$results"
mkdir "$results"
cd "$root"
profile=kas/unkernel-tests/$machine.yml
python3 scripts/unkernel/source_identity.py "$root" > "$results/source.json"
kas --version > "$results/kas-version.txt"
printf 'BUILD_PHASE=userspace-resolve\n'
(umask 022; exec kas shell "$profile" -c 'bitbake -e dd-unkernel-userspace-image') > "$results/image.env"
python3 scripts/unkernel/check-userspace-config.py "$results/image.env" "$machine" > "$results/resolved-config.json"
python3 scripts/unkernel/signing-inputs.py scripts/unkernel/public-test-inputs.json \
  --environment "$results/image.env" --directory "$KAS_BUILD_DIR/conf/factory-keys" > "$results/test-signing-inputs.json"
printf 'BUILD_PHASE=userspace-kernel-toolchain-preflight\n'
(umask 022; exec kas shell "$profile" -c 'bitbake -e virtual/kernel') > "$results/kernel.env"
python3 scripts/unkernel/check-userspace-config.py --kernel "$results/kernel.env" "$machine" > "$results/kernel-toolchain.json"
python3 scripts/unkernel/dependency-identity.py "$root" > "$results/dependencies.json"
python3 scripts/unkernel/source_identity.py "$root" > "$results/source-after-preflight.json"
cmp "$results/source.json" "$results/source-after-preflight.json"
if [ "$mode" = preflight ]; then exit 0; fi
printf 'BUILD_PHASE=userspace-image\n'
(umask 022; exec kas build "$profile")
python3 scripts/unkernel/signing-inputs.py scripts/unkernel/public-test-inputs.json \
  --environment "$results/image.env" --directory "$KAS_BUILD_DIR/conf/factory-keys" > "$results/test-signing-inputs-after-build.json"
cmp "$results/test-signing-inputs.json" "$results/test-signing-inputs-after-build.json"
python3 scripts/unkernel/source_identity.py "$root" > "$results/source-after-build.json"
cmp "$results/source.json" "$results/source-after-build.json"
python3 scripts/unkernel/dependency-identity.py "$root" > "$results/dependencies-after-build.json"
cmp "$results/dependencies.json" "$results/dependencies-after-build.json"
deploy=$KAS_BUILD_DIR/tmp/deploy/images/$machine
python3 scripts/unkernel/select-userspace-artifacts.py "$deploy" "$machine" "$results" \
  > "$results/image-artifacts.json"
python3 - "$results" "$profile" <<'PY'
import hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1])
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
receipt = json.loads((root / 'source.json').read_text())
artifacts = json.loads((root / 'image-artifacts.json').read_text())
receipt.update(schema=1, profile=sys.argv[2], profileSha256=digest(pathlib.Path(sys.argv[2])),
               imageArtifacts=artifacts,
               imageSha256=digest(root / 'dd-unkernel-userspace-image.ext4'),
               resolved=json.loads((root / 'resolved-config.json').read_text()),
               kernelToolchain=json.loads((root / 'kernel-toolchain.json').read_text()),
               dependencies=json.loads((root / 'dependencies.json').read_text()),
               testSigningInputs=json.loads((root / 'test-signing-inputs.json').read_text()),
               packageManifests={artifacts['manifestName']: digest(root / artifacts['manifestName'])})
with (root / 'build.json').open('x') as stream:
    json.dump(receipt, stream, sort_keys=True)
    stream.write('\n')
PY
printf 'BUILD_PHASE=userspace-complete\n'
