#!/usr/bin/env python3
"""Native DT510 v2 checks; never invokes BitBake or accesses a board.

The default DT test compiles the real v2 extension against a minimal base
fixture. Set DT510_KERNEL_SOURCE to a prepared kernel include tree to also
compile both complete board DTs. Neither check is a Yocto image build.
"""
import ctypes
import ctypes.util
import os
from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
NAME = "imx8mm-jaguar-dt510"
V2 = NAME + "-v2"
DT = ROOT / "recipes-bsp/device-tree/lmp-device-tree"
BASE_ALSA = ROOT / f"recipes-bsp/alsa-state/alsa-state/{NAME}/asound.conf"


def run(args, **kwargs):
    result = subprocess.run(args, capture_output=True, **kwargs)
    if result.returncode:
        raise AssertionError(f"{args[0]} failed: {result.stderr[:3000]!r}")
    return result.stdout


class V2ConfigurationTest(unittest.TestCase):
    def test_inheritance_and_feature_selection(self):
        machine = (ROOT / f"conf/machine/{V2}.conf").read_text()
        parent = (ROOT / f"conf/machine/{NAME}.conf").read_text()
        require = f"require conf/machine/{NAME}.conf"
        self.assertIn(require, machine)
        self.assertLess(machine.index(f'MACHINEOVERRIDES =. "{NAME}:"'),
                        machine.index(require))
        removed = re.search(r'MACHINE_FEATURES:remove:' + V2 + r' = "([^"]+)"',
                            machine).group(1).split()
        self.assertEqual(set(removed),
                         {"taa5412", "taa5412-tac5x1x-ti", "tac5x1x-ti-audio", "zigbee"})
        self.assertIn(' tac5x1x-audio taa5412 ', parent)
        self.assertIn(f'MACHINE_FEATURES:append:{V2} = " tac5212"', machine)
        self.assertIn(f'KERNEL_DEVICETREE:remove:{V2} = " {NAME}.dtb"', machine)
        self.assertIn(f'KERNEL_DEVICETREE:append:{V2} = " {V2}.dtb"', machine)
        # The Linux codec change must not rename the upstream U-Boot DTs.
        self.assertNotRegex(machine, r'(?m)^KERNEL_DEVICETREE_BASENAME[^\n]*=')

    def test_both_device_tree_delivery_paths(self):
        lmp = (ROOT / "recipes-bsp/device-tree/lmp-device-tree.bbappend").read_text()
        kernel = (ROOT / "recipes-kernel/linux/linux-lmp-fslc-imx_%.bbappend").read_text()
        for recipe in (lmp, kernel):
            self.assertIn(f'SRC_URI:append:{V2} = " file://{V2}.dts"', recipe)
        self.assertIn(f'DT_FILES:{V2} = "{V2}.dts"', lmp)
        self.assertIn(f'install -m 0644 ${{WORKDIR}}/{V2}.dts', kernel)
        self.assertIn(f'dtb-y += {V2}.dtb', kernel)
        self.assertIn('d.getVar("DT510_DTB_NAME")', lmp)
        self.assertIn(f'#include "{NAME}.dts"', (DT / f"{V2}.dts").read_text())

    def test_radio_feature_and_parameter_inheritance(self):
        machine = (ROOT / f"conf/machine/{V2}.conf").read_text()
        parent = (ROOT / f"conf/machine/{NAME}.conf").read_text()
        removed = re.search(r'MACHINE_FEATURES:remove:' + V2 + r' = "([^"]+)"',
                            machine).group(1).split()
        for feature in ("nxpiw612-sdio", "auracast"):
            self.assertRegex(parent, r'\b' + feature + r'\b')
            self.assertNotIn(feature, removed)
        # The image's zigbee feature include selects zigbee-rcp-apps and
        # zigbee-rcp-sdk. Only v2 drops this feature, not the physical interface.
        self.assertRegex(parent, r'\bzigbee\b')
        self.assertIn("zigbee", removed)
        params = (ROOT / "recipes-bsp/firmware-imx/firmware-nxp-wifi/wifi_mod_para.conf").read_text()
        block = re.search(r'(?m)^SDIW612\s*=\s*\{([^}]+)\}', params).group(1)
        self.assertIn("fw_name=nxp/sduart_nw61x_v1.bin.se", block)
        self.assertIn("cal_data_cfg=none", block)

    def test_alsa_derivation_preserves_other_routes(self):
        recipe = (ROOT / "recipes-bsp/alsa-state/alsa-state.bbappend").read_text()
        body = recipe.split(f'do_install:append:{V2}() {{\n', 1)[1].split('\n}', 1)[0]
        sed = re.search(r"sed -i ('[^']+')", body).group(1)
        original = BASE_ALSA.read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "asound.conf"
            config.write_bytes(original)
            # Execute only the actual transformation, not a Yocto install task.
            run(["sh", "-eu", "-c", 'sed -i ' + sed + ' "$1"', "test", str(config)])
            derived = config.read_bytes()
        self.assertNotEqual(original, derived)
        self.assertEqual(derived, original.replace(b"card taa5412codec", b"card tac5212codec"))
        self.assertIn('${D}${sysconfdir}/asound.conf', body)
        self.assertIn('${D}${datadir}/dynamicdevices/dt510-asound.conf', body)
        self.assert_alsa_cards(original, "taa5412codec")
        self.assert_alsa_cards(derived, "tac5212codec")

    def assert_alsa_cards(self, source, card):
        # libasound parsing only: do not enumerate or open real PCM devices.
        lib = ctypes.CDLL(ctypes.util.find_library("asound"))
        ptr = ctypes.c_void_p
        lib.snd_config_top.argtypes = [ctypes.POINTER(ptr)]
        lib.snd_input_buffer_open.argtypes = [ctypes.POINTER(ptr), ctypes.c_char_p,
                                             ctypes.c_ssize_t]
        lib.snd_config_load.argtypes = [ptr, ptr]
        lib.snd_config_search.argtypes = [ptr, ctypes.c_char_p, ctypes.POINTER(ptr)]
        lib.snd_config_get_string.argtypes = [ptr, ctypes.POINTER(ctypes.c_char_p)]
        lib.snd_input_close.argtypes = [ptr]
        lib.snd_config_delete.argtypes = [ptr]
        config, input_ = ptr(), ptr()
        self.assertEqual(lib.snd_config_top(ctypes.byref(config)), 0)
        try:
            self.assertEqual(lib.snd_input_buffer_open(ctypes.byref(input_), source,
                                                       len(source)), 0)
            self.assertEqual(lib.snd_config_load(config, input_), 0)
            aliases = ["driver_mic", "driver_mic_in1", "driver_mic_in2",
                       "driver_mic_slot0", "driver_mic_slot1"]
            paths = ["pcm._taa5412_hw.card"] + [f"ctl.{a}.card" for a in aliases]
            paths += ["pcm.drivers.card", "ctl.audio_loop.card"]
            for path in paths:
                entry, value = ptr(), ctypes.c_char_p()
                self.assertEqual(lib.snd_config_search(config, path.encode(),
                                                       ctypes.byref(entry)), 0, path)
                self.assertEqual(lib.snd_config_get_string(entry, ctypes.byref(value)), 0)
                expected = "tas2563audio" if path == "pcm.drivers.card" else (
                    "tac5301codec" if path == "ctl.audio_loop.card" else card)
                self.assertEqual(value.value.decode(), expected, path)
        finally:
            if input_:
                lib.snd_input_close(input_)
            lib.snd_config_delete(config)

    def test_compiled_v2_extension(self):
        # A controlled fixture proves node deletion/replacement and phandles.
        # It deliberately does not pretend to model the complete processor DT.
        fixture = textwrap.dedent('''\
            /dts-v1/;
            / {
                reg_vddext_3v3: regulator-3v3 { };
                pinctrl_taa5412_codec_gpio: mic-pins { };
                sai5: sai { #sound-dai-cells = <0>; };
                sound-taa5412 { compatible = "simple-audio-card"; };
                i2c2: i2c {
                    #address-cells = <1>; #size-cells = <0>;
                    taa5412: taa5412@51 { reg = <0x51>; };
                    tac5301: tac5301@50 { reg = <0x50>; compatible = "ti,tac5301"; };
                };
            };
        ''')
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / f"{NAME}.dts").write_text(fixture)
            wrapper = work / f"{V2}.dts"
            wrapper.write_bytes((DT / f"{V2}.dts").read_bytes())
            dtb = self.compile_dt(wrapper, work)
            self.check_microphone(dtb)
            self.assertEqual(self.get(dtb, "/i2c/tac5301@50", "compatible"), "ti,tac5301")

    @unittest.skipUnless(os.environ.get("DT510_KERNEL_SOURCE"),
                         "set DT510_KERNEL_SOURCE for complete board DT compilation")
    def test_complete_board_trees(self):
        kernel = Path(os.environ["DT510_KERNEL_SOURCE"])
        includes = [kernel / "include", kernel / "arch/arm64/boot/dts", DT]
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            for name in (NAME, V2):
                dtb = self.compile_dt(DT / f"{name}.dts", work, includes)
                if name == V2:
                    self.check_microphone(dtb)
                else:
                    self.assertEqual(self.get(dtb, self.symbol(dtb, "taa5412"),
                                              "compatible"), "ti,taa5412")
            self.check_radio_inheritance(work / f"{NAME}.dtb", work / f"{V2}.dtb")

    def check_radio_inheritance(self, parent, v2):
        # Compare compiled wiring/settings, not phandle numbers, which may move
        # when the microphone nodes change. This does not test radio operation.
        nodes = {
            "uart1": ("status", "fsl,uart-has-rtscts"),
            "uart1/bluetooth": ("compatible", "fw-init-baudrate"),
            "usdhc1": ("status", "bus-width", "max-frequency", "non-removable",
                        "keep-power-in-suspend", "wakeup-source"),
            "usdhc1/wifi_wake_host": ("compatible", "interrupts"),
            "ecspi1": ("status", "fsl,spi-num-chipselects"),
            "spidev1": ("compatible", "reg", "spi-max-frequency"),
        }
        for symbol in ("pinctrl_uart1", "pinctrl_ecspi1", "pinctrl_zigbee",
                       "pinctrl_dt510_usdhc1", "pinctrl_dt510_usdhc1_100mhz",
                       "pinctrl_dt510_usdhc1_200mhz"):
            nodes[symbol] = ("fsl,pins",)
        for name, properties in nodes.items():
            symbol, _, suffix = name.partition("/")
            for prop in properties:
                paths = [self.symbol(dtb, symbol) + ("/" + suffix if suffix else "")
                         for dtb in (parent, v2)]
                with self.subTest(radio_node=name, property=prop):
                    self.assertEqual(self.get(parent, paths[0], prop, "bx"),
                                     self.get(v2, paths[1], prop, "bx"))
        for dtb in (parent, v2):
            for controller, prop, targets in (
                    ("uart1", "pinctrl-0", ("pinctrl_uart1",)),
                    ("usdhc1", "pinctrl-0", ("pinctrl_dt510_usdhc1",)),
                    ("usdhc1", "pinctrl-1", ("pinctrl_dt510_usdhc1_100mhz",)),
                    ("usdhc1", "pinctrl-2", ("pinctrl_dt510_usdhc1_200mhz",)),
                    ("usdhc1", "vmmc-supply", ("reg_wifi_sdio_vmmc",)),
                    ("ecspi1", "pinctrl-0", ("pinctrl_ecspi1", "pinctrl_zigbee"))):
                expected = " ".join(self.get(dtb, self.symbol(dtb, target), "phandle", "x")
                                    for target in targets)
                self.assertEqual(self.get(dtb, self.symbol(dtb, controller), prop, "x"),
                                 expected)

    def compile_dt(self, source, work, includes=()):
        args = ["cpp", "-nostdinc", "-undef", "-D__DTS__", "-x", "assembler-with-cpp"]
        for include in includes:
            args += ["-I", str(include)]
        preprocessed = run(args + [str(source)])
        dtb = work / (source.stem + ".dtb")
        run(["dtc", "-@", "-I", "dts", "-O", "dtb", "-o", str(dtb), "-"],
            input=preprocessed)
        return dtb

    def get(self, dtb, node, prop, kind="s"):
        return run(["fdtget", "-t" + kind, str(dtb), node, prop], text=True).strip()

    def symbol(self, dtb, name):
        return self.get(dtb, "/__symbols__", name)

    def check_microphone(self, dtb):
        mic = self.symbol(dtb, "tac5212")
        bus = self.symbol(dtb, "i2c2")
        self.assertEqual(self.get(dtb, mic, "compatible"), "ti,tac5212")
        self.assertEqual(self.get(dtb, mic, "reg", "x"), "52")
        children = run(["fdtget", "-l", str(dtb), bus], text=True).split()
        self.assertNotIn("taa5412@51", children)
        self.assertIn("tac5301@50", children)
        root_children = run(["fdtget", "-l", str(dtb), "/"], text=True).split()
        self.assertNotIn("sound-taa5412", root_children)
        card = "/sound-tac5212"
        self.assertEqual(self.get(dtb, card, "simple-audio-card,name"), "tac5212-codec")
        self.assertEqual(self.get(dtb, card + "/simple-audio-card,codec", "sound-dai", "x"),
                         self.get(dtb, mic, "phandle", "x"))
        cpu = card + "/simple-audio-card,cpu"
        self.assertEqual(self.get(dtb, cpu, "dai-tdm-slot-num", "u"), "2")
        self.assertEqual(self.get(dtb, cpu, "dai-tdm-slot-width", "u"), "32")
        self.assertEqual(self.get(dtb, cpu, "sound-dai", "x"),
                         self.get(dtb, self.symbol(dtb, "sai5"), "phandle", "x"))
        for prop in ("simple-audio-card,frame-master", "simple-audio-card,bitclock-master"):
            self.assertEqual(self.get(dtb, card, prop, "x"), self.get(dtb, cpu, "phandle", "x"))
        iovdd = self.symbol(dtb, "reg_mic_iovdd_1v8")
        self.assertEqual(self.get(dtb, iovdd, "regulator-min-microvolt", "u"), "1800000")
        self.assertEqual(self.get(dtb, mic, "iovdd-supply", "x"),
                         self.get(dtb, iovdd, "phandle", "x"))
        self.assertEqual(self.get(dtb, mic, "avdd-supply", "x"),
                         self.get(dtb, self.symbol(dtb, "reg_vddext_3v3"), "phandle", "x"))
        for prop in ("ti,vref-voltage", "ti,micbias-voltage"):
            self.assertEqual(self.get(dtb, mic, prop, "u"), "2500000")
        properties = run(["fdtget", "-p", str(dtb), mic], text=True).split()
        self.assertFalse({"reset-gpios", "interrupts", "ti,vref", "ti,micbias-vg"}.intersection(properties))


if __name__ == "__main__":
    unittest.main()
