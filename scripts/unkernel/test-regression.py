#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Pure configuration fixtures; no kas, BitBake or physical target execution.
# Assisted-by: Briar.
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('regression-config.py')
spec = importlib.util.spec_from_file_location('regression_config', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class RegressionConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'bsp'
        machines = self.source / 'conf/machine'
        machines.mkdir(parents=True)
        (machines / 'physical.conf').write_text('# fixture only\n')

    def test_override_changes_only_machine_target_and_local_bsp_path(self):
        data = module.configuration('physical', self.source)
        self.assertEqual(set(data), {'header', 'machine', 'target', 'repos'})
        self.assertEqual(data['machine'], 'physical')
        self.assertEqual(data['target'], 'core-image-minimal')
        self.assertEqual(data['repos'], {'meta-dynamicdevices-bsp': {'path': str(self.source)}})

    def test_no_virtual_missing_or_path_injected_machine(self):
        for machine in ['unkernel-lmp', 'missing', '../physical', 'physical;false']:
            with self.subTest(machine=machine), self.assertRaises(ValueError):
                module.configuration(machine, self.source)

    def test_cli_writes_new_config_without_overwriting_evidence(self):
        output = self.root / 'override.json'
        command = [sys.executable, str(SCRIPT), 'physical', str(self.source), str(output)]
        subprocess.run(command, check=True, capture_output=True)
        original = output.read_text()
        self.assertEqual(json.loads(original)['machine'], 'physical')
        result = subprocess.run(command, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(output.read_text(), original)


if __name__ == '__main__':
    unittest.main()
