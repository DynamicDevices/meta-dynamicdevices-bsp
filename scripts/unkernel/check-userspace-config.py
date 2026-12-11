#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate saved profile metadata as data, not shell. Assisted-by: Briar."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

PROFILES = ('imx8mm-jaguar-dt510', 'imx93-jaguar-eink')
spec = importlib.util.spec_from_file_location('config', Path(__file__).with_name('check-config.py'))
config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(config)


def check(values, machine):
    if machine not in PROFILES:
        raise ValueError('Unknown userspace test profile')
    for key, expected in {
        'MACHINE': machine, 'DISTRO': 'lmp-base', 'TARGET_ARCH': 'aarch64',
        'PN': 'dd-unkernel-userspace-image', 'DD_UNKERNEL_USERSPACE_TEST': '1',
        'VIRTUAL-RUNTIME_init_manager': 'systemd', 'LMP_USER': 'fio',
    }.items():
        config.require(values, key, expected)
    if values.get('IMAGE_FSTYPES', '').split() != ['ext4']:
        raise ValueError('Test image must resolve to ext4 only')
    if not values.get('PREFERRED_PROVIDER_virtual/kernel') or values['PREFERRED_PROVIDER_virtual/kernel'] == 'linux-dummy':
        raise ValueError('Physical MACHINE kernel provider must not be replaced')
    if not {'pam', 'systemd'} <= set(values.get('DISTRO_FEATURES', '').split()):
        raise ValueError('Missing required distro features')
    if 'dd-unkernel-runtime' not in values.get('IMAGE_INSTALL', '').split():
        raise ValueError('Missing test runtime')
    if 'dd_unkernel_test_identity' not in values.get('ROOTFS_POSTPROCESS_COMMAND', ''):
        raise ValueError('Missing profile identity hook')
    packages = values.get('DD_UNKERNEL_USERSPACE_PACKAGES', '').split()
    if not set(packages) <= set(values.get('IMAGE_INSTALL', '').split()):
        raise ValueError('Requested userspace packages are missing')
    return {'machine': machine, 'distro': values['DISTRO'], 'targetArch': values['TARGET_ARCH'],
            'imageRecipe': values['PN'], 'additionalPackages': packages,
            'hardwareAcceptance': False, 'factoryOtaAcceptance': False}


if __name__ == '__main__':
    try:
        if len(sys.argv) != 3:
            raise ValueError('Usage: check-userspace-config.py IMAGE_ENV MACHINE')
        environment = Path(sys.argv[1])
        receipt = check(config.load_environment(environment), sys.argv[2])
        receipt['environmentSha256'] = hashlib.sha256(environment.read_bytes()).hexdigest()
        print(json.dumps(receipt, sort_keys=True))
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
