# DT510 v2 hardware acceptance

This is a test plan, not a passed result or authority to operate a board.
All hardware checks below are **not run**. Use only a separately authorised
development board, test network and test microphone; obtain consent before
recording speech. Do not deploy to UAT or customer devices for these checks.

## 1. Freeze the board and image

- [ ] Record board/PCB revision, fitted TAC5212 and exact MAYA-W266 variant,
  schematic/BOM revision, operator and date. Keep private hardware documents
  and device identifiers in the private test record, not public reports.
- [ ] Record Foundries factory, build/target and job, machine, manifest/BSP/
  subscriber/distro SHAs, image manifest and image checksum. Require the actual
  `imx8mm-jaguar-dt510-v2` image, not a prototype image with a changed label.
  A source test or green review is not an image-build result.
- [ ] On the board, record `/etc/os-release`, `uname -a` and the NUL-separated
  `/proc/device-tree/compatible` tokens. Expect the exact
  `fsl,imx8mm-jaguar-dt510-v2` token as well as the inherited parent token.
- [ ] Confirm the booted Linux DTB is v2. Check kernel codec/card binding and
  boot errors; the U-Boot control DT intentionally remains inherited.
- [ ] Before powering or probing, confirm microphone requirements, AVDD 3.3 V,
  IOVDD 1.8 V, I2C pull-up/host signal levels, off-sheet processor connections,
  and the role of `MIC_GPIO1`. TAC5212 is expected at I2C2 `0x52`; the 12 V
  option is DNP. Do not use blind bus scans/register writes as qualification.
  The current 2.5 V bias/reference is an unqualified starting point, not an
  approved microphone supply or a reason to attach an unknown microphone.

## 2. TAC5212 microphone and speaker playback — 48 kHz

- [ ] Once electrical checks permit capture, inspect `arecord -l`, `aplay -l`
  and `/proc/asound/cards`. Confirm the TAC5212 card/control path actually
  binds; `driver_mic` must resolve to `tac5212codec`, not the prototype card.
  Check both host and AVM-container ALSA configuration, if that container is
  part of the image. Internal `_taa5412_*` helper names are retained aliases,
  not proof that the prototype codec/firmware is installed.
- [ ] On an authorised board, make a short test capture and play it back:

  ```sh
  arecord -D driver_mic -f S16_LE -r 48000 -c 2 -d 5 /tmp/dt510-v2-mic.wav
  aplay -D driver_speaker /tmp/dt510-v2-mic.wav
  ```

  Use the intended connected microphones and a known acoustic stimulus. Verify
  both intended input channels independently, intelligibility, level, noise,
  clipping, dropouts and channel mapping. Non-zero samples alone can be noise
  and are not acoustic acceptance. Record observed results, not just operator
  confirmation. A 16-bit ALSA test format does not change the 32-bit I2S slots.
- [ ] Check negotiated 48 kHz operation and, using suitable authorised test
  equipment if needed, the expected two 32-bit slots / 3.072 MHz BCLK. No
  capture rate above 48 kHz is required. Do not infer bus-clock correctness
  solely from a WAV header or an ALSA plug-device request.
- [ ] Confirm driver and passenger speaker routes and the separate cabin-loop
  codec still work. Check repeated capture/playback and recovery across an
  authorised warm reboot and cold-power cycle; record each result separately.
- [ ] Keep audio recordings private and handle their retention/deletion under
  the agreed test-data policy. Do not publish recordings or include them in CI.

## 3. MAYA-W266 Wi-Fi and Bluetooth

- [ ] Record the fitted module variant, kernel/driver/firmware versions,
  firmware-loading evidence and relevant kernel errors. The hardware is
  IW611; the inherited NXP Wi-Fi SDK MLAN/MOAL modules (`mlan`/`moal`) may
  report `SDIW612` and use `nxp/sduart_nw61x_v1.bin.se`. Their source repository
  is `nxp-imx/mwifiex.git`, not the upstream kernel `mwifiex` driver. That
  internal card name is not proof of the wrong
  fitted part. Do not substitute firmware or rename compatibles on that basis.
- [ ] Confirm the exact variant's firmware/calibration suitability, regulatory
  country/channel settings, antenna arrangement, UART flow control and
  initialized baud rate. The inherited `cal_data_cfg=none` and 3 Mbaud
  setting are not newly qualified by this checklist. Preserve signed-firmware
  and security policy; do not alter calibration or regulatory data to pass.
- [ ] Associate with an authorised test AP, acquire DHCP and transfer data to
  a controlled local endpoint. Record the Wi-Fi interface and route so
  Ethernet/cellular cannot silently satisfy the test. Exercise the supported
  bands/channels under local regulatory rules, disconnect/reconnect, and
  recovery after the separately authorised warm/cold cycles.
- [ ] Confirm a Bluetooth controller enumerates and powers on. Scan for and
  pair/connect to an authorised test peer, exchange data using the intended
  supported profile, then disconnect/reconnect and test reboot recovery.
  Controller enumeration alone is not on-air or pairing acceptance. Record
  peer/profile and results without publishing private MAC addresses.

## 4. No Zigbee software; prototype and shared interfaces retained

- [ ] Inspect the resolved v2 image/package manifest and installed services:
  Zigbee software must be absent. Check the actual package/service content,
  not only the presence or absence of a word in a filename. Likewise verify
  prototype-only TAA5412 firmware/tuning tools and its init service are absent
  on v2 while speaker/configuration setup remains installed.
- [ ] Confirm the inherited ECSPI1/spidev and `ZB_INT` configuration remains
  present. Physical wiring is intentionally retained; do not remove it or
  claim IEEE 802.15.4 support. No Zigbee functional test is required on IW611.
- [ ] Compare the separately built prototype manifest/configuration with its
  baseline: TAA5412 microphone selection, original radio configuration and
  prototype Zigbee-software selection must remain unchanged.
- [ ] Confirm v2 manufacturing diagnostic failures name TAC5212 and
  MAYA-W266/IW611, while prototype failures retain TAA5412 and MAYA-W2/IW612.
  Native fixtures exercise these messages without accessing any hardware.

## 5. Record the handoff honestly

For each item retain **not run**, **pass** or **fail**, exact image/board identity,
the observation/evidence reference and any unresolved limitation. Leave unknown
electrical or acoustic limits open for the hardware owner; do not invent them.
Retain boot/display and existing subsystem regressions as separate results.

Do **not** run the complete `production-test.sh` merely to test these labels or
audio: its sequence also includes provisioning and security-changing steps.
This plan does not authorise HSM provisioning, credential/registration changes,
security changes, calibration writes, firmware flashing, deployment or device
operations. Preserve the existing SE050/HSM checks; nothing here waives them.

Assisted-by: Briar.
