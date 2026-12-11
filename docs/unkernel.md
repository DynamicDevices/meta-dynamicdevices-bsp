# Standalone unkernel LmP target

Experimental ARM64 virtual userspace target: `MACHINE=arm64-unkernel`,
`DISTRO=lmp-base`, image `dd-unkernel-lmp-image`. This is not a hardware BSP,
factory identity, OTA target or replacement for physical-machine tests.

For opt-in tests retaining a physical DD MACHINE, see
[machine-derived userspace profiles](unkernel-userspace.md).
The reference was renamed from `unkernel-lmp` to `arm64-unkernel`; historical
receipts below predate that rename and do not qualify the new source/profiles.

The selected integration baseline is Scarthgap: meta-lmp
`d176612d7fc811bb8f511fcaa06dc617513c0eb5`, OE-core
`7a59dc5ee6edd9596e87c2fbcd1f2594c06b3d1b`, BitBake
`139f61fe9eec221745184a14b3618d2dfa650b91`. The generic Wrynose systemd proof
is separate. No layer compatibility string has been broadened.

## Validation status

On 9 December 2026 the clean-origin kas03→kas06 run completed at image-metadata
revision `4ebd56a9375c339fc2c7b03acb6d14aa8f2eea85`: all 3373 tasks succeeded,
1046 not rerun. The 87969792-byte ext4 image has SHA256
`e905b02ac7c3c4fb6e9964672bae35e402a87c7afcdf8e4261051d9b7932a28a`.
Task-private downloads/sstate were preserved across bounded resumed attempts;
this started from empty caches, but was not a fresh empty-cache single attempt.
Six warnings were recorded: one empty yocto-bsp recipe pattern and five DocBook
primary-download failures followed by successful mirror fallback/tasks.

That exact image passed native acceptance in 30.721 seconds with all 21 pinned
SDK/licence assets verified and an unchanged image hash before/after.
It also passed private in-app browser acceptance: systemd 255.21 PID 1,
healthy services, locked fio password, fio UID/GID 1000 SDK execution, selected
NNP/PrivateTmp/ProtectSystem checks and only guest loopback. Actual browser
Reset discarded a fio-created temporary marker; the new guest passed those
checks again. No Brave-specific acceptance is claimed.

Recipe-only metadata comparisons against baseline
`82c69bccc019ad5aa9cdd7b33efdf1395180c4a4` passed for
`imx8mm-jaguar-dt510` and `imx8mm-jaguar-sentai` at the same candidate and
dependency pins. Declared machine/distro/image/runtime settings matched;
no physical image build, factory keys or hardware access were used.
Guest CPU/memory cgroups, Docker, SMP, BPF and factory/OTA remain unproved.
Only the pids guest cgroup controller was exposed. Final review/CI and
protected integration remain required; no reproducibility claim is made.

Later review corrections change the kas layer checkout path to match the
existing `meta-virtualization` masks, extend the regression field set and
strengthen the validation tools. The results above remain historical evidence
for their named image/source, not acceptance of these changed inputs. Fresh
build, metadata and real native/browser acceptance are required before merging
the corrected configuration. New build receipts bind the image to clean source.

### Earlier cache-assisted evidence

The actual guarded kas 4.8.2 build at image-metadata revision
`58daf3546fbfd38ff5ef9cf99f5739f70bc1337d` completed on 7 December 2026:
3373 tasks succeeded, 2086 reused, one warning. Its 87969792-byte ext4 image
has SHA256 `162f5ebc43e8eabb42247c09a7fa39f11c80fd2925aadda14c3f2cc4a6214b88`.
This was cache-assisted, not clean-cache acceptance.

On 8 December that image passed real native acceptance with the tools at
`8f18263942f28957c10a5628c42669b55659749c`: all 21 SDK/licence assets verified,
systemd 255.21 PID 1, healthy multi-user services, locked fio password,
fio UID/GID 1000 SDK execution, runtime/tty/console and the selected
NNP/PrivateTmp/ProtectSystem checks. A fresh second kernel discarded the old
marker. Native acceptance completed in 44.343 seconds with guest networking
disabled and no host mounts.

The same image passed private in-app browser boot checks and fio execution.
The actual Reset button discarded a fio-created marker; the new guest ran as
fio and passed the boot/sandbox checks again. This is not Brave-specific
acceptance. Only the pids guest cgroup controller was exposed; CPU/memory guest
cgroups, Docker, SMP, BPF and factory/OTA remain unproved. Existing-machine
metadata comparisons, clean-cache acceptance and final integration are pending.

### Earlier prototype evidence

The isolated candidate at `87df5197051b9cff423fb43327009cf1fb269c55`
built with the real `lmp-base` distro on 7 December 2026: all 3373 tasks
succeeded, with 3359 reused. Its 102010880-byte ext4 image has SHA256
`83153ce5426247b1905ddff7fba35c6ba48efa33e8ad91b8976911182661d248`.
This was a cache-assisted build from frozen metadata exports and rendered
configuration, **not yet proof of the kas command below or a clean-cache build**.

That exact image booted natively with systemd 255.21 as PID 1, a healthy
multi-user system, standard fio UID/GID 1000 SDK execution, runtime/tty/console
readiness and successful NNP/PrivateTmp/ProtectSystem checks. A second native
kernel instance had no old temporary marker and booted healthy. The private
in-app browser also booted it and executed commands as fio; browser Reset
acceptance and Brave-specific acceptance remain pending. Only the pids cgroup
controller was exposed. These results validate that candidate/image, not every
future edit, a physical device or a complete Foundries product.

## Integration

The cortex-a57 tune matches unkernel's emulated ARM64 instruction subset.
`linux-dummy` is deliberate: the pinned unkernel runtime supplies its own
WebAssembly kernel, kwbox and `/usr/lib/kw`. Build only the ext4 rootfs, labelled
`kwroot`, and start runtime setup and SDK transport with native systemd units.
There is no SysV post-install script or added inittab. The machine selects its
image-marker class; existing physical targets do not select these changes.
The machine removes the `wic`, `wic.gz` and `wic.bmap` formats that `lmp-base`
adds later: unkernel consumes ext4 directly, without a partitioned disk or WKS
layout. This does not change the LmP userspace or physical-target image formats.
It also marks OE's default `rtc qemu-usermode` machine-feature backfill as
considered: those features do not describe the unkernel runtime. An empty
`MACHINE_FEATURES` assignment alone did not prevent that late backfill in
attempt 08. A real kas 4.8.2 preflight from a fresh independent checkout at
`58daf3546fbfd38ff5ef9cf99f5739f70bc1337d` now confirms empty resolved machine
features along with ext4-only outputs, fio, systemd and the console settings.
The saved environment SHA256 is
`3e650240635a09d8434bf0ca29fb4d94aaf19091d81590af3ef77504c1a5a9e5`.
The kas image and boot results above validate this correction; the earlier
prototype alone did not validate the changed metadata.

The dedicated minimal test image uses the actual `lmp-base` distro and requires
PAM/systemd. It does not derive from `lmp-base-console-image`, which
unconditionally adds Docker and OTA utilities. Nothing here proves those
components or changes the existing factory/product images. Distro security
flags and features remain intact. The guest uses `${LMP_USER}` (normally `fio`)
and the distro's existing static UID/GID 1000 tables; no synthetic SDK user or
extra ID tables are added. Password login stays locked for this private proof,
and no passwordless sudo is installed. SDK callers explicitly select `fio` or
root; this does not assert full product login/provisioning equivalence.

## Runtime and acceptance

Pinned SDK: `0.3.0-261202-b033dc7`; archive SHA256
`8d080d9446794c444e5a86704781d23e7ce33638c795d2293338a728977a91c3`.
The external SDK is not fetched into a guest recipe or baked into this rootfs.
No guest networking, host mounts/devices or persistent guest identity.

Required acceptance for each integration candidate: exact image hash, `/etc/os-release` identifies lmp-base,
systemd is actual PID 1, boot reaches running/multi-user with no failed units,
both unkernel services active, console/SDK execution, selected sandbox controls
and a fresh boot after Reset. Record actual kernel/controller limitations.
The portable guest check also requires the fio shadow password field to be
locked, without emitting that field or any hash. That assertion passed for
the accepted kas06 image described above; the earlier prototype proof did
not include this explicit password-state check.
Do not mask failed services or relax security to pass. The one-CPU generic proof
exposed only the pids controller; CPU/memory cgroups, BPF firewalling, SMP,
snapshots, Docker and OSTree/OTA need separate evidence.

### Portable native acceptance

The runner and guest checks live in `scripts/unkernel/`. Host-only unit tests
do not import the SDK or boot a guest:

```sh
node --test scripts/unkernel/test-runner.mjs
node --test scripts/unkernel/test-preview.mjs
python3 scripts/unkernel/test-config.py
python3 scripts/unkernel/test-build.py
sh -n scripts/unkernel/guest-proof.sh
```

`sh scripts/unkernel/ci-check.sh` runs this complete lightweight suite. The
existing `yocto-lens (BSP + distro)` CI job also runs it with Node 24.22.1,
read-only repository permissions and no retained checkout credentials. No SDK,
Yocto toolchain or npm dependency download is needed for these fixtures; the
Node setup action reuses the hosted runner's tool cache when available. PR
triggers are unfiltered so the required check cannot remain pending simply
because a change touches only tools or documentation. Heavy metadata/build and
real guest/browser acceptance still belong on the approved ai-tools executor;
passing these CI fixtures is not that acceptance.

Native guest execution belongs on ai-tools, inside the existing unprivileged,
no-host-mount, no-guest-network test service (at most five minutes, two CPUs,
3 GiB). Do not run these guest tests on the developer laptop. Obtain the pinned
SDK archive through its licensed distribution, verify the SHA256 above before
extracting into a fresh private directory and retain provenance of the extracted
runtime. The CLI rejects a changed `node.mjs` before importing it (pinned entry
SHA256 `bcea031a6a4d59de33282f7ffa849d9727438c6fd99e9c2a163d7242f3c5ba83`),
then verifies all 18 distribution files and three licence/notice files against
`sdk-files.json`. That map was recorded from the accepted pinned extraction,
including its nested `_chunks`, WASM and web entry. No runtime code is imported
during verification. Obtain and verify the licensed original archive as above;
the map is not permission to redistribute SDK binaries or change their licence.
Use the verified archive's `package/dist/node.mjs` as SDK_NODE_ENTRY below.

```sh
node scripts/unkernel/test-guest.mjs "$SDK_NODE_ENTRY" "$IMAGE" \
  "$EXPECTED_IMAGE_SHA256" "$NEW_RESULT_DIR"
```

The image hash must come from the selected build's receipt, not a hash silently
computed from whichever image happens to be present. The parent of the result
directory must exist; the result directory itself must not. The runner refuses
overwriting old evidence and verifies the image before boot and after guest
shutdown. It retains separate guest/fio/reset outputs and a boot log, writes
`acceptance.json` only after successful shutdown and exits 124 after 240 seconds.
The outer service's independent deadline is still required. A fresh native
kernel is not browser Reset evidence. Browser acceptance must separately prove
boot, fio execution, a marker followed by Reset, marker absence and healthy boot
on the same image/runtime. Never treat mocked unit tests as guest acceptance.

### Portable private browser preview

From a checkout containing these tools, stage only verified static assets into
a new directory. No guest or SDK code executes during staging:

```sh
node scripts/unkernel/prepare-preview.mjs "$VERIFIED_SDK_PACKAGE" "$IMAGE" \
  "$EXPECTED_IMAGE_SHA256" "$BUILD_RECEIPT_JSON" "$NEW_WEBROOT"
```

`VERIFIED_SDK_PACKAGE` is the archive's `package/` directory, not `dist/`.
`BUILD_RECEIPT_JSON` is the build wrapper's `build.json`: it binds the image
hash to the clean source commit/tree, checked before and after the build.
Run staging from the clean checkout of the exact source that produced the
receipt. Staging resolves its real Git HEAD/tree and refuses a nonexistent,
stale, dirty or mismatched source. The artifact includes the verified source
tree and a receipt SHA256 with an explicit `buildReceiptHashMode`. Generic
previews use `json-stringify`: whitespace is ignored after parsing, but JSON
property order is preserved, not canonicalized. Userspace profiles instead use
`raw-file-bytes`, binding the exact receipt file including order and whitespace.
The helper verifies every pinned SDK file and retained licence/notice,
checks the input image hash, copies only that allowlist plus the page/checks,
and hashes the copies again. It writes `artifact.json` last with the image,
source and SDK identities and all staged artifact hashes. An existing output
directory is refused; failed staging is not a ready preview. SDK assets and
image binaries are not vendored into this Git repository or approved for public
publication by this private-preview procedure.

On ai-tools run the portable static server under the approved unprivileged,
loopback-only service with its enforced lifetime/resource limits:

```sh
# PRIVATE_TOKEN_FILE is a new0600 file owned by the service user, outside WEBROOT.
# Create once per launch; never print its contents into logs, chat or source.
(umask 077; node -e 'require("node:fs").writeFileSync(process.argv[1], require("node:crypto").randomBytes(32).toString("hex"), {flag:"wx",mode:0o600})' "$PRIVATE_TOKEN_FILE")
node scripts/unkernel/serve-preview.mjs "$NEW_WEBROOT" "$LOOPBACK_PORT" "$PRIVATE_TOKEN_FILE"
```

`node scripts/unkernel/serve-preview.mjs --check "$NEW_WEBROOT"` performs the
same startup artifact checks without binding a port or executing guest code.

Loopback alone does not authenticate other users on a shared host. Every asset,
including `artifact.json`, requires the per-launch token as `Authorization:
Bearer TOKEN` or the server's HttpOnly/SameSite=Strict cookie. In a trusted
browser, navigate privately to `http://127.0.0.1:PORT/?token=TOKEN` once; the
server sets the host-only cookie and immediately redirects to `/` without the
secret. Do not copy this secret URL into shared histories, screenshots or logs.
Existing server logs contain no request URLs. Relaunch with a fresh token;
old cookies then fail. Missing/wrong credentials return401, never artifacts.

The server validates the ready manifest and all artifact hashes before binding
only 127.0.0.1. It serves only the fixed staged allowlist, supports GET/HEAD and
single byte ranges, sets COOP/COEP and refuses writes or external Host headers.
It has no guest-control/upload/proxy API. The page shows the exact source/image
identity, defaults to fio SDK execution and exposes explicit boot/check/reset
buttons; it contains no personal paths, fixed host address or approval expiry.
The enclosing infra launcher still owns host identity, SSH forwarding and the
four-hour/approval-expiry cutoff. Starting this server alone does not establish
those controls, prove browser boot or prove Reset semantics. Preserve the
existing accepted preview until an explicitly selected replacement is ready.

## Build configuration

From this repository on the approved builder, use:

```sh
kas build kas/arm64-unkernel-base.yml
```

For guarded preflight followed by that exact kas build command, use
`sh scripts/unkernel/build.sh image "$NEW_RESULTS_DIRECTORY"` from an approved
builder checkout. `preflight` instead of `image` stops after resolving/checking
metadata. The results parent must exist and the new directory must not.
Set `UNKERNEL_PRIVATE_WORKSPACE` to an existing absolute, non-symlinked
directory owned by the build user's UID/GID with mode `0700`. The checkout,
results, `KAS_WORK_DIR`, `KAS_BUILD_DIR` and `KAS_REPO_REF_DIR` must remain
inside that boundary, without symlinked path components. The wrapper rejects
an absent or unsafe boundary before invoking kas. Infrastructure provisioning
must establish this protection; the portable wrapper never changes ownership
or permissions of existing directories.
`KAS_WORK_DIR` must resolve to the source checkout containing the wrapper;
leaving it unset selects that checkout. A separate work directory is rejected
before kas so source and dependency receipts describe the actual build inputs.

The outer shell keeps `umask 077`; only kas shell/build children get `022`,
as required by OE-core sanity. Environment redirection stays outside those
children. New result directories are `0700`, collected images and private
environment/receipt files `0600`. Build-internal files may be `0644`/`0755`
behind the private boundary. Root and same-UID processes still have access;
copying build files outside it loses that protection. Do not disable sanity,
globally change the wrapper mask, or publish private environment dumps.
`KAS_BUILD_DIR` may select a separate absolute build directory; kas and the
collector must use the same value. Record the selected kas/tool dependency
versions and package hashes. The successful infra preflight used kas 4.8.2 in
task-local Python storage, with runtime dependency versions and archive hashes
retained in its installation report/lock. Its isolated Python package-build
tools are separate inputs, not covered by a runtime-only dependency lock.
No host package upgrade is required. Build configuration uses checkout-local download/sstate storage;
record any explicit verified-cache overlay rather than silently treating cache
reuse as a clean-cache build.

All external repositories in that file use exact commits. The additional
Dynamic Devices parent and distro layers retain the existing BSP's shared
class dependencies, including the unchanged signing override. The distro-layer
pin is the parent repository's recorded gitlink, not its current working HEAD.
The additional
hardware metadata layers supply recipes matched by the BSP's existing appends;
loading them does not select a physical machine or enable its device features.
Do not hide dangling appends or weaken QA to parse this target. The build uses
its own downloads/sstate directories, one concurrent BitBake task, two parser
workers and at most two compile workers. Native Clang compiles with one worker:
concurrent LLVM table generators exceeded the 3 GiB builder limit. The complete
standard LmP toolchain and LLVM targets remain unchanged, as do the memory and
swap limits. The portable kas path has cache-assisted build/boot validation,
not clean-cache acceptance. Scarthgap metadata is not assumed
to reuse Wrynose sstate. This command is a configuration interface,
not evidence that the remote build has passed.

Before a new image build, retain the actual `bitbake -e dd-unkernel-lmp-image`
output and validate it without sourcing/evaluating shell content:

```sh
python3 scripts/unkernel/check-config.py "$RESOLVED_ENVIRONMENT"
```

The guard checks machine/distro, linux-dummy, PAM/systemd, standard fio identity,
console/VT configuration, empty resolved machine features, ext4-only formats and
the selected runtime/image class. It rejects late WIC/backfill drift rather than
assuming source assignments are the final metadata. It does not prove account
password policy or runtime behaviour; guest acceptance remains required.
For existing-machine regressions, save environments with the same pins,
configuration and recipe first at the pre-unkernel BSP and then at the candidate:

```sh
python3 scripts/unkernel/regression-config.py "$PHYSICAL_MACHINE" "$BASELINE_BSP" "$BASELINE_REVISION" "$BASELINE_OVERRIDE"
python3 scripts/unkernel/regression-config.py "$PHYSICAL_MACHINE" "$CANDIDATE_BSP" "$CANDIDATE_REVISION" "$CANDIDATE_OVERRIDE"
```

Run these commands from the candidate tooling checkout on the approved builder.
The BSP arguments select independent source trees at the explicit expected
revisions. The helper rejects a wrong revision or dirty tree and records the
commit/tree identities in the override's environment metadata;
the override paths must not exist. The helper validates that the physical
machine configuration exists and writes only the machine, `core-image-minimal`
target and local BSP path override. JSON is accepted as YAML by kas. It neither
runs metadata nor supplies factory identity or credentials.

Using the candidate's pinned manifest for both comparisons, run each environment
capture serially, with separate absolute build directories and new output paths:

```sh
# Private regression capture: REGRESSION_RESULTS must be a new directory outside
# version control, with an existing parent. Stop on any failure; never clobber.
(
set -euC
umask 077
mkdir -m 0700 "$REGRESSION_RESULTS"
REGRESSION_MANIFEST="$REGRESSION_RESULTS/manifest.yml"
BASELINE_ENV="$REGRESSION_RESULTS/baseline.env"
CANDIDATE_ENV="$REGRESSION_RESULTS/candidate.env"
cat kas/arm64-unkernel-base.yml > "$REGRESSION_MANIFEST"
python3 scripts/unkernel/source_identity.py "$BASELINE_BSP" --expected "$BASELINE_REVISION" > "$REGRESSION_RESULTS/baseline-source.json"
KAS_BUILD_DIR="$BASELINE_BUILD" kas shell "$REGRESSION_MANIFEST:$BASELINE_OVERRIDE" -c 'bitbake -e -b "/openembedded-core/meta/recipes-core/images/core-image-minimal[.]bb$"' > "$BASELINE_ENV"
python3 scripts/unkernel/source_identity.py "$BASELINE_BSP" --expected "$BASELINE_REVISION" > "$REGRESSION_RESULTS/baseline-source-after.json"
cmp "$REGRESSION_RESULTS/baseline-source.json" "$REGRESSION_RESULTS/baseline-source-after.json"
python3 scripts/unkernel/source_identity.py "$BASELINE_BSP" --expected "$BASELINE_REVISION" --environment "$BASELINE_ENV" > "$REGRESSION_RESULTS/baseline-capture.json"
python3 scripts/unkernel/source_identity.py "$CANDIDATE_BSP" --expected "$CANDIDATE_REVISION" > "$REGRESSION_RESULTS/candidate-source.json"
KAS_BUILD_DIR="$CANDIDATE_BUILD" kas shell "$REGRESSION_MANIFEST:$CANDIDATE_OVERRIDE" -c 'bitbake -e -b "/openembedded-core/meta/recipes-core/images/core-image-minimal[.]bb$"' > "$CANDIDATE_ENV"
python3 scripts/unkernel/source_identity.py "$CANDIDATE_BSP" --expected "$CANDIDATE_REVISION" > "$REGRESSION_RESULTS/candidate-source-after.json"
cmp "$REGRESSION_RESULTS/candidate-source.json" "$REGRESSION_RESULTS/candidate-source-after.json"
python3 scripts/unkernel/source_identity.py "$CANDIDATE_BSP" --expected "$CANDIDATE_REVISION" --environment "$CANDIDATE_ENV" > "$REGRESSION_RESULTS/candidate-capture.json"
python3 scripts/unkernel/check-config.py "$CANDIDATE_ENV" --baseline "$BASELINE_ENV" \
  --source-identity "$REGRESSION_RESULTS/candidate-capture.json" \
  --baseline-source-identity "$REGRESSION_RESULTS/baseline-capture.json"
)
```

Stop if either capture fails; never compare its partial output as acceptance.
The comparison requires distinct source commits AND trees, binds both source
records to the exact environment hashes, and includes them in its receipt.
Two copies of the same source, or different commits with an identical tree,
cannot establish existing-machine regression acceptance.
Do not overlap these captures with builds sharing mutable checkouts. These are
metadata-only operations: no physical image build, factory access or device test.
All declared comparison fields must be present, including legitimately empty
values, except `USE_VT`: this variable is unset in the accepted DT510/Sentai
captures. Its presence and value must still match between baseline and candidate.

Use `-e -b` only for this environment capture, never for image building: it
loads the selected machine, distro, recipe and applicable appends without
constructing the whole dependency graph. Named-target `bitbake -e
core-image-minimal` also parses unrelated manufacturing recipes. On the pinned
baseline those may fail for absent factory signing keys; the existing DD
warning override and LmP fatal helper also share a Python function name. Do not
disable signing checks, fabricate keys or compare failed partial dumps to make
that full parse pass. Recipe-only capture neither changes those controls nor
proves that a full physical-image parse/build succeeds.
The anchored buildfile expression selects only the pinned OE-core recipe,
regardless of the kas shell's working directory; BitBake rejects zero or
multiple matches.

The comparison requires the same existing physical machine and distro, compares
the declared machine/image/runtime settings including unset-versus-empty values,
rejects incomplete environment dumps and leaked unkernel settings.
It is metadata regression evidence only,
not a physical-hardware or complete-package/task-graph equivalence claim.

Yocto tasks run on the approved ai-tools executor, not the developer laptop.
Build, boot and publication evidence is kept in the owning
`infra/experiments/unkernel-briar` experiment. The current clean-origin resumed
build and existing-machine recipe-only comparisons are described above;
the earlier cache-assisted image alone does not close those gates. No bit-for-bit reproducibility
claim is made: timestamps, UUIDs and task signatures require comparison.
The existing public desktop and standalone proof are unchanged.

## Source attribution

Machine tuning, rootfs label and image-marker integration are derived from
[meta-unkernel](https://github.com/thomas-roos/meta-unkernel) commit
`adf72f26fd3c0d7ed53cdfb31eaad8fc0d66e97b`, copyright 2026 meta-unkernel
contributors, under MIT. See `licenses/meta-unkernel.MIT`. The systemd units
follow the separately tested Briar proof rather than upstream's SysV integration.

Assisted-by: Briar.
