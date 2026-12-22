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
