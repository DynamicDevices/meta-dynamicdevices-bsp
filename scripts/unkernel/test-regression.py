#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Pure configuration fixtures; no kas, BitBake or physical target execution.
# Assisted-by: Briar.
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from test_source_identity import MOCK_GIT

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
        git = self.root / 'git-fixture'
        git.write_text(f'#!{sys.executable}\n' + MOCK_GIT)
        git.chmod(0o755)
        self.patch = patch.dict(os.environ, {'BRIAR_GIT': str(git)})
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_override_records_exact_source_and_machine_target_path(self):
        data = module.configuration('physical', self.source, 'a' * 40)
        self.assertEqual(set(data), {'header', 'machine', 'target', 'repos', 'env'})
        self.assertEqual(data['env']['BRIAR_BSP_SOURCE_COMMIT'], 'a' * 40)
        self.assertEqual(data['machine'], 'physical')
        self.assertEqual(data['target'], 'core-image-minimal')
        self.assertEqual(data['repos'], {'meta-dynamicdevices-bsp': {'path': str(self.source)}})

    def test_no_virtual_missing_or_path_injected_machine(self):
        for machine in ['arm64-unkernel', 'missing', '../physical', 'physical;false']:
            with self.subTest(machine=machine), self.assertRaises(ValueError):
                module.configuration(machine, self.source, 'a' * 40)

    def test_wrong_revision_and_dirty_source_are_rejected(self):
        with self.assertRaises(ValueError): module.configuration('physical', self.source, 'c' * 40)
        with patch.dict(os.environ, {'MOCK_GIT_DIRTY': ' M machine.conf'}):
            with self.assertRaises(ValueError): module.configuration('physical', self.source, 'a' * 40)

    def test_cli_writes_new_config_without_overwriting_evidence(self):
        output = self.root / 'override.json'
        command = [sys.executable, str(SCRIPT), 'physical', str(self.source), 'a' * 40, str(output)]
        subprocess.run(command, check=True, capture_output=True)
        original = output.read_text()
        self.assertEqual(json.loads(original)['machine'], 'physical')
        result = subprocess.run(command, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(output.read_text(), original)


class DocumentedCaptureTests(unittest.TestCase):
    """Run the actual documented shell sequence with fake kas and validator."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'kas').mkdir()
        (self.root / 'kas/arm64-unkernel-base.yml').write_text('fixture manifest\n')
        tools = self.root / 'bin'
        tools.mkdir()
        kas = tools / 'kas'
        kas.write_text('#!/bin/sh\necho "$KAS_BUILD_DIR" >> "$MOCK_CALLS"\n'
                       'if [ "$KAS_BUILD_DIR" = baseline ] && [ "$MOCK_FAIL" = 1 ]; then exit 7; fi\n'
                       'echo "fixture environment"\n')
        kas.chmod(0o755)
        validator = tools / 'python3'
        validator.write_text('#!/bin/sh\nexit 0\n')
        validator.chmod(0o755)
        self.results = self.root / 'results'
        self.calls = self.root / 'calls'
        self.environment = os.environ | {'PATH': str(tools) + os.pathsep + os.environ['PATH'],
            'REGRESSION_RESULTS': str(self.results), 'BASELINE_BUILD': 'baseline',
            'BASELINE_BSP': 'baseline-source', 'CANDIDATE_BSP': 'candidate-source',
            'BASELINE_REVISION': 'a' * 40, 'CANDIDATE_REVISION': 'b' * 40,
            'CANDIDATE_BUILD': 'candidate', 'BASELINE_OVERRIDE': 'base.yml',
            'CANDIDATE_OVERRIDE': 'candidate.yml', 'MOCK_FAIL': '0', 'MOCK_CALLS': str(self.calls)}
        doc = (SCRIPT.parents[2] / 'docs/unkernel.md').read_text()
        self.command = doc.split('```sh\n# Private regression capture:', 1)[1].split('```', 1)[0]
        self.command = '# Private regression capture:' + self.command

    def run_capture(self):
        return subprocess.run(['sh', '-ec', self.command], cwd=self.root,
                              env=self.environment, umask=0, capture_output=True, text=True)

    def test_private_modes_and_no_clobber(self):
        result = self.run_capture()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.results.stat().st_mode & 0o777, 0o700)
        for file in self.results.iterdir():
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
        previous = {file.name: file.read_bytes() for file in self.results.iterdir()}
        self.assertNotEqual(self.run_capture().returncode, 0)
        self.assertEqual(previous, {file.name: file.read_bytes() for file in self.results.iterdir()})
        self.assertEqual(self.calls.read_text().splitlines(), ['baseline', 'candidate'])

    def test_failed_baseline_stops_before_candidate(self):
        self.environment['MOCK_FAIL'] = '1'
        self.assertNotEqual(self.run_capture().returncode, 0)
        self.assertFalse((self.results / 'candidate.env').exists())
        self.assertEqual(self.calls.read_text().splitlines(), ['baseline'])


if __name__ == '__main__':
    unittest.main()
