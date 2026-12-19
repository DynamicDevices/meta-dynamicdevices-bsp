#!/usr/bin/env python3
"""Native tests for DT510-family boot/image helpers; never executes BitBake."""
import importlib.util
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import textwrap
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
PARENT = "imx8mm-jaguar-dt510"
V2 = PARENT + "-v2"
BOOT = ROOT / "recipes-bsp/u-boot"
OSTREE = BOOT / "u-boot-ostree-scr-fit.bbappend"
FIRMWARE = ROOT / "recipes-bsp/lmp-boot-firmware/lmp-boot-firmware.bbappend"
IMAGE = ROOT / "recipes-samples/images/lmp-factory-image.bbappend"


class Metadata:
    def __init__(self, machine, work, display=True):
        self.values = {
            "MACHINE": machine,
            "WORKDIR": str(work),
            "MACHINEOVERRIDES": ":".join(dict.fromkeys(("imx8mm", PARENT, machine))),
            "MACHINE_FEATURES": "hdmi-boot-splash" if display else "",
            "DISTRO_FEATURES": "display-boot-splash" if display else "",
            "DT510_DTB_NAME": V2 + ".dtb" if machine == V2 else None,
        }

    def getVar(self, name):
        return self.values.get(name)


def contains(name, item, yes, no, d):
    return yes if item in (d.getVar(name) or "").split() else no


def fatal(message):
    raise AssertionError(message)


BB = SimpleNamespace(utils=SimpleNamespace(contains=contains), fatal=fatal)


def recipe_function(recipe, name, d):
    text = recipe.read_text()
    body = re.search(r"^python " + re.escape(name) + r"\(\) \{\n(.*?)^\}",
                     text, re.M | re.S).group(1)
    exec(compile(textwrap.dedent(body), str(recipe), "exec"), {"d": d, "bb": BB})


def shell_function(recipe, name, values):
    body = re.search(r"^" + re.escape(name) + r"\(\)\s*\{\n(.*?)^\}",
                     recipe.read_text(), re.M | re.S).group(1)
    for key, value in values.items():
        body = body.replace("${" + key + "}", str(value))
    subprocess.run(["sh", "-eu", "-c", body], check=True, capture_output=True)


class IntegrationTest(unittest.TestCase):
    def production_function(self, name):
        script = ROOT / "recipes-bsp/board-scripts/board-scripts" / PARENT / "production-test.sh"
        body = re.search(r"^" + re.escape(name) + r"\(\) \{\n(.*?)^\}",
                         script.read_text(), re.M | re.S)
        self.assertIsNotNone(body, name)
        return name + "() {\n" + body.group(1) + "\n}\n"

    def test_production_component_labels_follow_exact_board_compatible(self):
        function = self.production_function("set_board_component_labels")
        cases = (
            (b"fsl," + PARENT.encode() + b"\0fsl,imx8mm\0", "TAA5412|MAYA-W2/IW612"),
            (b"fsl," + V2.encode() + b"\0fsl," + PARENT.encode() + b"\0", "TAC5212|MAYA-W266/IW611"),
            (b"fsl," + PARENT.encode() + b"\0fsl," + V2.encode() + b"\0", "TAC5212|MAYA-W266/IW611"),
            (b"fsl," + V2.encode() + b"0\0", "TAA5412|MAYA-W2/IW612"),
            (b"", "TAA5412|MAYA-W2/IW612"),
            (None, "TAA5412|MAYA-W2/IW612"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            compatible = Path(tmp) / "compatible"
            for content, expected in cases:
                with self.subTest(content=content):
                    if content is None:
                        compatible.unlink()
                    else:
                        compatible.write_bytes(content)
                    result = subprocess.run(["bash", "-euo", "pipefail", "-c", function +
                        'set_board_component_labels "$1"\n'
                        'printf "%s|%s" "$DRIVER_MIC_CODEC" "$RADIO_MODULE"',
                        "fixture", str(compatible)], check=True, capture_output=True, text=True)
                    self.assertEqual(result.stdout, expected)

    def test_production_failures_name_selected_components_without_device_access(self):
        # Execute only extracted functions, with every hardware-facing command
        # stubbed. Never source the complete manufacturing/provisioning script.
        stubs = """
step_optional() { return 0; }
read() { return 0; }
arecord() { :; }
capture_has_signal() { return 1; }
hciconfig() { return 1; }
bluetoothctl() { return 1; }
fail() { printf '%s\\n' "$*"; exit 1; }
"""
        for codec, radio in (("TAA5412", "MAYA-W2/IW612"), ("TAC5212", "MAYA-W266/IW611")):
            for function, expected in (("driver_mic_test", codec), ("test_ble", radio)):
                with self.subTest(codec=codec, function=function):
                    command = stubs + self.production_function(function) + function
                    result = subprocess.run(["bash", "-euo", "pipefail", "-c", command],
                        env={"PATH": "/usr/bin:/bin", "DRIVER_MIC_CODEC": codec, "RADIO_MODULE": radio},
                        capture_output=True, text=True)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertIn(expected, result.stdout)

    def test_registration_installs_inherited_dt510_script(self):
        recipe = ROOT / "recipes-support/lmp-device-auto-register/lmp-device-auto-register.bbappend"
        text = recipe.read_text()
        variant = re.search(r'^LMP_REGISTER_SCRIPT_MACHINE:' + PARENT + r' = "([^"]+)"',
                            text, re.M).group(1)
        self.assertIn('LMP_REGISTER_SCRIPT_MACHINE ?= "${MACHINE}"', text)
        self.assertIn('file://' + variant + '/lmp-device-auto-register', text)
        for machine in (PARENT, V2):
            with self.subTest(machine=machine), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                (work / variant).mkdir()
                source = work / variant / "lmp-device-auto-register"
                source.write_text("# controlled registration fixture; never executed\n")
                image = work / "image"
                shell_function(recipe, "do_install:append", {
                    "WORKDIR": work, "MACHINE": machine, "LMP_REGISTER_SCRIPT_MACHINE": variant,
                    "D": image, "bindir": "/usr/bin"})
                self.assertEqual((image / "usr/bin/lmp-device-auto-register").read_bytes(),
                                 source.read_bytes())

    def test_mcuboot_variant_and_script_package_arch(self):
        variables = (ROOT / "conf/machine/include/mcuboot-pmu-vars.inc").read_text()
        variant = re.search(r'^MCU_PMU_VARIANT:' + PARENT + r' = "([^"]+)"',
                            variables, re.M).group(1)
        recipe = (ROOT / "recipes-bsp/mcuboot/mcuboot_git.bb").read_text()
        for machine in (PARENT, V2):
            self.assertIn(PARENT, Metadata(machine, ".").getVar("MACHINEOVERRIDES").split(":"))
            config = variant + ".mcuboot.kconfig"
            self.assertIn("file://" + config, recipe)
            self.assertTrue((ROOT / "recipes-bsp/mcuboot/files" / config).is_file())
            self.assertEqual("mcuboot-" + variant + ".bin", "mcuboot-" + PARENT + ".bin")
        board_scripts = (ROOT / "recipes-bsp/board-scripts/board-scripts_1.0.bb").read_text()
        self.assertIn('PACKAGE_ARCH:' + V2 + ' = "${MACHINE_ARCH}"', board_scripts)

    def test_v2_omits_prototype_mic_init_but_keeps_speakers(self):
        recipe = ROOT / "recipes-bsp/dt510-audio-init/dt510-audio-init_1.0.bb"
        source = ROOT / "recipes-bsp/alsa-state/alsa-state" / PARENT
        text = recipe.read_text()
        self.assertIn('PACKAGE_ARCH:' + V2 + ' = "${MACHINE_ARCH}"', text)
        self.assertIn('SYSTEMD_SERVICE:${PN}:remove:' + V2 + ' = "taa5412-init.service"', text)
        for machine in (PARENT, V2):
            with self.subTest(machine=machine), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                values = {"D": work, "bindir": "/usr/bin", "systemd_unitdir": "/lib/systemd",
                          "WORKDIR": source}
                shell_function(recipe, "do_install", values)
                if machine == V2:
                    shell_function(recipe, "do_install:append:" + V2, values)
                for name in ("dt510-ensure-asound-conf", "tas6424-init", "tas2563-init"):
                    self.assertTrue((work / "usr/bin" / name).is_file())
                    self.assertTrue((work / "lib/systemd/system" / (name + ".service")).is_file())
                for path in (work / "usr/bin/taa5412-init", work / "lib/systemd/system/taa5412-init.service"):
                    self.assertEqual(path.exists(), machine == PARENT)

    def test_fallback_builds_only_selected_dtb_and_keeps_parent_include(self):
        recipe = ROOT / "recipes-kernel/linux/linux-lmp-fslc-imx_%.bbappend"
        for machine in (PARENT, V2):
            with self.subTest(machine=machine), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                source = work / "kernel"
                target = source / "arch/arm64/boot/dts"
                target.mkdir(parents=True)
                (target / "Makefile").touch()
                for name in (PARENT, V2):
                    (work / (name + ".dts")).write_text("/* controlled source fixture */\n")
                values = {"WORKDIR": work, "S": source, "MACHINE": machine}
                shell_function(recipe, "do_configure:append:" + PARENT, values)
                if machine == V2:
                    shell_function(recipe, "do_configure:append:" + V2, values)
                self.assertEqual((target / "Makefile").read_text().splitlines(),
                                 ["dtb-y += " + machine + ".dtb"])
                self.assertTrue((target / (PARENT + ".dts")).is_file())

    def test_generated_boot_policy_for_both_machines(self):
        for machine in (PARENT, V2):
            for enabled in (False, True):
                with self.subTest(machine=machine, display=enabled), tempfile.TemporaryDirectory() as tmp:
                    work = Path(tmp)
                    source = BOOT / "u-boot-ostree-scr-fit" / PARENT
                    for name in ("boot.cmd", "hdmi-splash.cmd"):
                        shutil.copyfile(source / name, work / name)
                    shutil.copyfile(BOOT / "u-boot-ostree-scr-fit/display-bootargs.cmd",
                                    work / "display-bootargs.cmd")
                    (work / "boot-header.cmd.in").write_text("# unchanged header\n")
                    footer = "before\nrun bootcmd_rollback\nafter\n"
                    (work / "boot-footer.cmd.in").write_text(footer)
                    d = Metadata(machine, work, enabled)
                    recipe_function(OSTREE, "do_unpack:append", d)
                    recipe_function(OSTREE, "do_unpack:append:" + PARENT, d)
                    script = (work / "boot.cmd").read_text()
                    self.assertIn("setenv fdt_file_final " + machine + ".dtb", script)
                    self.assertIn('echo "Using ' + machine + '.dtb"', script)
                    self.assertNotIn("@@DT510_HDMI_SPLASH@@", script)
                    result = (work / "boot-footer.cmd.in").read_text()
                    if enabled:
                        self.assertIn("video=HDMI-A-1:1280x720@60e", result)
                    else:
                        self.assertEqual(result, footer)
                        self.assertEqual((work / "boot-header.cmd.in").read_text(),
                                         "# unchanged header\n")

    def test_v2_uboot_linux_fdt_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name in ("custom-dtb.cfg", "01-customise-dtb.patch"):
                shutil.copyfile(BOOT / "u-boot-fio" / PARENT / name, work / name)
            recipe_function(BOOT / "u-boot-fio_%.bbappend", "do_unpack:append:" + V2,
                            Metadata(V2, work))
            for name in ("custom-dtb.cfg", "01-customise-dtb.patch"):
                text = (work / name).read_text()
                self.assertIn(V2 + ".dtb", text)
                self.assertNotIn(PARENT + ".dtb", text)

    def test_boot_firmware_preparation_and_dependencies(self):
        for machine in (PARENT, V2):
            with self.subTest(machine=machine), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                (work / PARENT).mkdir()
                (work / PARENT / "zephyr.bin").write_bytes(b"controlled MCU fixture")
                d = Metadata(machine, work)
                recipe_function(FIRMWARE, "do_unpack:append", d)
                self.assertEqual((work / "zephyr.bin").read_bytes(), b"controlled MCU fixture")
                files = re.search(r'^LMP_BOOT_FIRMWARE_FILES:append:' + PARENT +
                                  r' = "(.*)"$', FIRMWARE.read_text(), re.M).group(1)
                files = re.sub(r"\$\{@(.*?)\}",
                               lambda m: str(eval(m.group(1), {"d": d, "bb": BB})), files)
                self.assertEqual(files.split(), ["zephyr.bin", "active-edge-splash-1280x720.bmp"])
                for recipe in (FIRMWARE, IMAGE):
                    expr = re.search(r'\[depends\] \+= "\$\{@(.*?)\}"',
                                     recipe.read_text()).group(1)
                    self.assertEqual(eval(expr, {"d": d, "bb": BB}),
                                     "dt510-hdmi-splash:do_deploy")
                    self.assertEqual(eval(expr, {"d": Metadata(machine, work, False), "bb": BB}), "")

    def test_compatibility_uses_inherited_override_tokens(self):
        # OE-Core base.bbclass at 87cadf62ba0d6b0fc3dc0151a5d320919b7eb1ab
        # matches COMPATIBLE_MACHINE against each MACHINEOVERRIDES token.
        for package in ("dt510-hdmi-test", "dt510-hdmi-splash"):
            recipe = ROOT / f"recipes-bsp/{package}/{package}_1.0.bb"
            pattern = re.search(r'^COMPATIBLE_MACHINE\s*=\s*"([^"]+)"',
                                recipe.read_text(), re.M).group(1)
            for machine in (PARENT, V2):
                overrides = Metadata(machine, ".").getVar("MACHINEOVERRIDES").split(":")
                self.assertTrue(any(re.match(pattern, token) for token in overrides))
            self.assertFalse(re.match(pattern, "imx8mm-jaguar-screen"))

    def test_v2_splash_matches_prototype_pixels(self):
        from PIL import Image
        script = ROOT / "recipes-graphics/aesl-display-splash/files/make-linux-splash.py"
        spec = importlib.util.spec_from_file_location("linux_splash", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        artwork = ROOT / "recipes-bsp/dt510-hdmi-splash/files/active-edge-splash-1920x1200.png"
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            results = []
            for machine in (PARENT, V2):
                desktop, framebuffer = work / (machine + ".png"), work / (machine + "-fb.png")
                module.render(machine, artwork, desktop, framebuffer)
                with Image.open(desktop) as image:
                    self.assertEqual(image.size, (1280, 720))
                    results.append(image.tobytes())
                self.assertEqual(desktop.read_bytes(), framebuffer.read_bytes())
            self.assertEqual(*results)


if __name__ == "__main__":
    unittest.main()
