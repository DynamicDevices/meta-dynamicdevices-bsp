SUMMARY = "Opt-in DD MACHINE userspace probe under unkernel"
DESCRIPTION = "Explicit userspace package selection using the real MACHINE tuning; not its factory image, hardware emulation or OTA acceptance."
LICENSE = "MIT"

# Do not inherit core-image-minimal's packagegroup-core-boot: that pulls the
# physical MACHINE's kernel/firmware dependencies into a userspace-only test.
# Normal board images retain their complete boot and security requirements.
inherit core-image dd-unkernel-userspace
IMAGE_INSTALL = "base-files base-passwd busybox systemd"
