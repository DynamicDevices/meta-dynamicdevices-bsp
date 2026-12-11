#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Pure saved-output tests, no BitBake or SDK. Assisted-by: Briar.
import importlib.util
from pathlib import Path
import tempfile
import os
import subprocess
import sys
import unittest

spec = importlib.util.spec_from_file_location('check_config', Path(__file__).with_name('check-config.py'))
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class ConfigTests(unittest.TestCase):
    def virtual(self):
        return {'MACHINE': 'arm64-unkernel', 'DISTRO': 'lmp-base', 'LMP_USER': 'fio',
                'VIRTUAL-RUNTIME_init_manager': 'systemd',
                'PREFERRED_PROVIDER_virtual/kernel': 'linux-dummy',
                'SERIAL_CONSOLES': '', 'USE_VT': '0', 'MACHINE_FEATURES': '',
                'IMAGE_FSTYPES': 'ext4     ', 'DISTRO_FEATURES': 'pam systemd',
                'IMAGE_CLASSES': 'image_types dd-unkernel-image',
                'IMAGE_INSTALL': 'base-files dd-unkernel-runtime',
                'MACHINE_ESSENTIAL_EXTRA_RDEPENDS': ' dd-unkernel-runtime'}

    def test_virtual(self):
        guard.check_virtual(self.virtual())

    def test_each_required_setting(self):
        for key in self.virtual():
            with self.subTest(key=key):
                values = self.virtual()
                del values[key]
                with self.assertRaises(ValueError):
                    guard.check_virtual(values)

    def test_late_wic_is_rejected(self):
        values = self.virtual()
        values['IMAGE_FSTYPES'] += ' wic wic.gz wic.bmap'
        with self.assertRaises(ValueError):
            guard.check_virtual(values)

    def test_parser_never_evaluates_shell(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'environment'
            source.write_text('# metadata\nLMP_USER="$(false)"\nSERIAL_CONSOLES=""\n'
                              'PREFERRED_PROVIDER_virtual/kernel="linux-dummy"\n')
            values = guard.load_environment(source)
            self.assertEqual(values['LMP_USER'], '$(false)')
            self.assertEqual(values['SERIAL_CONSOLES'], '')
            self.assertEqual(values['PREFERRED_PROVIDER_virtual/kernel'], 'linux-dummy')
            source.write_text('MACHINE="a"\nMACHINE="b"\n')
            with self.assertRaises(ValueError):
                guard.load_environment(source)

    def test_parser_reads_exported_compiler_flags_as_data(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'environment'
            flags = '-O2 --param=ggc-min-expand=10 --param=ggc-min-heapsize=32768'
            source.write_text(f'export CXXFLAGS="{flags}"\nPN="clang-native"\n'
                              'export CFLAGS="$(false)"\n')
            values = guard.load_environment(source)
            self.assertEqual(values['CXXFLAGS'], flags)
            self.assertEqual(values['PN'], 'clang-native')
            self.assertEqual(values['CFLAGS'], '$(false)')

    def test_parser_rejects_mixed_exported_duplicate_assignments(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'environment'
            for first, second in [('export ', ''), ('', 'export '),
                                  ('export ', 'export ')]:
                with self.subTest(first=first, second=second):
                    source.write_text(f'{first}CXXFLAGS="-O2"\n'
                                      f'{second}CXXFLAGS="-O0"\n')
                    with self.assertRaisesRegex(ValueError, 'Duplicate'):
                        guard.load_environment(source)

    def test_regression(self):
        original = {'MACHINE': 'imx8mm-jaguar-dt510', 'DISTRO': 'lmp-base',
                    'MACHINE_FEATURES_BACKFILL_CONSIDERED': '',
                    'MACHINE_FEATURES': '', 'SERIAL_CONSOLES': '', 'USE_VT': '0',
                    'PREFERRED_PROVIDER_virtual/kernel': 'linux-test',
                    'MACHINE_ESSENTIAL_EXTRA_RDEPENDS': '',
                    'IMAGE_FSTYPES': 'wic wic.gz wic.bmap', 'IMAGE_CLASSES': 'image_types',
                    'IMAGE_INSTALL': 'packagegroup-core-boot', 'DISTRO_FEATURES': 'pam systemd',
                    'VIRTUAL-RUNTIME_init_manager': 'systemd', 'LMP_USER': 'fio'}
        guard.check_regression(original.copy(), original)
        for key in guard.REGRESSION_KEYS:
            with self.subTest(key=key):
                changed = original.copy()
                changed[key] = 'changed'
                with self.assertRaises(ValueError):
                    guard.check_regression(changed, original)

    def test_equal_but_leaked_configuration_is_rejected(self):
        values = {'MACHINE': 'imx8mm-jaguar-dt510', 'DISTRO': 'lmp-base',
                  'MACHINE_FEATURES_BACKFILL_CONSIDERED': '',
                  'MACHINE_FEATURES': '', 'SERIAL_CONSOLES': '', 'USE_VT': '0',
                  'PREFERRED_PROVIDER_virtual/kernel': 'linux-test',
                  'MACHINE_ESSENTIAL_EXTRA_RDEPENDS': '',
                  'IMAGE_FSTYPES': 'wic wic.gz wic.bmap', 'IMAGE_CLASSES': 'image_types',
                  'IMAGE_INSTALL': 'dd-unkernel-runtime', 'DISTRO_FEATURES': 'pam systemd',
                  'VIRTUAL-RUNTIME_init_manager': 'systemd', 'LMP_USER': 'fio'}
        with self.assertRaisesRegex(ValueError, 'Virtual-machine setting leaked into IMAGE_INSTALL'):
            guard.check_regression(values, values.copy())

    def test_equal_incomplete_dumps_are_not_regression_evidence(self):
        values = {'MACHINE': 'imx8mm-jaguar-dt510', 'DISTRO': 'lmp-base'}
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            guard.check_regression(values, values.copy())

    def test_cli_rejects_same_file_and_hardlink_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'environment'
            source.write_text('fixture, not an actual environment')
            linked = Path(directory) / 'linked'
            os.link(source, linked)
            for baseline in (source, linked):
                result = subprocess.run([sys.executable, str(Path(__file__).with_name('check-config.py')),
                    str(source), '--baseline', str(baseline)], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('distinct files', result.stderr)

    def test_cli_rejects_distinct_captures_of_the_same_source(self):
        import hashlib
        import json
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first, second = root / 'first.env', root / 'second.env'
            for file in (first, second):
                file.write_text('fixture, not an actual environment')
            identity = {'sourceCommit': 'a' * 40, 'sourceTree': 'b' * 40,
                        'clean': True, 'environmentSha256': hashlib.sha256(first.read_bytes()).hexdigest()}
            baseline, candidate = root / 'baseline.json', root / 'candidate.json'
            baseline.write_text(json.dumps(identity))
            for update in ({}, {'sourceCommit': 'c' * 40}, {'sourceTree': 'd' * 40}):
                candidate.write_text(json.dumps({**identity, **update}))
                result = subprocess.run([sys.executable, str(Path(__file__).with_name('check-config.py')),
                    str(second), '--baseline', str(first), '--source-identity', str(candidate),
                    '--baseline-source-identity', str(baseline)], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('distinct source commits and trees', result.stderr)

    def test_source_identity_must_bind_the_capture_and_be_clean(self):
        import hashlib
        import json
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env, source = root / 'env', root / 'source.json'
            env.write_text('synthetic capture')
            identity = {'sourceCommit': 'a' * 40, 'sourceTree': 'b' * 40,
                        'clean': True, 'environmentSha256': hashlib.sha256(env.read_bytes()).hexdigest()}
            source.write_text(json.dumps(identity))
            self.assertEqual(guard.bound_identity(source, env), identity)
            for change in ({'clean': False}, {'environmentSha256': '0' * 64}, {'sourceCommit': '0' * 40}):
                source.write_text(json.dumps({**identity, **change}))
                with self.assertRaises(ValueError):
                    guard.bound_identity(source, env)
            with self.assertRaises(ValueError):
                guard.bound_identity(None, env)

    def test_security_and_tune_changes_are_not_ignored_in_regression(self):
        complete = dict.fromkeys(guard.REGRESSION_KEYS, '')
        complete.update({'MACHINE': 'imx93-jaguar-eink', 'DISTRO': 'lmp-base',
                         'IMAGE_FSTYPES': 'wic', 'IMAGE_CLASSES': 'image_types',
                         'IMAGE_INSTALL': 'packagegroup-core-boot', 'DISTRO_FEATURES': 'pam systemd',
                         'VIRTUAL-RUNTIME_init_manager': 'systemd', 'LMP_USER': 'fio'})
        for key in guard.REGRESSION_OPTIONAL_KEYS:
            value = '0' if key == 'DD_UNKERNEL_USERSPACE_TEST' else (
                '' if key == 'DD_UNKERNEL_USERSPACE_PACKAGES' else 'fixture-value')
            original = complete | {key: value}
            guard.check_regression(original.copy(), original)
            with self.subTest(key=key), self.assertRaises(ValueError):
                guard.check_regression(original | {key: 'changed'}, original)
            with self.subTest(key=key, missing=True), self.assertRaises(ValueError):
                guard.check_regression(complete, original)
        for key in ('DD_UNKERNEL_USERSPACE_TEST', 'DD_UNKERNEL_USERSPACE_PACKAGES'):
            contaminated = complete | {key: '1'}
            with self.subTest(key=key, contaminated=True), self.assertRaises(ValueError):
                guard.check_regression(contaminated, contaminated.copy())
        for key in guard.REGRESSION_SIGNING_PATHS:
            original = complete | {'TOPDIR': '/baseline', key: '/baseline/conf/factory-keys/input'}
            candidate = complete | {'TOPDIR': '/candidate', key: '/candidate/conf/factory-keys/input'}
            guard.check_regression(candidate, original)
            for value in ('/candidate/conf/other/input', '/external/input', ''):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    guard.check_regression(candidate | {key: value}, original)
            with self.subTest(key=key, missing=True), self.assertRaises(ValueError):
                guard.check_regression(complete, original)

    def test_equal_dumps_missing_any_required_key_are_rejected(self):
        complete = dict.fromkeys(guard.REGRESSION_KEYS, '')
        complete.update({'MACHINE': 'imx8mm-jaguar-dt510', 'DISTRO': 'lmp-base',
                         'IMAGE_FSTYPES': 'wic', 'IMAGE_CLASSES': 'image_types',
                         'IMAGE_INSTALL': 'packagegroup-core-boot',
                         'DISTRO_FEATURES': 'pam systemd',
                         'VIRTUAL-RUNTIME_init_manager': 'systemd', 'LMP_USER': 'fio'})
        guard.check_regression(complete, complete.copy())
        for key in (key for key in guard.REGRESSION_KEYS if key != 'USE_VT'):
            with self.subTest(key=key):
                sparse = complete.copy()
                del sparse[key]
                with self.assertRaises(ValueError):
                    guard.check_regression(sparse, sparse.copy())
        unset_vt = complete.copy()
        del unset_vt['USE_VT']
        guard.check_regression(unset_vt, unset_vt.copy())
        with self.assertRaisesRegex(ValueError, 'Existing-machine regression: USE_VT'):
            guard.check_regression(unset_vt, complete)


if __name__ == '__main__':
    unittest.main()
