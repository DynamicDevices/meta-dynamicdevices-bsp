# Wrynose's Git fetcher supplies S automatically. Scarthgap unpacks into
# WORKDIR/git but otherwise defaults S to WORKDIR/BPN-PV. Preserve the vendor
# licence checksum and point both licensing and installation at the real tree.
# native.bbclass clears machine overrides, but retains the target MACHINE.
# Assign only on S31 so adding meta-espressif cannot change another platform.
python __anonymous () {
    if d.getVar('MACHINE') in ('esp32s31', 'esp32s31-dd'):
        d.setVar('S', '${WORKDIR}/git')
}
