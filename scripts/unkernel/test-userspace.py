#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source-contract tests only; not BitBake, image or runtime acceptance.

Assisted-by: Briar.
"""
from pathlib import Path
import re
import tempfile
import unittest
from types import SimpleNamespace
import importlib.util

ROOT = Path(__file__).resolve().parents[2]
CLASS = ROOT / 'classes/dd-unkernel-userspace.bbclass'


class SkipRecipe(Exception):
    pass


class Data:
    def __init__(self, **values):
        self.values = values

    def getVar(self, name):
        return self.values.get(name)


def block(name):
    source = CLASS.read_text()
    prefix = 'python ' + name if name else 'python'
    found = re.search('^' + re.escape(prefix) + r' \(\) \{\n(.*?)^\}',
                      source, re.M | re.S)
    if not found:
        raise AssertionError('Missing Python metadata block: ' + name)
    namespace = {}
    exec('def run(d, bb):\n' + found.group(1), namespace)
    return namespace['run']


class UserspaceTests(unittest.TestCase):
    def test_dt510_selects_scarthgap_gstreamer_tools_in_main_package(self):
        import yaml
        profile = yaml.safe_load((ROOT / 'kas/unkernel-tests/imx8mm-jaguar-dt510.yml').read_text())
        config = profile['local_conf_header']['dd-unkernel-userspace-test']
        packages = re.search(r'^DD_UNKERNEL_USERSPACE_PACKAGES = "([^"]+)"$', config, re.M).group(1).split()
        self.assertEqual(set(packages), {'gstreamer1.0', 'gstreamer1.0-plugins-base-videotestsrc',
                                        'gstreamer1.0-plugins-base-videoconvertscale'})
        self.assertIn('PACKAGECONFIG:append:pn-gstreamer1.0 = " tools"', config)

    def test_ci_declares_parser_dependency_and_covers_all_profile_inputs(self):
        import yaml
        workflow = yaml.load((ROOT / '.github/workflows/yocto-lens.yml').read_text(), Loader=yaml.BaseLoader)
        paths = workflow['on']['push']['paths']
        for path in ('kas/unkernel-tests/**', 'docs/unkernel-userspace.md', 'scripts/unkernel/**'):
            self.assertIn(path, paths)
        step = next(s for s in workflow['jobs']['yocto-lens']['steps']
                    if s.get('name') == 'Test unkernel tools without SDK or Yocto execution')
        self.assertIn('python3 -m venv', step['run'])
        self.assertIn('--require-hashes', step['run'])
        self.assertIn('--only-binary=:all:', step['run'])
        self.assertIn('scripts/unkernel/ci-requirements.txt', step['run'])
        requirements = (ROOT / 'scripts/unkernel/ci-requirements.txt').read_text()
        self.assertIn('PyYAML==6.0.3', requirements)
        self.assertEqual(len(re.findall(r'--hash=sha256:[a-f0-9]{64}', requirements)), 4)

    def test_resolved_profile_contract_and_negative_cases(self):
        spec = importlib.util.spec_from_file_location('userspace_guard',
                    ROOT / 'scripts/unkernel/check-userspace-config.py')
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        values = dict(MACHINE='imx93-jaguar-eink', DISTRO='lmp-base',
            TARGET_ARCH='aarch64', PN='dd-unkernel-userspace-image',
            DD_UNKERNEL_USERSPACE_TEST='1', LMP_USER='fio',
            IMAGE_FSTYPES='ext4', DISTRO_FEATURES='pam systemd',
            IMAGE_INSTALL='busybox dd-unkernel-runtime',
            ROOTFS_POSTPROCESS_COMMAND='dd_unkernel_test_identity;',
            DD_UNKERNEL_USERSPACE_PACKAGES='')
        values['VIRTUAL-RUNTIME_init_manager'] = 'systemd'
        values['PREFERRED_PROVIDER_virtual/kernel'] = 'linux-imx'
        self.assertEqual(guard.check(values, 'imx93-jaguar-eink')['machine'], values['MACHINE'])
        for key in values:
            if key == 'DD_UNKERNEL_USERSPACE_PACKAGES':
                continue
            changed = values.copy()
            changed[key] = ''
            with self.subTest(key=key), self.assertRaises(ValueError):
                guard.check(changed, 'imx93-jaguar-eink')
        for changes in ({'PREFERRED_PROVIDER_virtual/kernel': 'linux-dummy'},
                        {'IMAGE_FSTYPES': 'ext4 wic'},
                        {'DD_UNKERNEL_USERSPACE_PACKAGES': 'missing-package'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                guard.check(values | changes, 'imx93-jaguar-eink')

    def test_kernel_packaging_toolchain_contract(self):
        spec = importlib.util.spec_from_file_location('kernel_guard',
                    ROOT / 'scripts/unkernel/check-userspace-config.py')
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        for machine in guard.PROFILES:
            values = dict(MACHINE=machine, DISTRO='lmp-base', TARGET_ARCH='aarch64',
                PN='linux-lmp-fslc-imx', DD_UNKERNEL_USERSPACE_TEST='1', TOOLCHAIN='clang',
                READELF='aarch64-lmp-linux-llvm-readelf', DEPENDS='clang-cross-aarch64')
            self.assertEqual(guard.check_kernel(values, machine)['machine'], machine)
            for key in values:
                with self.subTest(machine=machine, missing=key), self.assertRaises(ValueError):
                    guard.check_kernel(values | {key: ''}, machine)
            for changes in ({'DEPENDS': 'clang-cross-arm'}, {'READELF': 'readelf'},
                            {'PN': 'linux-dummy'}, {'TOOLCHAIN': 'gcc'}):
                with self.subTest(machine=machine, changes=changes), self.assertRaises(ValueError):
                    guard.check_kernel(values | changes, machine)

    def guard(self, **changes):
        values = dict(DD_UNKERNEL_USERSPACE_TEST='1', DISTRO='lmp-base',
                      TARGET_ARCH='aarch64')
        values.update(changes)
        return block('')(Data(**values), SimpleNamespace(parse=SimpleNamespace(SkipRecipe=SkipRecipe)))

    def test_explicit_aarch64_profile(self):
        self.guard()

    def test_no_implicit_enablement(self):
        for value in (None, '', '0', 'true'):
            with self.subTest(value=value), self.assertRaises(SkipRecipe):
                self.guard(DD_UNKERNEL_USERSPACE_TEST=value)

    def test_factory_distro_is_not_relabelled(self):
        with self.assertRaises(SkipRecipe):
            self.guard(DISTRO='lmp')

    def test_other_architectures_are_not_claimed(self):
        for arch in ('arm', 'x86_64', None):
            with self.subTest(arch=arch), self.assertRaises(SkipRecipe):
                self.guard(TARGET_ARCH=arch)

    def test_image_does_not_override_board_security_or_kernel(self):
        source = CLASS.read_text()
        assignments = re.findall(r'^([A-Za-z0-9_:/.+-]+)\s*(?:\?=|=|\+=)', source, re.M)
        for key in assignments:
            self.assertFalse(key.startswith(('MACHINE_', 'PREFERRED_PROVIDER_',
                                             'KERNEL_', 'DISTRO_FEATURES', 'SKIP_RECIPE')))
        recipe = (ROOT / 'recipes-core/images/dd-unkernel-userspace-image.bb').read_text()
        self.assertIn('inherit core-image dd-unkernel-userspace', recipe)
        self.assertNotRegex(recipe, re.compile(r'^\s*(?:require|inherit).*core-image-minimal', re.M))

    def test_identity_records_real_machine_and_limits(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / 'usr/lib').mkdir(parents=True)
            values = dict(IMAGE_ROOTFS=directory, MACHINE='imx93-jaguar-eink',
                          TARGET_ARCH='aarch64', DISTRO='lmp-base',
                          DD_UNKERNEL_USERSPACE_PACKAGES='one two')
            block('dd_unkernel_test_identity')(Data(**values), None)
            receipt = json.loads((Path(directory) / 'usr/lib/dd-unkernel-test.json').read_text())
            self.assertEqual(receipt['machine'], 'imx93-jaguar-eink')
            self.assertEqual(receipt['additionalPackages'], ['one', 'two'])
            self.assertIs(receipt['hardwareAcceptance'], False)
            self.assertIs(receipt['factoryOtaAcceptance'], False)

    def test_profiles_keep_real_machine_and_explicit_test_target(self):
        for machine in ('imx8mm-jaguar-dt510', 'imx93-jaguar-eink'):
            with self.subTest(machine=machine):
                source = (ROOT / f'kas/unkernel-tests/{machine}.yml').read_text()
                self.assertIn(f'machine: {machine}\n', source)
                self.assertIn('target: dd-unkernel-userspace-image\n', source)
                self.assertIn('DD_UNKERNEL_USERSPACE_TEST = "1"', source)
                import yaml
                profile = yaml.safe_load(source)
                self.assertEqual(profile['header']['includes'], ['kas/arm64-unkernel-base.yml'])
                self.assertTrue((ROOT / profile['header']['includes'][0]).is_file())
                self.assertIn('DEPENDS:append:pn-linux-lmp-fslc-imx = " clang-cross-${TARGET_ARCH}"',
                              profile['local_conf_header']['dd-unkernel-userspace-test'])
                self.assertTrue((ROOT / f'conf/machine/{machine}.conf').is_file())


if __name__ == '__main__':
    unittest.main()
