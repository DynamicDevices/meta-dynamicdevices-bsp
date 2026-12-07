#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate a kas override for existing-machine metadata comparisons only.

No BitBake execution, source edits, device access or factory identity.
Assisted-by: Briar.
"""
import argparse
import json
from pathlib import Path
import re


def configuration(machine, bsp_source):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', machine) or machine == 'unkernel-lmp':
        raise ValueError('Select an existing physical MACHINE, not the virtual target')
    source = Path(bsp_source).resolve(strict=True)
    if not source.is_dir() or not (source / 'conf/machine' / (machine + '.conf')).is_file():
        raise ValueError('Selected MACHINE is not present in the BSP source tree')
    return {'header': {'version': 14}, 'machine': machine,
            'target': 'core-image-minimal',
            'repos': {'meta-dynamicdevices-bsp': {'path': str(source)}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('machine')
    parser.add_argument('bsp_source', type=Path)
    parser.add_argument('new_output', type=Path)
    args = parser.parse_args()
    data = configuration(args.machine, args.bsp_source)
    # JSON is a YAML subset accepted by kas. No external YAML dependency needed.
    with args.new_output.open('x') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(str(error)) from error
