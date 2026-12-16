"""Check both Screen DT build paths and optionally compile against kernel sources."""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    ROOT / "recipes-bsp/device-tree/lmp-device-tree/imx8mm-jaguar-screen.dts",
    ROOT / "recipes-kernel/linux/linux-lmp-fslc-imx/imx8mm-jaguar-screen.dts",
)
USB = "/soc@0/bus@32c00000/usb@32e40000"
TCPC = "/soc@0/bus@30800000/i2c@30a30000/tcpc@50"


class ScreenUsbHostTests(unittest.TestCase):
    def test_both_build_paths_match(self):
        # Other existing differences (such as panel orientation) are unrelated.
        blocks = [re.search(r"&usbotg1 \{.*?\n\};", p.read_text(), re.S)[0]
                  for p in SOURCES]
        self.assertEqual(blocks[0], blocks[1])

    def test_fixed_host_without_dual_role_graph(self):
        for source in SOURCES:
            with self.subTest(source=source):
                text = source.read_text()
                self.assertIn('dr_mode = "host";', text)
                self.assertIn('/delete-property/ usb-role-switch;', text)
                self.assertIn('/delete-node/ port;', text)
                self.assertIn('/delete-node/ tcpc@50;', text)

    @unittest.skipUnless(os.environ.get("SCREEN_KERNEL_SOURCE"),
                         "set SCREEN_KERNEL_SOURCE to compile complete device trees")
    def test_compiled_host_mode_and_removed_typec_links(self):
        kernel = Path(os.environ["SCREEN_KERNEL_SOURCE"])
        for source in SOURCES:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as directory:
                result = subprocess.run(
                    ["cpp", "-nostdinc", "-undef", "-D__DTS__",
                     "-x", "assembler-with-cpp", "-I", str(source.parent),
                     "-I", str(SOURCES[0].parent),
                     "-I", str(kernel / "arch/arm64/boot/dts"),
                     "-I", str(kernel / "include"), str(source)],
                    capture_output=True, check=True, timeout=30,
                )
                dtb = Path(directory) / "screen.dtb"
                compiled = subprocess.run(
                    ["dtc", "-I", "dts", "-O", "dtb", "-o", str(dtb)],
                    input=result.stdout, capture_output=True, timeout=30,
                )
                self.assertEqual(compiled.returncode, 0,
                                 compiled.stderr.decode(errors="replace"))
                for prop, expected in (("dr_mode", "host"), ("status", "okay")):
                    actual = subprocess.check_output(
                        ["fdtget", "-t", "s", str(dtb), USB, prop], text=True,
                        timeout=5,
                    ).strip()
                    self.assertEqual(actual, expected)
                for node, prop in ((USB, "usb-role-switch"),
                                   (USB + "/port", "phandle"),
                                   (TCPC, "compatible")):
                    result = subprocess.run(["fdtget", str(dtb), node, prop],
                                            capture_output=True, timeout=5)
                    self.assertNotEqual(result.returncode, 0)
                children = subprocess.check_output(
                    ["fdtget", "-l", str(dtb), USB], text=True, timeout=5,
                ).splitlines()
                self.assertNotIn("port", children)


if __name__ == "__main__":
    unittest.main()
