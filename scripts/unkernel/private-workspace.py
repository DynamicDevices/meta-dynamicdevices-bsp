#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reject unsafe build boundaries before kas runs. Assisted-by: Briar."""
import os
from pathlib import Path
import stat
import sys


def check(workspace, paths):
    if not workspace:
        raise ValueError('UNKERNEL_PRIVATE_WORKSPACE is required')
    boundary = Path(workspace)
    if not boundary.is_absolute():
        raise ValueError('Private workspace must be absolute')
    info = boundary.lstat()
    if (not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o700
            or info.st_uid != os.geteuid() or info.st_gid != os.getegid()):
        raise ValueError('Private workspace must be owner/group current identity, mode 0700')
    for path in [boundary, *(Path(value).absolute() for value in paths)]:
        if '..' in path.parts:
            raise ValueError('Parent traversal is not accepted')
        # Check even ancestors above the boundary; resolving first would hide links.
        for component in [path, *path.parents]:
            if component.is_symlink():
                raise ValueError('Symlinked workspace/build paths are not accepted')
        if not path.is_relative_to(boundary):
            raise ValueError('Source, build and results must stay inside private workspace')


if __name__ == '__main__':
    try:
        check(os.environ.get('UNKERNEL_PRIVATE_WORKSPACE'), sys.argv[1:])
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
