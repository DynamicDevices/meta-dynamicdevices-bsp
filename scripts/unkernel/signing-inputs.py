#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bind only pinned shared public fixtures, never factory keys. Assisted-by: Briar."""
import hashlib
import argparse
import importlib.util
import json
import re
from pathlib import Path

SIGNING_FILES = {
    'MODSIGN_PRIVKEY': 'privkey_modsign.pem', 'MODSIGN_X509': 'x509_modsign.crt',
    'SIGNING_MODSIGN_PRIVKEY': 'privkey_modsign.pem', 'SIGNING_MODSIGN_X509': 'x509_modsign.crt',
    'OPTEE_TA_SIGN_KEY': 'opteedev.key',
    'SIGNING_UBOOT_SIGN_KEY': 'ubootdev.key', 'SIGNING_UBOOT_SIGN_CRT': 'ubootdev.crt',
    'SIGNING_UBOOT_SPL_SIGN_KEY': 'spldev.key', 'SIGNING_UBOOT_SPL_SIGN_CRT': 'spldev.crt',
    'SIGNING_UEFI_SIGN_KEY': 'uefi/DB.key', 'SIGNING_UEFI_SIGN_CRT': 'uefi/DB.crt',
    'TF_A_SIGN_KEY_PATH': 'tf-a/privkey_ec_prime256v1.pem',
}


def identity(descriptor, environment=None):
    raw = Path(descriptor).read_bytes()
    value = json.loads(raw)
    for field in ('revision', 'sourceTree'):
        candidate = value.get(field)
        if not isinstance(candidate, str) or not re.fullmatch(r'[a-f0-9]{40}', candidate) or candidate == '0' * 40:
            raise ValueError('Invalid public fixture Git identity: ' + field)
    for name, entry in value['files'].items():
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('Signing input path escapes directory')
        for field, length in (('blob', 40), ('sha256', 64)):
            candidate = entry.get(field)
            if (not isinstance(candidate, str) or not re.fullmatch(r'[a-f0-9]{' + str(length) + '}', candidate)
                    or candidate == '0' * length):
                raise ValueError('Invalid public fixture ' + field + ': ' + name)
    result = dict(descriptorSha256=hashlib.sha256(raw).hexdigest(),
                repository=value['repository'], revision=value['revision'],
                sourceTree=value['sourceTree'], files=value['files'],
                deploymentTrust=False)
    if environment:
        spec = importlib.util.spec_from_file_location('signing_config', Path(__file__).with_name('check-config.py'))
        config = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(config)
        values = config.load_environment(environment)
        root = Path(values.get('SIGNING_UBOOT_SPL_SIGN_KEY', '')).parent
        if (not root.is_absolute() or '..' in root.parts or
                root.parts[-3:] != ('unkernel-test-' + values.get('MACHINE', ''), 'conf', 'factory-keys')):
            raise ValueError('Signing inputs must use the dedicated profile directory')
        for variable, name in SIGNING_FILES.items():
            if name not in result['files'] or values.get(variable) != str(root / name):
                raise ValueError('Resolved signing input mismatch: ' + variable)
        if values.get('UEFI_SIGN_KEYDIR') != str(root / 'uefi'):
            raise ValueError('Resolved UEFI signing directory mismatch')
        result['selectedDirectory'] = str(root)
    return result


def verify(descriptor, directory, environment=None):
    result = identity(descriptor, environment)
    root = Path(directory).absolute()
    if environment and result['selectedDirectory'] != str(root):
        raise ValueError('Staged fixtures differ from resolved signing directory')
    if any(p.is_symlink() for p in (root, *root.parents)):
        raise ValueError('Symlinked signing input directory is not accepted')
    for name, entry in result['files'].items():
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('Signing input path escapes directory')
        target = root / relative
        if any(p.is_symlink() for p in (target, *target.parents)):
            raise ValueError('Symlinked signing fixture is not accepted')
        contents = target.read_bytes()
        if hashlib.sha256(contents).hexdigest() != entry['sha256']:
            raise ValueError('Public signing fixture hash mismatch: ' + name)
        blob = hashlib.sha1(b'blob ' + str(len(contents)).encode('ascii') + b'\0' + contents).hexdigest()
        if blob != entry['blob']:
            raise ValueError('Public signing fixture Git blob mismatch: ' + name)
    return result


if __name__ == '__main__':
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('descriptor')
        parser.add_argument('--environment', required=True)
        parser.add_argument('--directory')
        args = parser.parse_args()
        result = (verify(args.descriptor, args.directory, args.environment) if args.directory else
                  identity(args.descriptor, args.environment))
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(str(error)) from error
