# SPDX-License-Identifier: MIT
# Opt-in image adapter, not a MACHINE or a factory-image replacement.
# Assisted-by: Briar.
inherit features_check dd-unkernel-image
REQUIRED_DISTRO_FEATURES = "pam systemd"

python () {
    if d.getVar('DD_UNKERNEL_USERSPACE_TEST') != '1':
        raise bb.parse.SkipRecipe('Select an explicit unkernel userspace test profile')
    if d.getVar('DISTRO') != 'lmp-base':
        raise bb.parse.SkipRecipe('Userspace probes require lmp-base, not the factory/OTA distro')
    if d.getVar('TARGET_ARCH') != 'aarch64':
        raise bb.parse.SkipRecipe('Only AArch64 userspace is currently supported')
}

# Only this image uses a filesystem without a physical boot disk. Do not change
# the MACHINE's kernel provider, device trees, firmware or security features.
IMAGE_FSTYPES = "ext4"
IMAGE_FSTYPES:remove = "wic wic.gz wic.bmap"
EXTRA_IMAGECMD:ext4 = "-i 4096 -L kwroot"
IMAGE_INSTALL:append = " dd-unkernel-runtime ${DD_UNKERNEL_USERSPACE_PACKAGES}"
DD_UNKERNEL_USERSPACE_PACKAGES ?= ""

ROOTFS_POSTPROCESS_COMMAND:append = " dd_unkernel_test_identity;"
python dd_unkernel_test_identity () {
    import json
    import os
    identity = {
        'schema': 1,
        'mode': 'userspace-test-only',
        'machine': d.getVar('MACHINE'),
        'targetArch': d.getVar('TARGET_ARCH'),
        'distro': d.getVar('DISTRO'),
        'additionalPackages': (d.getVar('DD_UNKERNEL_USERSPACE_PACKAGES') or '').split(),
        'hardwareAcceptance': False,
        'factoryOtaAcceptance': False,
    }
    destination = os.path.join(d.getVar('IMAGE_ROOTFS'), 'usr/lib/dd-unkernel-test.json')
    with open(destination, 'w') as stream:
        json.dump(identity, stream, sort_keys=True)
        stream.write('\n')
}
