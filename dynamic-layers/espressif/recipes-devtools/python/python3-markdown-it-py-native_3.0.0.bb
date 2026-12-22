# Host-only backport from meta-openembedded
# e720cf76b3437f106682805e21e9dfcd0558d6ea, matching the verified baseline.
SUMMARY = "Host Markdown parser dependency for Rich"
require esp32s31-native-only.inc
HOMEPAGE = "https://github.com/executablebooks/markdown-it-py"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=a38a1697260a7ad7bf29f44b362db1fc"
SRC_URI[sha256sum] = "e3f60a94fa066dc52ec76661e37c851cb232d92f9886b15cb560aaada2df8feb"
PYPI_PACKAGE = "markdown-it-py"
inherit pypi python_flit_core native
RDEPENDS:${PN} += "python3-mdurl-native"
