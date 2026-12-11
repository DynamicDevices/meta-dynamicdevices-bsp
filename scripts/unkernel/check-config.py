#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check saved bitbake -e output, never execute or source it. Assisted-by: Briar."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ASSIGNMENT = re.compile(r'^(?:export )?([^\s=]+)="(.*)"$')
REGRESSION_KEYS = (
    'MACHINE', 'DISTRO', 'MACHINE_FEATURES', 'MACHINE_FEATURES_BACKFILL_CONSIDERED', 'SERIAL_CONSOLES', 'USE_VT',
    'PREFERRED_PROVIDER_virtual/kernel', 'IMAGE_FSTYPES', 'IMAGE_CLASSES',
    'MACHINE_ESSENTIAL_EXTRA_RDEPENDS', 'IMAGE_INSTALL',
    'VIRTUAL-RUNTIME_init_manager', 'DISTRO_FEATURES', 'LMP_USER',
)


def load_environment(filename):
    values = {}
    with Path(filename).open() as stream:
        for line in stream:
            match = ASSIGNMENT.fullmatch(line.rstrip('\n'))
            if match:
                key, value = match.groups()
                if key in values:
                    raise ValueError(f'Duplicate resolved assignment: {key}')
                values[key] = value
    return values


def require(values, key, expected):
    if key not in values or values[key] != expected:
        raise ValueError(f'{key}: expected {expected!r}, got {values.get(key)!r}')


def check_virtual(values):
    for key, expected in {
        'MACHINE': 'arm64-unkernel', 'DISTRO': 'lmp-base', 'LMP_USER': 'fio',
        'VIRTUAL-RUNTIME_init_manager': 'systemd',
        'PREFERRED_PROVIDER_virtual/kernel': 'linux-dummy',
        'SERIAL_CONSOLES': '', 'USE_VT': '0', 'MACHINE_FEATURES': '',
    }.items():
        require(values, key, expected)
    if values.get('IMAGE_FSTYPES', '').split() != ['ext4']:
        raise ValueError('IMAGE_FSTYPES must resolve to ext4 only')
    for key, required in {
        'DISTRO_FEATURES': {'pam', 'systemd'},
        'IMAGE_CLASSES': {'dd-unkernel-image'},
        'MACHINE_ESSENTIAL_EXTRA_RDEPENDS': {'dd-unkernel-runtime'},
        'IMAGE_INSTALL': {'dd-unkernel-runtime'},
    }.items():
        if not required <= set(values.get(key, '').split()):
            raise ValueError(f'{key}: missing required virtual-machine values')


def check_regression(values, baseline):
    if not values.get('MACHINE') or values['MACHINE'] == 'arm64-unkernel':
        raise ValueError('Regression comparison requires an existing physical MACHINE')
    require(values, 'DISTRO', 'lmp-base')
    # Equal sparse/failed dumps are not evidence of unchanged metadata.
    for key in ('MACHINE', 'DISTRO', 'IMAGE_FSTYPES', 'IMAGE_CLASSES',
                'IMAGE_INSTALL', 'DISTRO_FEATURES',
                'VIRTUAL-RUNTIME_init_manager', 'LMP_USER'):
        if not values.get(key) or not baseline.get(key):
            raise ValueError(f'Incomplete existing-machine environment: {key}')
    for key in REGRESSION_KEYS:
        # USE_VT is legitimately unset in the accepted DT510/Sentai captures.
        # Every other declared field is required, even when its value is empty.
        if key != 'USE_VT' and (key not in values or key not in baseline):
            raise ValueError(f'Incomplete existing-machine environment: {key}')
        if (key in values) != (key in baseline) or values.get(key) != baseline.get(key):
            raise ValueError(f'Existing-machine regression: {key}')
        if 'unkernel' in values.get(key, ''):
            raise ValueError(f'Virtual-machine setting leaked into {key}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('environment', type=Path)
    parser.add_argument('--baseline', type=Path,
                        help='Existing-machine environment from pre-unkernel BSP; same pins/config/target')
    parser.add_argument('--source-identity', type=Path)
    parser.add_argument('--baseline-source-identity', type=Path)
    args = parser.parse_args()
    if args.baseline and args.environment.samefile(args.baseline):
        raise ValueError('Baseline and candidate must be distinct files, not the same inode')
    values = load_environment(args.environment)
    if args.baseline:
        candidate = bound_identity(args.source_identity, args.environment)
        baseline = bound_identity(args.baseline_source_identity, args.baseline)
        if (candidate['sourceCommit'] == baseline['sourceCommit'] or
                candidate['sourceTree'] == baseline['sourceTree']):
            raise ValueError('Regression requires distinct source commits and trees')
        check_regression(values, load_environment(args.baseline))
    else:
        check_virtual(values)
    # Print a compact receipt; callers save it outside public source history.
    receipt = {'result': 'pass', 'mode': 'regression' if args.baseline else 'virtual',
               'environment_sha256': hashlib.sha256(args.environment.read_bytes()).hexdigest(),
               'resolved': {key: values[key] for key in REGRESSION_KEYS if key in values}}
    if args.baseline:
        receipt['baseline_sha256'] = hashlib.sha256(args.baseline.read_bytes()).hexdigest()
        receipt['source'] = candidate
        receipt['baseline_source'] = baseline
    print(json.dumps(receipt, sort_keys=True))


def bound_identity(filename, environment):
    if filename is None:
        raise ValueError('Both environment-bound source identity files are required')
    identity = json.loads(filename.read_text())
    if identity.get('clean') is not True:
        raise ValueError('Source identity must be clean')
    for key in ('sourceCommit', 'sourceTree'):
        value = identity.get(key, '')
        if not re.fullmatch(r'[a-f0-9]{40}', value) or value == '0' * 40:
            raise ValueError('Source identity requires nonzero exact commit/tree')
    if identity.get('environmentSha256') != hashlib.sha256(environment.read_bytes()).hexdigest():
        raise ValueError('Source identity does not bind this environment')
    return identity


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(str(error)) from error
