# Wrynose's Git fetcher supplies S automatically. Scarthgap unpacks into
# WORKDIR/git but otherwise defaults S to WORKDIR/BPN-PV. Preserve the vendor
# licence checksum and point both licensing and installation at the real tree.
# native.bbclass deliberately clears machine overrides. This append is instead
# gated by the espressif layer collection and names only its native BSP recipe.
S = "${WORKDIR}/git"
