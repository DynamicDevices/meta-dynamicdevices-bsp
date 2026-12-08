"""Check Screen USB/IP selection and run the actual final-config build gate."""

from pathlib import Path
import importlib.util
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
RECIPE = ROOT / "recipes-kernel/linux/linux-lmp-fslc-imx_%.bbappend"
FRAGMENT = ROOT / "recipes-kernel/linux/linux-lmp-fslc-imx/imx8mm-jaguar-screen/usbip-audio.cfg"
SYMBOLS = ("CONFIG_USBIP_CORE", "CONFIG_USBIP_VHCI_HCD", "CONFIG_SND_USB_AUDIO")


class ScreenUsbipKernelTests(unittest.TestCase):
    def gate(self, config):
        body = re.search(
            r"do_compile:prepend:imx8mm-jaguar-screen\(\) \{\n(.*?)^\}",
            RECIPE.read_text(), re.M | re.S,
        )[1]
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, ".config").write_text(config)
            return subprocess.run(
                ["sh", "-eu", "-c", 'bbfatal() { echo "$*" >&2; exit 1; }\n'
                 + body.replace("${B}", directory)],
                capture_output=True, text=True, timeout=5,
            )

    def test_fragment_passes_gate(self):
        self.assertEqual(self.gate(FRAGMENT.read_text()).returncode, 0)

    def test_missing_disabled_or_modular_driver_fails(self):
        for symbol in SYMBOLS:
            for value in ("", f"# {symbol} is not set", f"{symbol}=m"):
                with self.subTest(symbol=symbol, value=value):
                    config = FRAGMENT.read_text().replace(f"{symbol}=y", value)
                    result = self.gate(config)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(f"requires {symbol}=y", result.stderr)

    def test_empty_config_fails(self):
        self.assertNotEqual(self.gate("").returncode, 0)

    def test_machine_scope_is_not_conditional_on_development_mode(self):
        assignment = next(line for line in RECIPE.read_text().splitlines()
                          if "file://imx8mm-jaguar-screen/usbip-audio.cfg" in line)
        self.assertEqual(assignment,
                         'SRC_URI:append:imx8mm-jaguar-screen = " file://imx8mm-jaguar-screen/usbip-audio.cfg"')
        self.assertNotIn("DEV_MODE", assignment)

    def test_does_not_enable_export_drivers_or_debug(self):
        enabled = set(re.findall(r"^(CONFIG_\w+)=[ym]$", FRAGMENT.read_text(), re.M))
        self.assertFalse(enabled & {"CONFIG_USBIP_HOST", "CONFIG_USBIP_VUDC", "CONFIG_USBIP_DEBUG"})

    @unittest.skipUnless(importlib.util.find_spec("bb"), "requires bitbake/lib on PYTHONPATH")
    def test_bitbake_keeps_existing_fragments_and_compile_guards(self):
        import bb.data
        import bb.parse

        source = RECIPE.read_text()
        assignments = re.findall(
            r'^SRC_URI:append:imx8mm-jaguar-screen[^=\n]* = "(?:[^"\n]|\\\n)*"$',
            source, re.M,
        )
        guards = re.findall(
            r'^do_compile:prepend:imx8mm-jaguar-screen[^\n]*\(\) \{\n.*?^\}',
            source, re.M | re.S,
        )
        self.assertEqual(len(assignments), 3)
        self.assertEqual(len(guards), 2)
        with tempfile.TemporaryDirectory() as directory:
            metadata = Path(directory, "screen-usbip.inc")
            metadata.write_text("\n".join(assignments + guards) + "\n")
            for overrides in ("imx8mm-jaguar-screen", "imx8mm-jaguar-screen:dd-graphics-etnaviv"):
                with self.subTest(overrides=overrides):
                    data = bb.data.init()
                    data.setVar("TOPDIR", directory)
                    data.setVar("BBPATH", directory)
                    data.setVar("OVERRIDES", overrides)
                    data.setVar("do_compile", "true\n")
                    data = bb.parse.handle(str(metadata), data, include=True)
                    uris = data.getVar("SRC_URI").split()
                    self.assertIn("file://imx8mm-jaguar-screen/usbip-audio.cfg", uris)
                    self.assertIn("file://i2c-dev-interface.cfg", uris)
                    self.assertIn("CONFIG_USBIP_VHCI_HCD", data.getVar("do_compile"))
                    if "dd-graphics-etnaviv" in overrides:
                        self.assertIn("CONFIG_DRM_ETNAVIV", data.getVar("do_compile"))


if __name__ == "__main__":
    unittest.main()
