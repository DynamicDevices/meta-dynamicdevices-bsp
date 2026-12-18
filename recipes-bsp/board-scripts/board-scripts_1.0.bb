SUMMARY = "Board testing and configuration scripts"
DESCRIPTION = "Collection of shell scripts for board testing, configuration, and production validation"

FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

# The product image installs this package for every Jaguar machine. Some
# machines intentionally provide no board-specific scripts yet.
ALLOW_EMPTY:${PN} = "1"

SRC_URI:append:imx8mm-jaguar-sentai = " \
  file://board-info.sh \
  file://test-leds-hb.sh \
  file://test-leds-rc.sh \
  file://set-fio-passwd.sh \
  file://enable-firewall.sh \
  file://record-audio.sh \
  file://test-audio-hw.sh \
  file://test-audio-play-and-record.sh \
  file://production-test.sh \
  file://imx8mm-jaguar-sentai/production-test.sh \
  file://pipeline_monitor.sh \
  file://extract_channel.py \
  file://mono_to_stereo.py \
  file://dtmf-182846.wav \
  file://board-testing-now-starting-up.wav \
  file://board-testing-now-starting-up-stereo.wav \
  file://board-testing-now-starting-up-stereo-48k.wav \
  file://tests-all-completed.wav \
  file://tests-all-completed-stereo.wav \
  file://tests-all-completed-stereo-48k.wav \
  file://AudioTest-Microphone-One.wav \
  file://AudioTest-Microphone-Two.wav \
  file://AudioTest-Recording-Will-Now-Play-Back.wav \
  file://AudioTest-Recording-Should-Have-Played.wav \
"

SRC_URI:append:imx8mm-jaguar-inst = " \
  file://board-info.sh \
  file://set-fio-passwd.sh \
  file://enable-firewall.sh \
"
SRC_URI:append:imx8mm-jaguar-screen = " \
  file://board-info.sh \
  file://set-fio-passwd.sh \
  file://enable-firewall.sh \
"

# imx8mm-jaguar-dt510 — minimal scripts always; optional via MACHINE_FEATURES (lean RDEPENDS).
# DT510 installs to sbindir: board-info set-fio-passwd enable-firewall emmc-wipe-boot-partitions;
# optional: dt510-dio-toggle-outputs + dt510-dio-poll-inputs (libgpiod-tools);
# dt510-gnss-reset-pulse (+ libgpiod-tools on all DT510 board-scripts images),
# dt510-taa5412-capture-check.sh (+alsa-utils), dt510-taa5412-i2c-registers-{apply,dump}.sh (+i2c-tools),
# dt510-auracast-* (+bluez5/python3), CP2108 python helpers (+pyusb).
SRC_URI:append:imx8mm-jaguar-dt510 = " \
  file://board-info.sh \
  file://set-fio-passwd.sh \
  file://enable-firewall.sh \
  file://provision-foundries-se050.sh \
  file://se050-hsm-config.template \
  file://production-test.sh \
  file://imx8mm-jaguar-dt510/production-test.sh \
  file://board-testing-now-starting-up-stereo-48k.wav \
  file://tests-all-completed-stereo-48k.wav \
  file://emmc-wipe-boot-partitions.sh \
  file://dt510-gnss-reset-pulse \
  file://dt510-ksz9896-check.sh \
"
# Leading space required: SRC_URI:append concatenates without inserting separators.
SRC_URI:append:imx8mm-jaguar-dt510 = "${@' file://dt510-taa5412-capture-check.sh' if bb.utils.contains('MACHINE_FEATURES', 'taa5412', True, False, d) or bb.utils.contains('MACHINE_FEATURES', 'taa5412-tac5x1x-ti', True, False, d) else ''}"
SRC_URI:append:imx8mm-jaguar-dt510 = "${@' file://dt510-taa5412-i2c-registers-apply.sh file://dt510-taa5412-i2c-registers-dump.sh file://taa5412-registers-michael.conf' if bb.utils.contains('MACHINE_FEATURES', 'taa5412', True, False, d) or bb.utils.contains('MACHINE_FEATURES', 'taa5412-tac5x1x-ti', True, False, d) else ''}"
SRC_URI:append:imx8mm-jaguar-dt510 = "${@bb.utils.contains('MACHINE_FEATURES', 'auracast', ' file://dt510-auracast-image-check.sh file://dt510-auracast-hci-check.sh', '', d)}"
SRC_URI:append:imx8mm-jaguar-dt510 = "${@bb.utils.contains('MACHINE_FEATURES', 'dt510-digital-io', ' file://dt510-dio-toggle-outputs file://dt510-dio-poll-inputs', '', d)}"
SRC_URI:append:imx8mm-jaguar-dt510 = "${@bb.utils.contains('MACHINE_FEATURES', 'cp2108-usb-serial', ' file://rs485_tx_bytes.py file://cp2108-get-portconfig.py file://cp2108-set-portconfig.py', '', d)}"

SRC_URI:append:imx93-jaguar-eink = " \
  file://board-info.sh \
  file://set-fio-passwd.sh \
  file://enable-firewall.sh \
"

do_install() {
    if [ -n "$(ls -A ${WORKDIR}/*.sh 2>/dev/null)" ]; then
        install -d ${D}${sbindir}
        install -m 0755 ${WORKDIR}/*.sh ${D}${sbindir}
    fi
}

do_install:append:imx8mm-jaguar-sentai() {
    install -d ${D}${datadir}/${PN}
    install -d ${D}${datadir}/${PN}/imx8mm-jaguar-sentai
    install -m 0755 ${WORKDIR}/imx8mm-jaguar-sentai/production-test.sh ${D}${datadir}/${PN}/imx8mm-jaguar-sentai/
    install -m 0755 ${WORKDIR}/*.wav ${D}${datadir}/${PN}
    install -m 0755 ${WORKDIR}/extract_channel.py ${D}${datadir}/${PN}
    install -m 0755 ${WORKDIR}/mono_to_stereo.py ${D}${datadir}/${PN}
}

do_install:append:imx8mm-jaguar-dt510() {
    install -d ${D}${datadir}/${PN}
    install -d ${D}${datadir}/${PN}/imx8mm-jaguar-dt510
    install -m 0755 ${WORKDIR}/imx8mm-jaguar-dt510/production-test.sh ${D}${datadir}/${PN}/imx8mm-jaguar-dt510/
    install -m 0644 ${WORKDIR}/board-testing-now-starting-up-stereo-48k.wav ${D}${datadir}/${PN}/
    install -m 0644 ${WORKDIR}/tests-all-completed-stereo-48k.wav ${D}${datadir}/${PN}/
    install -m 0644 ${WORKDIR}/se050-hsm-config.template ${D}${datadir}/${PN}/se050-hsm-config.template
    install -m 0755 ${WORKDIR}/dt510-gnss-reset-pulse ${D}${sbindir}/dt510-gnss-reset-pulse
    if ${@'true' if bb.utils.contains('MACHINE_FEATURES', 'taa5412', True, False, d) or bb.utils.contains('MACHINE_FEATURES', 'taa5412-tac5x1x-ti', True, False, d) else 'false'}; then
        install -d ${D}${datadir}/${PN}
        install -m 0644 ${WORKDIR}/taa5412-registers-michael.conf ${D}${datadir}/${PN}/taa5412-registers-michael.conf
    fi
    if ${@bb.utils.contains('MACHINE_FEATURES', 'cp2108-usb-serial', 'true', 'false', d)}; then
        install -m 0755 ${WORKDIR}/rs485_tx_bytes.py ${D}${sbindir}/rs485_tx_bytes
        install -m 0755 ${WORKDIR}/cp2108-get-portconfig.py ${D}${sbindir}/cp2108-get-portconfig
        install -m 0755 ${WORKDIR}/cp2108-set-portconfig.py ${D}${sbindir}/cp2108-set-portconfig
    fi
    if ${@bb.utils.contains('MACHINE_FEATURES', 'dt510-digital-io', 'true', 'false', d)}; then
        install -m 0755 ${WORKDIR}/dt510-dio-toggle-outputs ${D}${sbindir}/dt510-dio-toggle-outputs
        install -m 0755 ${WORKDIR}/dt510-dio-poll-inputs ${D}${sbindir}/dt510-dio-poll-inputs
    fi
}

# Runtime dependencies for all machines (board-info.sh and production-test.sh use bash)
RDEPENDS:${PN} = "bash"

# Additional dependencies for specific machines
RDEPENDS:${PN}:imx8mm-jaguar-sentai = "bash dtmf2num"

# DT510: pull deps only when matching MACHINE_FEATURES (see imx8mm-jaguar-dt510.conf).
RDEPENDS:${PN}:append:imx8mm-jaguar-dt510 = "${@' alsa-utils' if bb.utils.contains('MACHINE_FEATURES', 'taa5412', True, False, d) or bb.utils.contains('MACHINE_FEATURES', 'taa5412-tac5x1x-ti', True, False, d) else ''}"
RDEPENDS:${PN}:append:imx8mm-jaguar-dt510 = "${@' i2c-tools' if bb.utils.contains('MACHINE_FEATURES', 'taa5412', True, False, d) or bb.utils.contains('MACHINE_FEATURES', 'taa5412-tac5x1x-ti', True, False, d) else ''}"
RDEPENDS:${PN}:append:imx8mm-jaguar-dt510 = "${@bb.utils.contains('MACHINE_FEATURES', 'auracast', ' bluez5', '', d)}"
RDEPENDS:${PN}:append:imx8mm-jaguar-dt510 = "${@' python3' if bb.utils.contains('MACHINE_FEATURES', 'auracast', True, False, d) or bb.utils.contains('MACHINE_FEATURES', 'cp2108-usb-serial', True, False, d) else ''}"
RDEPENDS:${PN}:append:imx8mm-jaguar-dt510 = "${@bb.utils.contains('MACHINE_FEATURES', 'cp2108-usb-serial', ' python3-pyusb', '', d)}"
# i2c-tools: i2cdetect evidence for the KSZ9896 switch check (dt510-ksz9896-check.sh, production-test step 6).
RDEPENDS:${PN}:append:imx8mm-jaguar-dt510 = " libgpiod-tools alsa-utils bluez5 can-utils i2c-tools"
# SE050 Foundries manufacturing provision (production-test step 4b).
# pkcs11-tool is a binary from opensc — RDEPENDS must use the package name.
RDEPENDS:${PN}:append:imx8mm-jaguar-dt510 = "${@' opensc optee-client' if bb.utils.contains('MACHINE_FEATURES', 'se05x', True, False, d) else ''}"

# V2 omits prototype microphone tools; keep shared-feed package identities apart.
PACKAGE_ARCH:imx8mm-jaguar-dt510-v2 = "${MACHINE_ARCH}"
