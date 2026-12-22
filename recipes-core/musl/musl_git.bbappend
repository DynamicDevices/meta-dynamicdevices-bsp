# Scarthgap's musl 1.2.4 explicitly lacks RV32 support. For the experimental
# S31 tuple only, use the exact musl revision from the verified Wrynose build
# (OE-core 005751ae88bc419529d88956863050e51c0d4336). Keep Scarthgap's
# toolchain dependency names and tasks; do not enable RV32 on its old sources.
FILESEXTRAPATHS:prepend:esp32s31 := "${THISDIR}/${PN}:"
SRCREV:esp32s31 = "9fa28ece75d8a2191de7c5bb53bed224c5947417"
BASEVER:esp32s31 = "1.2.6"
LIC_FILES_CHKSUM:esp32s31 = "file://COPYRIGHT;md5=0c2904cdc34777fb4067732bae145506"
COMPATIBLE_HOST:esp32s31 = "riscv32.*-linux-musl"

# The Relr typedefs are already upstream at this revision. Retain the two
# matching Wrynose OE integration patches and verify them before compilation.
SRC_URI:esp32s31 = "git://git.musl-libc.org/musl;branch=master;protocol=https \
    file://0001-Make-dynamic-linker-a-relative-symlink-to-libc.patch \
    file://0002-ldso-Use-syslibdir-and-libdir-as-default-pathes-to-l.patch \
"
