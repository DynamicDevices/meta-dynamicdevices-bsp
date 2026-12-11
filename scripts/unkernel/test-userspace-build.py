#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fake-kas wrapper tests, never real metadata/tasks. Assisted-by: Briar."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from test_source_identity import MOCK_GIT

SOURCE = Path(__file__).parent
spec = importlib.util.spec_from_file_location('test_signing_inputs', SOURCE / 'signing-inputs.py')
signing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(signing)
MOCK_KAS = '''import json, os, pathlib, sys
args = sys.argv[1:]
mask = os.umask(0); os.umask(mask)
assert mask == (0o077 if args == ['--version'] else 0o022)
with open(os.environ['MOCK_CALLS'], 'a') as log:
    log.write(json.dumps(args) + '\\n')
if args == ['--version']: print('kas fixture')
elif args[0] == 'shell':
    print(os.environ['MOCK_KERNEL_ENV'] if args[-1] == 'bitbake -e virtual/kernel' else os.environ['MOCK_ENV'])
elif args[0] == 'build':
    machine = pathlib.Path(args[1]).stem
    deploy = pathlib.Path(os.environ['KAS_BUILD_DIR']) / 'tmp/deploy/images' / machine
    deploy.mkdir(parents=True)
    stem = 'dd-unkernel-userspace-image-' + machine + '.rootfs'
    (deploy / (stem + '.ext4')).write_bytes(b'fake userspace image')
    if not os.environ.get('MOCK_NO_MANIFEST'):
        (deploy / (stem + '.manifest')).write_text('systemd fixture aarch64\\n')
else: sys.exit(2)
'''


class ProfileBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.root.chmod(0o700)
        self.checkout = self.root / 'checkout'
        scripts = self.checkout / 'scripts/unkernel'
        scripts.mkdir(parents=True)
        for name in ('build-userspace.sh', 'private-workspace.py', 'source_identity.py',
                     'check-config.py', 'check-userspace-config.py', 'dependency-identity.py',
                     'signing-inputs.py'):
            shutil.copyfile(SOURCE / name, scripts / name)
        self.runner = scripts / 'build-userspace.sh'
        self.machine = 'imx93-jaguar-eink'
        profile = self.checkout / f'kas/unkernel-tests/{self.machine}.yml'
        profile.parent.mkdir(parents=True)
        profile.write_text('fixture profile, not real metadata\n')
        (self.checkout / 'layers/fixture').mkdir(parents=True)
        (self.checkout / 'kas/arm64-unkernel-base.yml').write_text(
            'repos:\n  source:\n    path: .\n  fixture:\n    path: layers/fixture\n    commit: ' + 'a' * 40 + '\n')
        for name, code in [('kas', MOCK_KAS), ('mock-git', MOCK_GIT)]:
            executable = self.root / name
            executable.write_text(f'#!{sys.executable}\n' + code)
            executable.chmod(0o755)
        self.calls = self.root / 'calls'
        self.results = self.root / 'results'
        self.values = {'MACHINE': self.machine, 'DISTRO': 'lmp-base',
            'TARGET_ARCH': 'aarch64', 'PN': 'dd-unkernel-userspace-image',
            'DD_UNKERNEL_USERSPACE_TEST': '1', 'LMP_USER': 'fio',
            'VIRTUAL-RUNTIME_init_manager': 'systemd',
            'PREFERRED_PROVIDER_virtual/kernel': 'linux-imx',
            'IMAGE_FSTYPES': 'ext4', 'DISTRO_FEATURES': 'pam systemd',
            'IMAGE_INSTALL': 'busybox systemd dd-unkernel-runtime',
            'ROOTFS_POSTPROCESS_COMMAND': 'dd_unkernel_test_identity;',
            'DD_UNKERNEL_USERSPACE_PACKAGES': ''}
        self.kernel_values = {'MACHINE': self.machine, 'DISTRO': 'lmp-base',
            'TARGET_ARCH': 'aarch64', 'PN': 'linux-lmp-fslc-imx',
            'DD_UNKERNEL_USERSPACE_TEST': '1', 'TOOLCHAIN': 'clang',
            'READELF': 'aarch64-lmp-linux-llvm-readelf',
            'DEPENDS': 'virtual/aarch64-lmp-linux-gcc clang-cross-aarch64'}
        self.env = os.environ | {'PATH': str(self.root) + os.pathsep + os.environ['PATH'],
            'KAS_BUILD_DIR': str(self.root / f'unkernel-test-{self.machine}'),
            'KAS_WORK_DIR': str(self.checkout), 'KAS_REPO_REF_DIR': str(self.root / 'repo-cache'),
            'BRIAR_GIT': str(self.root / 'mock-git'),
            'UNKERNEL_PRIVATE_WORKSPACE': str(self.root), 'MOCK_CALLS': str(self.calls)}
        fixtures = Path(self.env['KAS_BUILD_DIR']) / 'conf/factory-keys'
        fixtures.mkdir(parents=True)
        self.fixture_descriptor = {'repository': 'fixture-not-a-real-repository',
            'revision': 'a' * 40, 'sourceTree': 'b' * 40,
            'files': {}}
        for variable, name in signing.SIGNING_FILES.items():
            target = fixtures / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b'public fake key for host tests only')
            self.values[variable] = str(target)
            self.fixture_descriptor['files'][name] = {'blob': 'c' * 40,
                'sha256': hashlib.sha256(target.read_bytes()).hexdigest()}
        self.values['UEFI_SIGN_KEYDIR'] = str(fixtures / 'uefi')
        (scripts / 'public-test-inputs.json').write_text(json.dumps(self.fixture_descriptor))

    def run_wrapper(self, mode='image', machine=None):
        env = self.env | {'MOCK_ENV': '\n'.join(f'{k}="{v}"' for k, v in self.values.items()),
            'MOCK_KERNEL_ENV': '\n'.join(f'{k}="{v}"' for k, v in self.kernel_values.items())}
        return subprocess.run(['sh', str(self.runner), mode, machine or self.machine, str(self.results)],
                              env=env, text=True, capture_output=True, umask=0)

    def test_image_receipt_and_private_outputs(self):
        result = self.run_wrapper()
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads((self.results / 'build.json').read_text())
        self.assertEqual(receipt['sourceCommit'], 'a' * 40)
        self.assertEqual(receipt['resolved']['machine'], self.machine)
        self.assertEqual(receipt['imageSha256'], hashlib.sha256(b'fake userspace image').hexdigest())
        self.assertTrue(receipt['packageManifests'])
        self.assertEqual(receipt['kernelToolchain']['requiredDependency'], 'clang-cross-aarch64')
        self.assertEqual(receipt['kernelToolchain']['environmentSha256'],
                         hashlib.sha256((self.results / 'kernel.env').read_bytes()).hexdigest())
        self.assertEqual(receipt['dependencies']['fixture']['sourceCommit'], 'a' * 40)
        self.assertEqual(self.results.stat().st_mode & 0o777, 0o700)
        for p in self.results.iterdir():
            self.assertEqual(p.stat().st_mode & 0o777, 0o600, str(p))

    def test_preflight_never_builds(self):
        result = self.run_wrapper('preflight')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('build', self.calls.read_text())
        self.assertFalse((self.results / 'build.json').exists())

    def test_missing_kernel_packaging_tool_dependency_never_builds(self):
        for index, value in enumerate(('virtual/aarch64-lmp-linux-gcc', 'clang-cross-arm',
                                       'clang-cross-aarch64-other')):
            with self.subTest(dependency=value):
                self.results = self.root / ('results-' + str(index))
                self.kernel_values['DEPENDS'] = value
                result = self.run_wrapper()
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.results / 'build.json').exists())
                self.assertNotIn('"build"', self.calls.read_text())
                self.assertIn('explicitly depend', result.stderr)

    def test_wrong_kernel_toolchain_never_builds(self):
        self.kernel_values['TOOLCHAIN'] = 'gcc'
        result = self.run_wrapper()
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('"build"', self.calls.read_text())

    def test_changed_public_fixture_never_reaches_build(self):
        (Path(self.env['KAS_BUILD_DIR']) / 'conf/factory-keys/spldev.key').write_text('changed')
        self.assertNotEqual(self.run_wrapper().returncode, 0)
        self.assertNotIn('build', self.calls.read_text())
        self.assertFalse((self.results / 'build.json').exists())

    def test_external_signing_input_never_reaches_build(self):
        self.values['OPTEE_TA_SIGN_KEY'] = '/external/not-authorised.key'
        self.assertNotEqual(self.run_wrapper().returncode, 0)
        self.assertNotIn('build', self.calls.read_text())

    def test_symlinked_public_fixture_never_reaches_build(self):
        target = Path(self.values['SIGNING_UBOOT_SPL_SIGN_KEY'])
        target.unlink()
        target.symlink_to(Path(self.values['SIGNING_UBOOT_SIGN_KEY']))
        self.assertNotEqual(self.run_wrapper().returncode, 0)
        self.assertNotIn('build', self.calls.read_text())

    def test_normal_and_other_profile_directories_refused_before_kas(self):
        for name in ('build', 'production', 'unkernel-test-imx8mm-jaguar-dt510'):
            with self.subTest(name=name):
                self.env['KAS_BUILD_DIR'] = str(self.root / name)
                self.assertNotEqual(self.run_wrapper().returncode, 0)
                self.assertFalse(self.calls.exists())

    def test_separate_kas_work_directory_refused_before_kas(self):
        other = self.root / 'other-checkout'
        other.mkdir()
        self.env['KAS_WORK_DIR'] = str(other)
        result = self.run_wrapper()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('bound source checkout', result.stderr)
        self.assertFalse(self.calls.exists())

    def test_unset_kas_work_directory_uses_bound_checkout(self):
        self.env.pop('KAS_WORK_DIR')
        result = self.run_wrapper('preflight')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unknown_profile_and_traversal_refused(self):
        for machine in ('arm64-unkernel', '../imx93-jaguar-eink', 'missing'):
            with self.subTest(machine=machine):
                self.assertNotEqual(self.run_wrapper(machine=machine).returncode, 0)
                self.assertFalse(self.calls.exists())

    def test_dirty_source_refused_before_kas(self):
        self.env['MOCK_GIT_DIRTY'] = ' M changed'
        self.assertNotEqual(self.run_wrapper().returncode, 0)
        self.assertFalse(self.calls.exists())

    def test_wrong_dependency_pin_never_reaches_build(self):
        manifest = self.checkout / 'kas/arm64-unkernel-base.yml'
        manifest.write_text(manifest.read_text().replace('a' * 40, 'c' * 40))
        result = self.run_wrapper()
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('build', self.calls.read_text())
        self.assertFalse((self.results / 'build.json').exists())

    def test_dependency_path_escape_never_reaches_build(self):
        manifest = self.checkout / 'kas/arm64-unkernel-base.yml'
        manifest.write_text(manifest.read_text().replace('layers/fixture', '../outside'))
        self.assertNotEqual(self.run_wrapper().returncode, 0)
        self.assertNotIn('build', self.calls.read_text())
        self.assertFalse((self.results / 'build.json').exists())

    def test_bad_metadata_never_reaches_build(self):
        self.values['MACHINE'] = 'arm64-unkernel'
        self.assertNotEqual(self.run_wrapper().returncode, 0)
        self.assertNotIn('build', self.calls.read_text())
        self.assertFalse((self.results / 'build.json').exists())

    def test_missing_package_manifest_never_creates_receipt(self):
        self.env['MOCK_NO_MANIFEST'] = '1'
        self.assertNotEqual(self.run_wrapper().returncode, 0)
        self.assertFalse((self.results / 'build.json').exists())

    def test_existing_results_are_not_overwritten(self):
        self.results.mkdir()
        marker = self.results / 'preserve'
        marker.write_text('old evidence')
        self.assertNotEqual(self.run_wrapper().returncode, 0)
        self.assertEqual(marker.read_text(), 'old evidence')
        self.assertFalse(self.calls.exists())

    def test_public_workspace_refused_before_kas(self):
        self.root.chmod(0o755)
        self.assertNotEqual(self.run_wrapper().returncode, 0)
        self.assertFalse(self.calls.exists())


if __name__ == '__main__':
    unittest.main()
