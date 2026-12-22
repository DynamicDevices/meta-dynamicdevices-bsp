# Rich 13.7 declares markdown-it-py >=2.2.0. Keep the host dependency complete
# for esptool, without changing target Rich packages or non-Espressif profiles.
RDEPENDS:${PN}:append:class-native = "${@' python3-markdown-it-py-native' if d.getVar('MACHINE') in ('esp32s31', 'esp32s31-dd') else ''}"
