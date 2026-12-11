#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stage only the manifest paired with the selected real image. Assisted-by: Briar."""
import json
from pathlib import Path
import shutil
import sys


def stage(deploy, machine, results):
    deploy = Path(deploy).resolve(strict=True)
    results = Path(results)
    prefix = 'dd-unkernel-userspace-image-' + machine
    # Yocto versions differ in the stable image link suffix. Neither the
    # preflight DATETIME nor a glob identifies the image produced by kas build.
    aliases = [deploy / (prefix + suffix) for suffix in ('.rootfs.ext4', '.ext4')]
    images = [p.resolve(strict=True) for p in aliases if p.exists()]
    if not images or len(set(images)) != 1:
        raise ValueError('Missing or conflicting current image aliases')
    image = images[0]
    if image.parent != deploy or not image.is_file() or image.stat().st_size == 0:
        raise ValueError('Current image escaped deploy directory or is empty')
    stem = image.name.removesuffix('.ext4').removesuffix('.rootfs')
    if not image.name.endswith('.ext4') or not (stem == prefix or stem.startswith(prefix + '-')):
        raise ValueError('Current image has an unexpected profile name')
    manifest = deploy / (stem + '.manifest')
    if manifest.resolve(strict=True) != manifest or not manifest.is_file() or not manifest.stat().st_size:
        raise ValueError('Matching current image manifest missing, empty or redirected')
    for source, name in ((image, 'dd-unkernel-userspace-image.ext4'), (manifest, manifest.name)):
        destination = results / name
        with source.open('rb') as src, destination.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        destination.chmod(0o600)
    return {'imageName': image.name, 'manifestName': manifest.name}


if __name__ == '__main__':
    try:
        if len(sys.argv) != 4:
            raise ValueError('Usage: select-userspace-artifacts.py DEPLOY MACHINE RESULTS')
        print(json.dumps(stage(*sys.argv[1:]), sort_keys=True))
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
