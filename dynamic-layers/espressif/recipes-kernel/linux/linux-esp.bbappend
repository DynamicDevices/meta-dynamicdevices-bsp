# Scarthgap does not discover the vendor's in-tree .config features by name.
# Feed byte-identical fragments through its normal SRC_URI .cfg mechanism.
# Source: espressif/linux e4aea564289f98fa0186f32fdd9453dd36e8e158,
# arch/riscv/configs/. Fail if a future source pin diverges from these copies.
FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

KERNEL_FEATURES:remove:esp32s31 = " \
    esp32s31-function-core-board-1.config \
    esp32s31-function-core-board-1-test-generic.config \
"
SRC_URI:append:esp32s31 = " \
    file://esp32s31-function-core-board-1.cfg \
    file://esp32s31-function-core-board-1-test-generic.cfg \
"

do_kernel_metadata:prepend:esp32s31() {
    cmp "${S}/arch/riscv/configs/esp32s31-function-core-board-1.config" \
        "${WORKDIR}/esp32s31-function-core-board-1.cfg"
    cmp "${S}/arch/riscv/configs/esp32s31-function-core-board-1-test-generic.config" \
        "${WORKDIR}/esp32s31-function-core-board-1-test-generic.cfg"
}

# Scarthgap's SPDX 2.2 converter cannot resolve the vendor's combined licence
# identifier. Keep that declaration and supply the complete terms as extracted
# licence text, including the syscall exception (not COPYING's short notice alone).
LIC_FILES_CHKSUM:append:esp32s31 = " \
    file://LICENSES/preferred/GPL-2.0;md5=a362c03f8df4e23f8a155e1cb2c45b2a \
    file://LICENSES/exceptions/Linux-syscall-note;md5=6b0dff741019b948dfe290c05d6f361c \
    file://LICENSES/esp32s31-kernel-combined.txt;md5=66ad73992178e7843a4fe905a91a95b3 \
"

python __anonymous() {
    if d.getVar("MACHINE") in ("esp32s31", "esp32s31-dd"):
        d.setVarFlag("NO_GENERIC_LICENSE", "GPL-2.0-with-Linux-syscall-note",
                     "LICENSES/esp32s31-kernel-combined.txt")
        d.appendVarFlag("do_patch", "postfuncs", " esp32s31_kernel_licence_text")
}

# A typed post-function works with kernel-yocto's shell do_patch as well as a
# Python patch task, without replacing either implementation or existing hooks.
python esp32s31_kernel_licence_text() {
    from pathlib import Path

    if d.getVar("LICENSE") != "GPL-2.0-with-Linux-syscall-note":
        bb.fatal("Recheck S31 kernel SPDX licence handling after LICENSE changes")
    source = Path(d.getVar("S"))
    texts = ("COPYING", "LICENSES/preferred/GPL-2.0",
             "LICENSES/exceptions/Linux-syscall-note")
    (source / "LICENSES/esp32s31-kernel-combined.txt").write_bytes(
        b"".join((source / name).read_bytes() for name in texts))
}
