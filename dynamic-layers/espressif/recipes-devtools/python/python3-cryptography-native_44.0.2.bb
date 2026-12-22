# Host-only dependency of esptool >=5.3 (requires cryptography >=43).
# Source/checksums/crate locks: OE-core bba638620fd241cb43b5c7b64e07e84b4dff6024.
# No target recipe; discovered only for S31 with meta-espressif enabled.
# Upstream 44.0.2 requires Rust >=1.65 and maturin >=1,<2, within Scarthgap's
# existing host toolchain. Build and import compatibility must still be tested.
SUMMARY = "Host cryptography dependency for Espressif image packaging"
require esp32s31-native-only.inc
HOMEPAGE = "https://cryptography.io/"
LICENSE = "Apache-2.0 | BSD-3-Clause"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8c3617db4fb6fae01f1d253ab91511e4 \
    file://LICENSE.APACHE;md5=4e168cce331e5c827d4c2b68a6200e1b \
    file://LICENSE.BSD;md5=5ae30ba4123bc4f2fa49aa0b0dce887b \
"

PYPI_PACKAGE = "cryptography"
SRC_URI[sha256sum] = "c63454aa261a0cf0c5b4718349629793e9e634993538db841165b3df74f37ec0"
require python3-cryptography-native-crates.inc

inherit pypi python_maturin pkgconfig native

DEPENDS += "python3-cffi-native openssl-native"
RDEPENDS:${PN} += "python3-cffi-native"
LDSHARED += "-pthread"
