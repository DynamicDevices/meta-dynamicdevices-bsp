# SPDX-License-Identifier: MIT
# Based on meta-unkernel's image marker, adf72f26 (MIT).
# Only selected by MACHINE=unkernel-lmp, never by a physical target.
ROOTFS_POSTPROCESS_COMMAND:append = " dd_unkernel_image_id;"
dd_unkernel_image_id() {
    install -d ${IMAGE_ROOTFS}${nonarch_libdir}
    echo "${IMAGE_NAME}" > ${IMAGE_ROOTFS}${nonarch_libdir}/kw-image
}
