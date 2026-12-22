# Linux 6.18 uses transitional Kconfig symbols. Keep Scarthgap's tool revision
# and backport the upstream parser fix only for the S31 host-tool dependency.
FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"
SRC_URI:append = "${@' file://0001-Kconfiglib-support-transitional-attribute.patch' if d.getVar('MACHINE') in ('esp32s31', 'esp32s31-dd') else ''}"
