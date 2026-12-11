require recipes-core/images/core-image-minimal.bb

SUMMARY = "Standalone LmP base userspace for unkernel verification"
DESCRIPTION = "A virtual BSP integration test, not a factory image or Docker/OTA acceptance. Select DISTRO=lmp-base."
LICENSE = "MIT"
COMPATIBLE_MACHINE = "^arm64-unkernel$"
inherit features_check
REQUIRED_DISTRO_FEATURES = "pam systemd"
IMAGE_INSTALL:append = " dd-unkernel-runtime"

# Fail rather than accidentally demonstrating a different distro.
python () {
    if d.getVar('DISTRO') != 'lmp-base':
        raise bb.parse.SkipRecipe('dd-unkernel-lmp-image requires DISTRO=lmp-base')
}
