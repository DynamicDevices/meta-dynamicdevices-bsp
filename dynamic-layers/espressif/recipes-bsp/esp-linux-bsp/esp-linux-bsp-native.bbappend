# Wrynose's Git fetcher supplies S automatically. Scarthgap unpacks into
# WORKDIR/git but otherwise defaults S to WORKDIR/BPN-PV. Preserve the vendor
# licence checksum and point both licensing and installation at the real tree.
S:esp32s31 = "${WORKDIR}/git"
