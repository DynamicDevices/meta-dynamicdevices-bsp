SUMMARY = "Systemd integration for the disposable unkernel LmP machine"
DESCRIPTION = "Start unkernel's injected runtime and SDK transport. The SDK supplies kwbox and /usr/lib/kw at boot; neither belongs in this rootfs."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"
COMPATIBLE_MACHINE = "${@'.*' if d.getVar('DD_UNKERNEL_USERSPACE_TEST') == '1' else '^arm64-unkernel$'}"
COMPATIBLE_HOST = "aarch64.*-linux"

SRC_URI = "file://unkernel-runtime.service file://unkernel-tty.service file://volatile-journal.conf"
# Scarthgap unpacks file:// sources in WORKDIR, not the newer UNPACKDIR.
S = "${WORKDIR}"

inherit features_check systemd useradd
REQUIRED_DISTRO_FEATURES = "systemd"
SYSTEMD_SERVICE:${PN} = "unkernel-runtime.service unkernel-tty.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"

# Use the distro's standard LmP identity and static UID/GID tables, not an
# unkernel-specific account. Keep password login locked in this private proof;
# SDK execution explicitly selects LMP_USER or root and needs no password.
USERADD_PACKAGES = "${PN}"
USERADD_PARAM:${PN} = "--create-home --shell /bin/sh --user-group ${LMP_USER}"

do_install() {
    install -d ${D}${systemd_system_unitdir} ${D}${nonarch_libdir}
    install -m 0644 ${WORKDIR}/unkernel-runtime.service ${WORKDIR}/unkernel-tty.service ${D}${systemd_system_unitdir}/
    install -d ${D}${sysconfdir}/systemd/journald.conf.d
    install -m 0644 ${WORKDIR}/volatile-journal.conf ${D}${sysconfdir}/systemd/journald.conf.d/unkernel.conf
    echo yocto > ${D}${nonarch_libdir}/kw-distro
}

FILES:${PN} += "${nonarch_libdir}/kw-distro ${systemd_system_unitdir}"
RDEPENDS:${PN} = "os-release systemd"
