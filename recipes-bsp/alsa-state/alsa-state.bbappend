FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

# Install machine-specific ALSA configuration files
SRC_URI:append:imx8mm-jaguar-sentai = " \
    file://asound.conf \
    file://tas2563-init.sh \
    file://tas2563-init.service \
"

SRC_URI:append:imx8mm-jaguar-dt510 = " \
    file://imx8mm-jaguar-dt510/asound.conf \
"

inherit systemd

SYSTEMD_SERVICE:${PN}:imx8mm-jaguar-sentai = "tas2563-init.service"

RDEPENDS:${PN}:append:imx8mm-jaguar-dt510 = " alsa-utils"

do_install:append:imx8mm-jaguar-sentai() {
    # Install the main ALSA configuration
    install -d ${D}${sysconfdir}
    install -m 0644 ${WORKDIR}/asound.conf ${D}${sysconfdir}/asound.conf
    
    # Install TAS2563 initialization script
    install -d ${D}${bindir}
    install -m 0755 ${WORKDIR}/tas2563-init.sh ${D}${bindir}/tas2563-init
    
    # Install systemd service for TAS2563 initialization
    install -d ${D}${systemd_unitdir}/system
    install -m 0644 ${WORKDIR}/tas2563-init.service ${D}${systemd_unitdir}/system/
    
    # Remove ALSA state directory to prevent state file creation
    rm -rf ${D}${localstatedir}/lib/alsa
}

FILES:${PN}:append:imx8mm-jaguar-sentai = " \
    ${sysconfdir}/asound.conf \
    ${bindir}/tas2563-init \
    ${systemd_unitdir}/system/tas2563-init.service \
"

do_install:append:imx8mm-jaguar-dt510() {
    install -d ${D}${sysconfdir}
    install -m 0644 ${WORKDIR}/imx8mm-jaguar-dt510/asound.conf ${D}${sysconfdir}/asound.conf

    # Canonical copy for AVM docker-compose bind-mount (never touched by Docker auto-mkdir).
    install -d ${D}${datadir}/dynamicdevices
    install -m 0644 ${WORKDIR}/imx8mm-jaguar-dt510/asound.conf ${D}${datadir}/dynamicdevices/dt510-asound.conf
}

# Derive v2 from the shared file instead of copying all speaker/loop routing.
# Keep both copies identical: the second is also bind-mounted by AVM containers.
# Internal _taa5412_* helper names are retained to preserve the shared PCM graph.
PACKAGE_ARCH:imx8mm-jaguar-dt510-v2 = "${MACHINE_ARCH}"
do_install:append:imx8mm-jaguar-dt510-v2() {
    for config in ${D}${sysconfdir}/asound.conf ${D}${datadir}/dynamicdevices/dt510-asound.conf; do
        sed -i 's/^\([[:space:]]*card[[:space:]][[:space:]]*\)taa5412codec[[:space:]]*$/\1tac5212codec/' "$config"
    done
}

FILES:${PN}:append:imx8mm-jaguar-dt510 = " \
    ${sysconfdir}/asound.conf \
    ${datadir}/dynamicdevices/dt510-asound.conf \
"

pkg_postinst:${PN}:append:imx8mm-jaguar-dt510() {
    if [ -z "$D" ]; then
        if [ -x /usr/bin/dt510-ensure-asound-conf ]; then
            /usr/bin/dt510-ensure-asound-conf || true
        fi
    fi
}
