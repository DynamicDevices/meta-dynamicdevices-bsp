#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bind actual clean kas dependency checkouts to pins. Assisted-by: Briar."""
import json
from pathlib import Path
import re
import sys
import yaml
from source_identity import source_identity


def snapshot(source):
    root = Path(source).resolve(strict=True)
    manifest = yaml.safe_load((root / 'kas/arm64-unkernel-base.yml').read_text())
    identities = {}
    for name, repo in manifest['repos'].items():
        relative = Path(repo['path'])
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('Dependency path must remain inside source workspace')
        raw = root / relative
        if any(p.is_symlink() for p in (raw, *raw.parents)):
            raise ValueError('Symlinked dependency checkout is not accepted')
        checkout = raw.resolve(strict=True)
        if not checkout.is_relative_to(root):
            raise ValueError('Dependency checkout escapes source workspace')
        expected = repo.get('commit')
        if checkout != root and (not re.fullmatch('[a-f0-9]{40}', expected or '') or expected == '0' * 40):
            raise ValueError('Dependency needs an exact nonzero commit pin')
        identities[name] = source_identity(checkout, expected)
    return identities


if __name__ == '__main__':
    try:
        if len(sys.argv) != 2:
            raise ValueError('Usage: dependency-identity.py SOURCE_CHECKOUT')
        print(json.dumps(snapshot(sys.argv[1]), sort_keys=True))
    except Exception as error:
        raise SystemExit(str(error)) from error
