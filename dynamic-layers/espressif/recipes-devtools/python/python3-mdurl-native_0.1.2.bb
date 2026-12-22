# Host-only backport from meta-openembedded
# e720cf76b3437f106682805e21e9dfcd0558d6ea, matching the verified baseline.
SUMMARY = "Host URL parser dependency for markdown-it-py"
require esp32s31-native-only.inc
HOMEPAGE = "https://github.com/executablebooks/mdurl"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=aca1dc6b9088f1dda81c89cad2c77ad1"
SRC_URI[sha256sum] = "bb413d29f5eea38f31dd4754dd7377d4465116fb207585f97bf925588687c1ba"
PYPI_PACKAGE = "mdurl"
inherit pypi python_flit_core native
