#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read exact clean Git source identity. No source mutation. Assisted-by: Briar."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def source_identity(source, expected=None):
    root = Path(source).resolve(strict=True)
    def git(*args):
        return subprocess.check_output(
            [os.environ.get('BRIAR_GIT', 'git'), '-C', str(root), *args],
            text=True, timeout=15).strip()
    if Path(git('rev-parse', '--show-toplevel')).resolve() != root:
        raise ValueError('Source must be the repository root')
    revision = git('rev-parse', 'HEAD')
    tree = git('rev-parse', 'HEAD^{tree}')
    for value in (revision, tree):
        if not re.fullmatch(r'[a-f0-9]{40}', value) or value == '0' * 40:
            raise ValueError('Source identity is not an exact nonzero revision/tree')
    if expected is not None and revision != expected:
        raise ValueError('Source revision differs from expected revision')
    if git('status', '--porcelain', '--untracked-files=normal'):
        raise ValueError('Dirty source is not accepted')
    return {'sourceCommit': revision, 'sourceTree': tree, 'clean': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--expected')
    parser.add_argument('--environment', type=Path,
                        help='Bind the completed environment capture to this source')
    args = parser.parse_args()
    try:
        identity = source_identity(args.source, args.expected)
        if args.environment:
            identity['environmentSha256'] = hashlib.sha256(args.environment.read_bytes()).hexdigest()
        print(json.dumps(identity, sort_keys=True))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error
