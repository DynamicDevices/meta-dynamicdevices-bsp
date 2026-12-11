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
The E-Ink profile currently makes no application-specific test claim. Add each
compatible service/package and its real test explicitly before claiming it.

## Separation from normal builds

Use the approved remote builder only, and a distinct private `KAS_BUILD_DIR`
for every MACHINE/profile. Do not reuse the production build directory or run
Yocto tasks on the developer workstation. These profiles share pinned source
dependencies, not a mutable build directory. The current generic `build.sh`
wrapper is for the reference image only; board-profile execution/receipts are
not implemented by substituting a MACHINE into that wrapper.

The profiles explicitly select `lmp-base` and `DD_UNKERNEL_USERSPACE_TEST=1`.
Only the separate test image selects `dd-unkernel-userspace.bbclass`. Its
filesystem is ext4 without a physical boot disk. No MACHINE kernel provider,
device tree, firmware, OP-TEE or production security feature is removed.
The test image uses explicit packages instead of the physical boot
packagegroup. This is a declared userspace subset, not production compliance.
Dependencies of added packages still need inspection: do not suppress a
hardware requirement to force a package to build or a test to pass.

Normal factory images do not inherit this class. Keep their kernel, boot,
OTA/assembly/signing and hardware tests intact. The Foundries custom-machine
registration prerequisite remains unresolved; these source profiles do not
activate CI or justify retrying the rejected configuration push.

## Pinning and evidence

Do not create a MACHINE per unkernel release. Select and verify the SDK/runtime
separately. The existing pinned SDK file map and verifier remain the default;
arbitrary SDK selection/matrix execution is not yet implemented. Never import
an alternative SDK without an explicit reviewed version/file-hash binding.

Every actual result must bind the real MACHINE, exact clean BSP/source and
dependency revisions, resolved test profile/package manifest, image hash,
unkernel version/archive and verified SDK file hashes, and the tests executed.
The image embeds `/usr/lib/dd-unkernel-test.json` to identify its MACHINE,
requested extra packages and explicit lack of hardware/factory acceptance.
That marker is not a build receipt or proof that any runtime test passed.

Retain an independent normal-machine metadata baseline to prove isolation.
Compare like-for-like normal configurations, not the deliberately different
userspace test image against a production image.

Assisted-by: Briar.
