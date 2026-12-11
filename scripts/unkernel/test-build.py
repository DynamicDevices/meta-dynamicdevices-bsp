#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Host-only build-wrapper tests with a fake kas, never real metadata/Yocto.

Assisted-by: Briar.
"""
import hashlib
import importlib.util
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from test_source_identity import MOCK_GIT

RUNNER = Path(__file__).with_name('build.sh')
MOCK = '''
import json, os, pathlib, sys
args = sys.argv[1:]
with open(os.environ['MOCK_CALLS'], 'a') as log:
    log.write(json.dumps(args) + '\\n')
mask = os.umask(0)
os.umask(mask)
expected = 0o077 if args == ['--version'] else 0o022
assert mask == expected, (args, oct(mask))
if args == ['--version']:
    print('kas fixture, not a real build')
elif args[0] == 'shell':
    print(os.environ['MOCK_ENV'])
elif args[0] == 'build':
    deploy = pathlib.Path(os.environ['KAS_BUILD_DIR']) / 'tmp/deploy/images/arm64-unkernel'
    deploy.mkdir(parents=True)
    (deploy / 'dd-unkernel-lmp-image-arm64-unkernel.rootfs.ext4').write_bytes(b'fake image')
    (deploy / 'dd-unkernel-lmp-image-arm64-unkernel.rootfs.manifest').write_text('fake package')
else:
    sys.exit(2)
'''


class BuildWrapperTests(unittest.TestCase):
    def test_native_compiler_memory_flags_are_recipe_scoped(self):
        manifest = RUNNER.parents[2] / 'kas/arm64-unkernel-base.yml'
        text = manifest.read_text()
        self.assertIn('PARALLEL_MAKE:pn-clang-native = "-j 1"', text)
        self.assertIn('CXXFLAGS:remove:pn-clang-native = "-pipe"', text)
        self.assertIn('CXXFLAGS:append:pn-clang-native = " --param=ggc-min-expand=10 --param=ggc-min-heapsize=32768"', text)
        # Never apply the GCC-specific memory parameters to target CXXFLAGS.
        parameter_lines = [line.strip() for line in text.splitlines()
                           if '--param=' in line]
        self.assertEqual(len(parameter_lines), 1)
        self.assertTrue(parameter_lines[0].startswith('CXXFLAGS:append:pn-clang-native ='))

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.root.chmod(0o700)
        scripts = self.root / 'checkout/scripts/unkernel'
        scripts.mkdir(parents=True)
        for name in ('build.sh', 'private-workspace.py', 'source_identity.py', 'check-config.py'):
            shutil.copyfile(RUNNER.with_name(name), scripts / name)
        self.runner = scripts / 'build.sh'
        kas = self.root / 'kas'
        kas.write_text(f'#!{sys.executable}\n' + MOCK)
        kas.chmod(0o755)
        git = self.root / 'git-fixture'
        git.write_text(f'#!{sys.executable}\n' + MOCK_GIT)
        git.chmod(0o755)
        self.calls = self.root / 'calls.jsonl'
        values = {'MACHINE': 'arm64-unkernel', 'DISTRO': 'lmp-base', 'LMP_USER': 'fio',
                  'VIRTUAL-RUNTIME_init_manager': 'systemd',
                  'PREFERRED_PROVIDER_virtual/kernel': 'linux-dummy',
                  'SERIAL_CONSOLES': '', 'USE_VT': '0', 'MACHINE_FEATURES': '',
                  'IMAGE_FSTYPES': 'ext4', 'DISTRO_FEATURES': 'pam systemd',
                  'IMAGE_CLASSES': 'dd-unkernel-image',
                  'IMAGE_INSTALL': 'dd-unkernel-runtime',
                  'MACHINE_ESSENTIAL_EXTRA_RDEPENDS': 'dd-unkernel-runtime'}
        self.environment = os.environ | {
            'PATH': str(self.root) + os.pathsep + os.environ['PATH'],
            'MOCK_CALLS': str(self.calls),
            'MOCK_ENV': '\n'.join(f'{key}="{value}"' for key, value in values.items()),
            'KAS_BUILD_DIR': str(self.root / 'build'),
            'BRIAR_GIT': str(git),
            'UNKERNEL_PRIVATE_WORKSPACE': str(self.root),
        }
        self.results = self.root / 'results'

    def run_wrapper(self, mode, umask=0o022, cwd=None):
        return subprocess.run(['sh', str(self.runner), mode, str(self.results)],
                              env=self.environment, capture_output=True, text=True, umask=umask, cwd=cwd)

    def test_relative_kas_paths_refused_from_another_working_directory(self):
        caller = self.root / 'caller'
        caller.mkdir()
        (caller / 'relative-cache').mkdir()
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        (self.runner.parent.parent.parent / 'relative-cache').symlink_to(outside.name)
        for name in ('KAS_BUILD_DIR', 'KAS_WORK_DIR', 'KAS_REPO_REF_DIR'):
            previous = self.environment.get(name)
            self.environment[name] = 'relative-cache'
            with self.subTest(variable=name):
                result = self.run_wrapper('preflight', cwd=caller)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('KAS paths must be absolute', result.stderr)
                self.assertFalse(self.calls.exists())
                self.assertFalse(self.results.exists())
            if previous is None:
                del self.environment[name]
            else:
                self.environment[name] = previous

    def test_environment_stays_private_with_permissive_caller_umask(self):
        result = self.run_wrapper('preflight', umask=0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.results.stat().st_mode & 0o777, 0o700)
        self.assertEqual((self.results / 'image.env').stat().st_mode & 0o777, 0o600)

    def test_hostile_inherited_mask_and_all_private_receipts(self):
        result = self.run_wrapper('image', umask=0o777)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.results.stat().st_mode & 0o777, 0o700)
        for path in self.results.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600, path.name)

    def test_missing_boundary_is_rejected(self):
        del self.environment['UNKERNEL_PRIVATE_WORKSPACE']
        self.assertNotEqual(self.run_wrapper('image').returncode, 0)
        self.assertFalse(self.calls.exists())

    def test_separate_kas_work_directory_rejected_before_kas(self):
        other = self.root / 'other-checkout'
        other.mkdir()
        self.environment['KAS_WORK_DIR'] = str(other)
        result = self.run_wrapper('image')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('bound source checkout', result.stderr)
        self.assertFalse(self.calls.exists())

    def test_unset_kas_work_directory_uses_bound_checkout(self):
        self.environment.pop('KAS_WORK_DIR', None)
        result = self.run_wrapper('preflight')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_permissive_boundary_is_rejected(self):
        self.root.chmod(0o755)
        self.assertNotEqual(self.run_wrapper('image').returncode, 0)
        self.assertFalse(self.calls.exists())

    def test_symlinked_boundary_is_rejected(self):
        link = self.root / 'alias'
        link.symlink_to(self.root, target_is_directory=True)
        self.environment['UNKERNEL_PRIVATE_WORKSPACE'] = str(link)
        self.assertNotEqual(self.run_wrapper('image').returncode, 0)
        self.assertFalse(self.calls.exists())

    def test_build_outside_boundary_is_rejected(self):
        self.environment['KAS_BUILD_DIR'] = '/outside-private-workspace/build'
        self.assertNotEqual(self.run_wrapper('image').returncode, 0)
        self.assertFalse(self.calls.exists())

    def test_wrong_owner_is_rejected(self):
        spec = importlib.util.spec_from_file_location('boundary', RUNNER.with_name('private-workspace.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.object(module.os, 'geteuid', return_value=os.geteuid() + 1):
            with self.assertRaisesRegex(ValueError, 'current identity'):
                module.check(str(self.root), [str(self.results)])

    def test_symlinked_build_path_is_rejected(self):
        link = self.root / 'build-link'
        link.symlink_to(self.root, target_is_directory=True)
        self.environment['KAS_BUILD_DIR'] = str(link / 'build')
        self.assertNotEqual(self.run_wrapper('image').returncode, 0)
        self.assertFalse(self.calls.exists())

    def test_dirty_source_is_rejected_before_kas(self):
        self.environment['MOCK_GIT_DIRTY'] = ' M source'
        self.assertNotEqual(self.run_wrapper('image').returncode, 0)
        self.assertFalse(self.calls.exists())

    def test_preflight_does_not_build(self):
        result = self.run_wrapper('preflight')
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual([call[0] for call in calls], ['--version', 'shell'])
        self.assertEqual(json.loads((self.results / 'resolved-config.json').read_text())['result'], 'pass')

    def test_bad_metadata_prevents_build(self):
        self.environment['MOCK_ENV'] = self.environment['MOCK_ENV'].replace('IMAGE_FSTYPES="ext4"', 'IMAGE_FSTYPES="ext4 wic"')
        result = self.run_wrapper('image')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('ext4 only', result.stderr)
        self.assertFalse((self.root / 'build').exists())

    def test_build_uses_exact_kas_command_and_collects_image(self):
        result = self.run_wrapper('image')
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()]
        self.assertEqual(calls[-1], ['build', 'kas/arm64-unkernel-base.yml'])
        self.assertEqual((self.results / 'dd-unkernel-lmp-image.ext4').read_bytes(), b'fake image')
        self.assertEqual((self.results / 'image.sha256').read_text().split()[0], hashlib.sha256(b'fake image').hexdigest())
        receipt = json.loads((self.results / 'build.json').read_text())
        self.assertEqual(receipt['sourceCommit'], 'a' * 40)
        self.assertTrue(receipt['clean'])
        self.assertEqual(receipt['imageSha256'], hashlib.sha256(b'fake image').hexdigest())

    def test_existing_evidence_is_preserved(self):
        self.results.mkdir()
        (self.results / 'old').write_text('keep')
        result = self.run_wrapper('preflight')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.results / 'old').read_text(), 'keep')
        self.assertFalse(self.calls.exists())


class FailedUnitQueryTests(unittest.TestCase):
    """Execute only the failed-unit shell fragment with a fake systemctl."""

    def query(self, status, output):
        proof = RUNNER.with_name('guest-proof.sh').read_text()
        fragment = proof[proof.index('failed_units='):proof.index('systemctl is-active multi-user')]
        with tempfile.TemporaryDirectory() as directory:
            mock = Path(directory) / 'systemctl'
            mock.write_text('#!/bin/sh\nprintf "%s" "$MOCK_OUTPUT"\nexit "$MOCK_STATUS"\n')
            mock.chmod(0o755)
            return subprocess.run(['sh', '-ec', fragment], capture_output=True, text=True,
                                  env=os.environ | {'PATH': directory + os.pathsep + os.environ['PATH'],
                                                    'MOCK_STATUS': str(status), 'MOCK_OUTPUT': output})

    def test_empty_success_passes(self):
        self.assertEqual(self.query(0, '').returncode, 0)

    def test_failed_query_is_not_an_empty_success(self):
        result = self.query(1, '')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('FAIL_FAILED_UNIT_QUERY', result.stdout)

    def test_failed_unit_output_is_rejected(self):
        self.assertNotEqual(self.query(0, 'broken.service loaded failed failed\n').returncode, 0)


if __name__ == '__main__':
    unittest.main()
