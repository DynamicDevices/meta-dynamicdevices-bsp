# RV32 musl has no legacy kernel-timezone syscall. Keep the applet enabled and
# report that unsupported operation, rather than inventing a syscall number or
# routing timezone updates through musl's timezone-ignoring libc wrapper.
FILESEXTRAPATHS:prepend:esp32s31 := "${THISDIR}/${PN}:"
SRC_URI:append:esp32s31 = " file://0001-hwclock-handle-missing-settimeofday-syscall.patch"
