# Screen USB/IP audio client

The `imx8mm-jaguar-screen` kernel includes USB/IP client and USB audio drivers
in both production and development builds. The fragment
`recipes-kernel/linux/linux-lmp-fslc-imx/imx8mm-jaguar-screen/usbip-audio.cfg`
selects `CONFIG_USBIP_CORE=y`, `CONFIG_USBIP_VHCI_HCD=y` and
`CONFIG_SND_USB_AUDIO=y`, together with their USB, network and ALSA prerequisites.
The kernel recipe rejects a final configuration that loses these three drivers.
They are built in, so no optional kernel-module package or `modprobe` is needed.

The distro's shared `lmp-feature-dev.inc` installs the existing OpenEmbedded
`usbip-tools` recipe in every factory development image, independent of machine.
This follows the existing `debug-tweaks`/`DEV_MODE` image-selection policy.
Normal production images do not receive these command-line tools from this
change. Kernel client support is still present in production images.

## Manual development test

A separate USB/IP server must physically host and export the USB headset.
This change does not configure that server, start `usbipd`, import a device,
change application audio settings or alter the Screen's physical USB role.

USB/IP is not encrypted or authenticated itself. Use the existing WireGuard
network and restrict the server's TCP port 3240 to the intended VPN client.
Do not expose it directly to the LAN or internet. Exporting a USB device gives
the importing machine control of it and takes it away from local applications.

After the server has exported a headset, run on the development Screen:

```sh
usbip list -r <server-WireGuard-address>
sudo usbip attach -r <server-WireGuard-address> -b <exported-busid>
usbip port
aplay -l
arecord -l
```

Select the imported ALSA device for an explicit playback/capture test before
changing the application's saved audio configuration. Use the port reported by
`usbip port` to release it:

```sh
sudo usbip detach -p <import-port>
```

Successful enumeration or compilation does not establish reliable headset audio.
Test playback, capture, latency and network interruption/recovery with the actual
headset and VPN path. There is deliberately no automatic reconnection service.

## Source checks

Run the BSP test with the selected build's `bitbake/lib` on `PYTHONPATH`:

```sh
python3 scripts/test_screen_usbip_kernel.py
```

It exercises the actual final-config failure path and, when BitBake is available,
checks that the USB/IP fragment and existing Screen/Etnaviv configuration guards
coexist under BitBake overrides. The distro has a companion
`tests/test_usbip_dev_tools.py` BitBake test for production/development selection
across Screen, INST and E-Ink machines. These checks do not replace the target
kernel/image build or the hardware streaming test.
