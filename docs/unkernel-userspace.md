# Testing DD userspace with unkernel

This is an opt-in testing path, not a feature to enable in production images.
The reference MACHINE is `arm64-unkernel`. Board-derived profiles retain the
real MACHINE, its architecture/tuning and recipe overrides, but build a
separate `dd-unkernel-userspace-image` with an explicit userspace package set.
They do not build or boot the board's complete factory image.

Initial profiles:

| Profile | Intended coverage | Not covered |
| --- | --- | --- |
| `kas/unkernel-tests/imx8mm-jaguar-dt510.yml` | systemd/console/fio and CPU-only GStreamer pipeline probes | HDMI, DRM/KMS, display timing, board boot |
| `kas/unkernel-tests/imx93-jaguar-eink.yml` | baseline systemd/console/fio probe using the real i.MX93 userspace tuning | E-Ink, MCU, radios, OP-TEE, secure boot |

These are source profiles, not qualified images. Resolved metadata, real
builds, package manifests and actual affected runtime tests are still required.
The DT510 profile does not select the hardware-only `dt510-hdmi-test` program.
On the pinned Scarthgap GStreamer recipe, `gst-launch-1.0` is in the main
`gstreamer1.0` package with its `tools` option enabled; there is no separate
`gstreamer1.0-tools` package. The test profile explicitly retains that option.
The E-Ink profile currently makes no application-specific test claim. Add each
compatible service/package and its real test explicitly before claiming it.

## Separation from normal builds

Use the approved remote builder only, and a distinct private `KAS_BUILD_DIR`
for every MACHINE/profile. Do not reuse the production build directory or run
Yocto tasks on the developer workstation. These profiles share pinned source
dependencies, not a mutable build directory. The current generic `build.sh`
wrapper is for the reference image only. The new separate wrapper is
`build-userspace.sh preflight|image MACHINE NEW_RESULTS_DIRECTORY`. It requires
an explicit absolute KAS_BUILD_DIR ending in `unkernel-test-MACHINE` inside
the verified private workspace. It checks resolved image metadata and records
source/profile/environment/image and package-manifest hashes. All KAS directory
variables must be absolute; omitted work/cache paths default to the bound source
checkout. Raw paths are checked before canonicalization, and the exact validated
absolute paths are exported before kas runs from the checkout. Source-only
wrapper tests do not establish real metadata, image or runtime acceptance.

The nested profiles intentionally include `kas/arm64-unkernel-base.yml` from
the repository root. Pinned kas 4.8.2 resolves string includes against that
root (`kas/includehandler.py`, lines 276–298); file-relative lookup is a legacy
fallback that emits a warning. A review claim that these includes must instead
use `../arm64-unkernel-base.yml` is contradicted by that implementation and by
the completed i.MX93 image build from `a17589f27602e533dc41d5e6e301336f4e2afafb`.
That historical build proves include resolution, not acceptance of later source.

The profiles explicitly select `lmp-base` and `DD_UNKERNEL_USERSPACE_TEST=1`.
Only the separate test image selects `dd-unkernel-userspace.bbclass`. Its
filesystem is ext4 without a physical boot disk. No MACHINE kernel provider,
device tree, firmware, OP-TEE or production security feature is removed.
The test image uses explicit packages instead of the physical boot
packagegroup. This is a declared userspace subset, not production compliance.
Dependencies of added packages still need inspection: do not suppress a
hardware requirement to force a package to build or a test to pass.

Preserved metadata can still schedule physical-kernel or boot-component build
tasks. Those outputs are not executed by unkernel and are not hardware acceptance.
The two test profiles explicitly stage `clang-cross-${TARGET_ARCH}` for
`linux-lmp-fslc-imx`: kernel metadata suppresses default compiler dependencies,
but its packaging task still needs clang's prefixed `llvm-readelf`. The wrapper
checks the resolved kernel recipe/toolchain/dependency before image tasks and
records the private kernel-environment hash in `build.json`'s `kernelToolchain`.
Native and preview preparation revalidate the saved kernel environment and
require that exact object, as well as the image environment and dependencies.
This adds a missing build dependency; it does not skip packaging or signing
checks, change the kernel provider, or alter normal factory profiles.

Normal factory images do not inherit this class. Keep their kernel, boot,
OTA/assembly/signing and hardware tests intact. The Foundries custom-machine
registration prerequisite remains unresolved; these source profiles do not
activate CI or justify retrying the rejected configuration push.

## Pinning and evidence

After the build, select the real target of the stable ext4 image alias and only
its matching image-name `.manifest`. Do not glob historical manifests or use
the preflight environment's timestamp: separate kas invocations can use different
DATETIME values. The receipt binds `imageArtifacts` (real image and manifest
names), exactly one package-manifest hash, and the staged image hash. Missing,
redirected or conflicting artifacts fail validation. Public signing fixtures
must match both their SHA256 and Git blob identities; their descriptor revision
and tree must be complete non-placeholder Git identities.

Do not create a MACHINE per unkernel release. Select and verify the SDK/runtime
separately. The existing pinned SDK file map and verifier remain the default;
the native acceptance CLI now accepts optional
`--sdk-manifest FILE EXPECTED_SHA256` after its existing positional arguments.
It checks the independent manifest digest, version/archive identity, mandatory
Node/WASM/licence entries and listed SDK files before import. Native receipts
record the selected version, archive pin and manifest digest. This does not
authorise an alternative SDK outside the live grant or prove archive download
verification in this execution. End-to-end profile/source-bound acceptance and
matrix orchestration remain unfinished.

Every actual result must bind the real MACHINE, exact clean BSP/source and
dependency revisions, resolved test profile/package manifest, image hash,
unkernel version/archive and verified SDK file hashes, and the tests executed.
The image embeds `/usr/lib/dd-unkernel-test.json` to identify its MACHINE,
requested extra packages and explicit lack of hardware/factory acceptance.
That marker is not a build receipt or proof that any runtime test passed.

Source-only CI declares PyYAML in `scripts/unkernel/ci-requirements.txt`, with
hashed binary wheels for Linux x86_64 CPython 3.11-3.14. Install those requirements
in a private virtual environment before running `ci-check.sh`; the workflow
creates its own temporary venv and does not rely on runner-preinstalled PyYAML.
The build wrapper requires `KAS_WORK_DIR` to be the bound source checkout.

Native profile acceptance is implemented separately by
`scripts/unkernel/accept-userspace.mjs`. It requires an independent expected
source commit and image hash, verifies the clean image-source checkout and
actual dependency snapshot, resolved environment, selected profile and package
manifest hashes, and records the clean acceptance-harness source separately.
It checks the embedded board identity before and after reset. DT510 additionally
runs a CPU-only GStreamer pipeline twice; this is not HDMI/DRM/KMS acceptance.
Source bindings are checked again before writing a pass receipt. Host-side
fixtures exercise the complete binding and rejection paths; real profile runtime qualification remains
pending. Browser acceptance is a separate required check, not implied by this CLI.

For a private profile preview, `prepare-preview.mjs` also requires
`--profile-source SOURCE_CHECKOUT EXPECTED_COMMIT` and the original build.json.
It checks the same complete binding before and after staging, then includes it
in the artifact manifest. Native and browser proofs share the board marker and
CPU-only GStreamer checks; run the browser proof again after Reset. Fixture
tests of staging and proof logic do not establish actual browser acceptance.
Profile receipt hashes use `raw-file-bytes`, including exact JSON whitespace
and property order, and record that mode explicitly; reformatting a receipt
therefore creates a different evidence hash even when its values are unchanged.

## Signing inputs for isolated metadata tests

Real i.MX93 metadata parsing requires signing-key inputs even for this separate
userspace image. The first preflight failed on missing factory-keys/spldev.key.
Do not disable signing checks, mask recipes, use placeholder files, or export
factory-unique keys to make that failure disappear.

With explicit scoped approval, an isolated test build may use shared public
LmP development fixtures from conf/keys at the independently pinned upstream
revision, with exact Git blob/SHA256 evidence and private staging. These files
are NOT factory-unique signing keys. Any signatures made with them offer no
deployment trust: no resulting boot/signing artifact may reach a device or be
claimed as factory, OTA or secure-boot acceptance. Normal machine/factory
configurations retain their original signing inputs. The fixture selection and
per-file hashes must accompany actual build/test receipts; a filesystem path
named factory-keys alone says nothing about the trust of its contents.

`scripts/unkernel/public-test-inputs.json` pins the shared public fixture source,
tree, Git blobs and file hashes; it contains no key bytes. The build wrapper
requires these staged fixtures, verifies the resolved signing paths stay in the
dedicated test directory, and checks every fixture before and after the image
build. `build.json` includes the descriptor hash, exact file identities and
`deploymentTrust: false`. Native acceptance checks that binding against the
clean image-source descriptor and saved environment. Older receipts without
this binding are not accepted as complete profile evidence.

Retain an independent normal-machine metadata baseline to prove isolation.
Compare like-for-like normal configurations, not the deliberately different
userspace test image against a production image.
The comparison rejects changed tuning, bootloader/signing controls and leaked
test opt-ins. Signing input paths must match exactly except for each capture's
own TOPDIR prefix; no signing-key contents are read for this comparison.

Assisted-by: Briar.
