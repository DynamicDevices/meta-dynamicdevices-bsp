FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

# Staged MCU / companion images for LmP `lmp-boot-firmware` (factory / provisioning artefacts).
# This path is distinct from FEATURE_mcuboot / ZEPHYR_PMU_PN packages on the rootfs.
# imx93-jaguar-eink / imx8mm-jaguar-dt510 each use a machine-specific `*/zephyr.bin` (see do_unpack:append).
# imx8mm-jaguar-* (except DT510) still use top-level `zephyr.bin`.

# Only add Zephyr firmware for Dynamic Devices machines that need it
LMP_BOOT_FIRMWARE_FILES:append:imx8mm-jaguar-sentai = " zephyr.bin"
LMP_BOOT_FIRMWARE_FILES:append:imx8mm-jaguar-dt510 = " zephyr.bin ${@bb.utils.contains('MACHINE_FEATURES', 'hdmi-boot-splash', 'active-edge-splash-1280x720.bmp', '', d)}"
LMP_BOOT_FIRMWARE_FILES:append:imx8mm-jaguar-inst = " zephyr.bin"
LMP_BOOT_FIRMWARE_FILES:append:imx8mm-jaguar-screen = " zephyr.bin"
LMP_BOOT_FIRMWARE_FILES:append:imx8mm-jaguar-handheld = " zephyr.bin"
LMP_BOOT_FIRMWARE_FILES:append:imx8mm-jaguar-phasora = " zephyr.bin"
LMP_BOOT_FIRMWARE_FILES:append:imx93-jaguar-eink = " zephyr.bin"

# Reuse the ordinary signed-OS boot-firmware delivery path; no copy service,
# FAT writes, persistent environment edits or separate live deployment.
do_install[depends] += "${@'dt510-hdmi-splash:do_deploy' if 'imx8mm-jaguar-dt510' in (d.getVar('MACHINEOVERRIDES') or '').split(':') and bb.utils.contains('MACHINE_FEATURES', 'hdmi-boot-splash', True, False, d) else ''}"

# Only add zephyr.bin source for Dynamic Devices machines that need it
SRC_URI:append:imx8mm-jaguar-sentai = " file://zephyr.bin"
SRC_URI:append:imx8mm-jaguar-dt510 = " file://imx8mm-jaguar-dt510/zephyr.bin"
SRC_URI:append:imx8mm-jaguar-inst = " file://zephyr.bin"
SRC_URI:append:imx8mm-jaguar-screen = " file://zephyr.bin"
SRC_URI:append:imx8mm-jaguar-handheld = " file://zephyr.bin"
SRC_URI:append:imx8mm-jaguar-phasora = " file://zephyr.bin"
SRC_URI:append:imx93-jaguar-eink = " file://imx93-jaguar-eink/zephyr.bin"

# lmp-boot-firmware do_install expects ${WORKDIR}/zephyr.bin (flat).
# do_unpack is finalized as Python for this recipe — shell do_unpack:append() bodies raise SyntaxError.
python do_unpack:append() {
    import os
    import shutil

    wd = d.getVar("WORKDIR")
    overrides = (d.getVar("MACHINEOVERRIDES") or "").split(":")
    specs = (
        ("imx8mm-jaguar-dt510", os.path.join(wd, "imx8mm-jaguar-dt510", "zephyr.bin")),
        ("imx93-jaguar-eink", os.path.join(wd, "imx93-jaguar-eink", "zephyr.bin")),
    )
    for mach, src in specs:
        if mach in overrides:
            dst = os.path.join(wd, "zephyr.bin")
            if os.path.isfile(src):
                shutil.copy2(src, dst)
            break
}
