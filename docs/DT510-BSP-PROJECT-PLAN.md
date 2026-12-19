# DT510 BSP & hardware bring-up — project plan

Working document for aligning **Ollie Hull’s DT510 pinout / hardware specification** with **`meta-dynamicdevices-bsp`** (device tree, kernel fragments, and related recipes). Update this file as the spec evolves and as tasks complete.

**Vix programme summary (PM):** [`DT510-BRINGUP-STATUS-REPORT.md`](DT510-BRINGUP-STATUS-REPORT.md) — concise progress, de-risking, and timeline (engineering detail stays in this plan + checklist).

---

## 1. Purpose

- Make the **i.MX 8M Mini Jaguar DT510** (`imx8mm-jaguar-dt510`) match the **approved hardware definition** in software (DT, drivers, tests).
- Apply changes in **safe phases** so we do not destabilise **boot**, **OTA**, or **already-working** subsystems (e.g. Wi‑Fi, USB gadget audio, cellular) without intent.

### Machine variants — 18 December 2026

| `MACHINE` | Microphone configuration |
|-----------|--------------------------|
| `imx8mm-jaguar-dt510` | Existing prototype: TAA5412 at I²C2 address `0x51`. |
| `imx8mm-jaguar-dt510-v2` | Extends the prototype: TAC5212 at I²C2 address `0x52`, AVDD 3.3 V, IOVDD 1.8 V. |

Alex requested a separate `-v2` machine so later board differences can be added
without changing prototype builds. The microphone path differs, and v2 omits
Zigbee software while retaining its wired interface.
The v2 machine requires the original machine configuration and adds its override;
its DTS includes the original DTS and replaces the microphone card and codec.
The kernel fallback and external `lmp-device-tree` recipe both select the v2 DTB.
The U-Boot control DT and other hardware settings are inherited unchanged.

Hardware evidence: schematic **202600 revision 1, sheet 3 of 25, AUDIO – MIC
INPUT**, supplied on 18 December. Michael's clarification supplied by Alex:
although U10 is drawn as TAC5301-Q1 and marked interchangeable, **only TAC5212
will be fitted**. R335 straps address `0x52`; R334, the 12 V option, is DNP.
The private schematic is not included in this repository. An older local archive
has the same PDF filename but contains the MCU sheet; it is not this evidence.

The existing Lore TAC5x1x backport supports `ti,tac5212` and remains shared with
the separate cabin-loop TAC5301. V2 removes both TAA5412 feature choices and the
experimental global TI OOT choice. It does not install TAA5412 firmware or its
register-tuning scripts. The shared ALSA file is transformed at installation to
bind the existing `driver_mic*` aliases to `tac5212codec`; speaker and loop routes
are preserved, as are both canonical copies used by the host and AVM containers.
Internal `_taa5412_*` PCM helper names intentionally remain unchanged.

Initial capture setup: two differential analogue inputs, 48 kHz, two 32-bit I²S
slots (3.072 MHz BCLK), inherited SAI5 pinmux/clocking, and the driver's default
2.5 V reference/bias. **The bias is a bring-up starting point, not microphone
qualification.** Confirm microphone requirements, off-sheet processor connections,
I²C pull-up/host signal levels with 1.8 V IOVDD, and `MIC_GPIO1` before hardware
acceptance. No reset or interrupt function is invented for that GPIO.

Native local checks (no BitBake or board access):

```sh
python3 scripts/test-dt510-v2.py -v
python3 scripts/test-dt510-dtb-admission.py -v
python3 scripts/test-dt510-v2-integration.py -v
```

These check source selection/inheritance, the actual ALSA transformation through
libasound, v2 node replacement/phandles compiled against a minimal fixture, and
both variants' compiled-DTB display guard. Full board-DTS compilation additionally
requires `DT510_KERNEL_SOURCE` pointing to a prepared include tree with the BSP's
existing EVKB duplicate-label fix. The initial raw-source download was
rate-limited; the missing headers were subsequently obtained through GitHub's
contents API at kernel pin `e0f9e2afd4cff3f02d71891244b4aa5899dfc786`, with
downloaded API blobs checked against their Git blob IDs. The input-event-code
header's repository symlink was resolved to its pinned UAPI target.

**Latest local result (18 December): all six v2 tests pass, including native
compilation of both complete board DTS files**, using the prepared include tree
at `/tmp/dt510-v2-includes-mgfkhpl3`. The complete-board check also compares
prototype/v2 Wi-Fi SDIO, Bluetooth UART/flow control, ECSPI1/spidev, ZB_INT pinmux
and selected pinctrl/supply references. A source check preserves Wi-Fi/Bluetooth
features and the shared firmware-parameter block while omitting v2 Zigbee software. These are inheritance checks,
not module compatibility or on-air tests. The six display-guard checks passed
earlier and their sources are unchanged; none were skipped in
the full-source run. The nine integration checks also pass, covering the
generated boot policy/defaults, boot assets, inherited compatibility, identical
splash pixels, v2 audio-init packaging, fallback DTB targets, registration and
MCUboot/package metadata: **21 native
checks total**. Reproduce the full
board check while that temporary fixture is available with:

```sh
DT510_KERNEL_SOURCE=/tmp/dt510-v2-includes-mgfkhpl3 python3 scripts/test-dt510-v2.py -v
```

Prototype machine/DTS/ALSA source bytes, including pre-existing DTS edits, were
preserved. These results do **not** establish BitBake metadata resolution, a
successful image build, independent integration review or working hardware.
Those remain outstanding; Yocto tasks require an approved remote builder.

#### Outstanding v2 work — MAYA-W266 and Zigbee capability

Alex reports that Michael is fitting **MAYA-W266** and initially confirmed that
v2 has no Zigbee support (18 December 2026). Alex subsequently states **“Wifi is
the same”** and supplies Michael's clarification: **“It's not any different”**
and **“The Zigbee interface is still there.”** This confirms that the physical
interface remains; it does not establish functional IEEE 802.15.4 support.
The [u-blox product information](https://www.u-blox.com/en/product/maya-w2-series)
identifies MAYA-W266 as **IW611**, providing Wi-Fi and Bluetooth without
802.15.4. Do not treat it as the IW612-based MAYA-W276.

1. [x] Record Alex's confirmation that Wi-Fi wiring is unchanged and Michael's
   clarification that the Zigbee interface remains. Reuse the existing wiring
   definition; a separate Wi-Fi sheet is no longer a blanket prerequisite.
   Ask only for a specific unresolved net, level or population detail if one
   affects a necessary change. This is supplied information, not a bench result.
2. [x] Alex explicitly confirmed **“yes v2 should omit zigbee software”**
   (18 December). The v2 machine now removes only the inherited `zigbee`
   feature. The existing factory-image feature gate consequently omits
   `lmp-feature-zigbee.inc`, which selects `zigbee-rcp-apps` and
   `zigbee-rcp-sdk`. The prototype retains that feature and its packages.
   **ECSPI1/spidev, ZB_INT pin configuration and ECSPI2 CAN remain unchanged.**
   No physical-interface removal or speculative firmware alteration is needed.
   Image-manifest verification remains part of the outstanding build acceptance.
3. [ ] Qualify the existing NXP Wi-Fi/Bluetooth stack for IW611: verify its SDIO
   identity, the selected driver revision, firmware and module parameters,
   Bluetooth firmware/UART settings, and any module-specific regulatory or
   calibration requirements. The current `SDIW612` block selects
   `nxp/sduart_nw61x_v1.bin.se`; compatibility with MAYA-W266 is **not yet proven**.
   Do not simply remove `nxpiw612-sdio`: it currently selects shared firmware
   and utilities, and its name alone does not establish incompatibility.
   Source checks on 18 December establish that the pinned NXP WLAN driver
   (`5ad19e194f49ed9447bee7864eb562618ccaf9b1`) enables `CONFIG_SD9177=y`,
   accepts SDIO device `0x0205`, and maps `CARD_SD9177` to **`"SDIW612"`**
   (`mlan/mlan_decl.h:474`). Its A1 SDIO/UART firmware constant is the same
   `nxp/sduart_nw61x_v1.bin.se` selected here (`mlinux/moal_sdio.h:172`).
   Keep these family/package/configuration names; do not rename them to IW611.
   The manifest-pinned meta-freescale firmware recipe selects imx-firmware
   `2978f3c88d6bcc5695a7b45f1936f18d31eebfa8` and provides the inherited
   `linux-firmware-nxpiw612-sdio` package alias.

   The pinned kernel (`e0f9e2afd4cff3f02d71891244b4aa5899dfc786`)
   `drivers/bluetooth/btnxpuart.c` supports the inherited
   `nxp,88w8997-bt` compatible and contains 61x chip-ID/firmware selection.
   Do not invent an `nxp,iw611-bt` compatible: it is absent from that driver's
   match table. Retain the existing UART/flow-control and 3 Mbaud initialized
   firmware setting pending module-specific evidence.

   These source findings explain the existing shared configuration; they do
   **not** prove the exact MAYA-W266 variant's firmware/calibration suitability,
   regulatory configuration or initialized UART rate. `cal_data_cfg=none`
   remains inherited, not newly qualified. Preserve the existing signed versus
   development firmware policy. No radio firmware, security setting or wiring
   change has been justified or made by this source check.
4. [ ] Validate the resulting v2 image on the new board: Wi-Fi enumeration,
   association/DHCP/data transfer and reconnect, plus Bluetooth enumeration and
   pairing. Check Zigbee software against the resolved capability/intent,
   preserve the wired interface, and confirm prototype selection is unchanged.

This is the requested work list, not implementation or hardware acceptance.
The [v2 hardware acceptance checklist](DT510-V2-HARDWARE-ACCEPTANCE.md) records
the planned 48 kHz capture/playback, radio and no-Zigbee-software checks, their
electrical prerequisites and prototype regression expectations. All hardware
checks remain not run. Manufacturing diagnostics select component names from
the exact booted v2 compatible token; the shared test/provisioning sequence,
ALSA aliases and prototype labels are unchanged.
The 19 December readiness update adds two native integration checks for board
identity selection and the actual failure messages, using stubbed hardware
commands. All **23 native checks** pass, including both complete board-DTS
compilations; no board, provisioning or image-build acceptance is implied.

Wi-Fi/Bluetooth configuration remains inherited; the local v2 implementation
changes the microphone and omits Zigbee software while retaining its wired
interface. Alex subsequently authorised the native BSP review PR and a Foundries
development build for prototype and v2. The queued CI configuration adds v2 only
to the development ref; all other settings, including UAT, remain unchanged.
This is preparation, not a triggered or successful build. Alex notes that
Foundries may reject the new machine and asks to try it. Authority records
remain in the private operations system, not this public BSP plan.

PR #47's first Preloop review identified inherited boot/display integration gaps.
The repair selects the v2 Linux DTB in the generated OSTree script and U-Boot
environment defaults, without changing the U-Boot control DT or update policy.
It also applies the existing DT510 display mode, splash rendering and boot-asset
preparation/dependencies to v2. `scripts/test-dt510-v2-integration.py` executes
the affected Python recipe helpers with controlled metadata and checks these
paths without invoking BitBake. The parent-only `COMPATIBLE_MACHINE` expressions
already accept v2 through its inherited parent override: pinned OE-Core
`base.bbclass` matches against each `MACHINEOVERRIDES` token, not just `MACHINE`.
No compatibility expansion is needed for either HDMI recipe. The new tests
cover that distinction. Review and a real image build remain required.

Later review also identified exact-machine assumptions in device registration
and optional MCUboot configuration. V2 now explicitly reuses the DT510 script
and MCUboot variant; script contents and MCU security configuration are unchanged.
Board-script packaging uses a distinct v2 machine architecture because its
microphone tools differ. GitHub CI now runs all three native suites and includes
their source paths in its triggers. CI uses the controlled DTS fixture unless a
prepared kernel include tree is supplied; full-board compilation and the actual
Foundries image build remain separate evidence.

Assisted-by: Briar.

---

## 2. Source of truth (hardware)

| Document | Role |
|----------|------|
| **[VIX DT510 pinout / hardware spec](https://docs.google.com/document/d/1dlVcfW7SrOifR-rGjkJnVbnQBO4uU8HeS1MEfDmgcYE/edit?usp=sharing)** (Google Doc) | **Primary SSOT** for pinmux, buses, I2C addresses, and major components. |

**Rule:** Electrical / mechanical reality wins. The Google Doc is the **first-cut SSOT**; if we find errors on schematic or bring-up, **update the doc** (or an errata section here) and then change the BSP.

**Sentai vs DT510 (what is only on Sentai in the BSP, shared features, and open BOM questions):** see [**`DT510-HARDWARE-AUDIT-CHECKLIST.md` — Sentai vs DT510**](DT510-HARDWARE-AUDIT-CHECKLIST.md#sentai-vs-dt510-product-clarification). Use it for issue #2 and hardware handoff.

---

## 3. Repositories & where things live

| Repo | Role |
|------|------|
| **`DynamicDevices/meta-dynamicdevices-bsp`** (this repo) | Board DTS, kernel `*.cfg` fragments, `linux-lmp-fslc-imx_%.bbappend`, `lmp-device-tree.bbappend`, machine `imx8mm-jaguar-dt510.conf`, userspace recipes tied to the board. **This document lives here.** |
| **`vixdt` / Foundries factory** | Factory images, containers, `vix-apps`; coordinates with BSP for OTA and apps. |

### Foundries: how DT510 images get built and tested

**Workspace:** Factory work is usually done from a **`vixdt`** checkout with sibling repos: `meta-dynamicdevices-bsp/`, `lmp-manifest/`, `meta-subscriber-overrides/`, `containers/`, etc.

**Development rhythm (2026-05 — batch CI, do not burn builds on every commit):**

| Step | What | Triggers factory CI? |
|------|------|----------------------|
| **Routine BSP work (incl. docs)** | Commit + push **`meta-dynamicdevices-bsp`** to GitHub **`main`** only (`/push`) | **No** |
| **Factory image** | When **recipes, DTS, machine conf, kernel fragments**, distro, subscriber, or containers changed — update **`lmp-manifest/vixdt.xml`** pins and push **`main-imx8mm-jaguar-dt510`** (`/build`) | **Yes** (one run per coordinated push) |
| **Documentation only** (`docs/`, `*.md`) | **`/push` only** — **do not** bump manifest BSP pin (same LmP image, wasted CI) | **No** |
| **Subscriber / local.conf** | Push **`meta-subscriber-overrides`** only when that repo actually changed | **Yes** — avoid a second push “to rerun” if manifest already moved in the same batch |
| **Containers / AVM** | Push **`containers`** after bumping **`vix-apps`** submodule (see `containers/README.md`) | **Yes** (container pipeline) |

**Pre-push checks** (from `vixdt` root): `./scripts/vixdt-pre-push-checks.sh` — DTS `**/` comment trap on BSP, `py_compile`, `bash -n`, `xmllint` on manifest XML. Before BSP manifest pin: `./scripts/vixdt-bsp-affects-factory-image.sh --since-manifest-pin` (exit 1 = docs-only → no factory build). Cursor: **`/push`** (GitHub only) and **`/build`** (factory run only when the image changes).

**BSP pin (required for new BSP to reach the image):** `lmp-manifest/vixdt.xml` pins **`meta-dynamicdevices-bsp`** with a fixed **`revision="<40-char-sha>"`**. GitHub **`main`** alone is not enough — bump that SHA and push **manifest** after BSP is merged.

**Ordering:** (1) Push BSP to GitHub `main`. (2) Set manifest BSP `revision=` to that SHA (plus any other layer pins in the **same** manifest commit). (3) Push manifest once. (4) Push subscriber only if it changed.

**Do not** use empty subscriber commits to rerun CI when manifest pins already moved — that starts a **second** build.

**BSP revision policy:** Pin **`meta-dynamicdevices-bsp`** to merged **`main`** SHAs for routine DT510 testing; avoid stale forks or forgotten manifest bumps. Distro pin: `meta-dynamicdevices-distro` in the same manifest file.

**Dashboard:** `https://app.foundries.io/factories/vixdt/` — factory line **imx8mm-jaguar-dt510** / machine **`imx8mm-jaguar-dt510`**.

**Driver cab speaker (2026-05-28):** BSP **`be1a634`** — **`tas2563-init`** DVC 100 / amp 20 / ASI1 Left + silent PCM warmup, **`Before=docker.service`**, **`dt510-ensure-asound-conf`**. Manifest **`2a24833`** pins that SHA; CI **458** failed on **`alsa-state` `pkg_postinst`** (fixed in **`be1a634`**); factory target **459** published. **Test-release tags:** **`dt510-tas2563-driver-speaker-test-1`** (BSP @ **`be1a634`**) + **`v2026.05.28-test`** (vix-apps bench script). Bench: **`vix-apps/AVM/scripts/dt510-driver-speaker-test.sh`**. Detail: [`DT510-TAS2563-DRIVER-SPEAKER-ALSA.md`](DT510-TAS2563-DRIVER-SPEAKER-ALSA.md).

**Key paths inside this BSP layer (relative to repo root):**

- Canonical DT for Factory/LmP flows: `recipes-bsp/device-tree/lmp-device-tree/imx8mm-jaguar-dt510.dts`
- Kernel recipe: `recipes-kernel/linux/linux-lmp-fslc-imx/imx8mm-jaguar-dt510.dts` → **symlink** to the canonical file (Tier A1).

**Single-DTS policy:** One file on disk; the kernel recipe path must remain a symlink to the `lmp-device-tree` copy (see §6).

**Reference (not built):** Tool-generated / review-only DTS snapshots from hardware (e.g. Ollie’s generator output) live under **`docs/reference/dt510-ollie-tool-generated/`**. Use them for **requirements review and diffs** only — not as the shipping device tree until merged deliberately into the recipes above.

**Hardware audit (SSOT ↔ BSP):** Living checklist — [`docs/DT510-HARDWARE-AUDIT-CHECKLIST.md`](DT510-HARDWARE-AUDIT-CHECKLIST.md). **TAS6424 class‑D — ALSA “Tannoy” / `tannoy_*` PCMs:** [`docs/DT510-TAS6424-TANNOY-ALSA.md`](DT510-TAS6424-TANNOY-ALSA.md). **TAS2563 driver speaker — `driver_*` PCMs:** [`docs/DT510-TAS2563-DRIVER-SPEAKER-ALSA.md`](DT510-TAS2563-DRIVER-SPEAKER-ALSA.md). **TAC5301 analog — `audio_loop` / `aux`:** [`docs/DT510-TAC5301-AUDIO-LOOP-ALSA.md`](DT510-TAC5301-AUDIO-LOOP-ALSA.md). **TAA5412 “Driver Mic” — `driver_mic`:** [`docs/DT510-TAA5412-DRIVER-MIC-ALSA.md`](DT510-TAA5412-DRIVER-MIC-ALSA.md).

**USB dual audio (gadget) vs codecs:** [`docs/DT510-USB-DUAL-AUDIO.md`](DT510-USB-DUAL-AUDIO.md) — gadget support **stays in the image**; enable/bind for simulation or leave stopped for real codec use. **`dt510-usb-dual-audio-autostart`** only toggles **boot autostart** (optional remove for codec-first boots).

**SE050:** [`docs/DT510-SE050.md`](DT510-SE050.md) — **I2C4 @ `0x48`**, SoC balls **D13/E13** (Michael 2026-07); **not** SAI1_RXD2/RXD3. Matches OpTEE **`I2C_BUS=3`** / Sentai.

**Serial debug UART (Linux console):** DT510 DTS includes **`imx8mm-evkb.dts` → `imx8mm-evk.dtsi`**, which sets **`chosen { stdout-path = &uart2; }`** and **`&uart2`** pinctrl (**`UART2_RXD` / `UART2_TXD`** only). Linux therefore exposes the primary serial console as **`/dev/ttymxc1`** at **`0x30890000`**, matching **`console=ttymxc1,115200`** and **`earlycon=ec_imx6q,0x30890000`** in Foundries **`bootargs`** / **`fw_printenv`**. **`serial-getty@ttymxc1`** is expected once booted.

If you see **no output on a USB–UART adapter**, first confirm you are on the **SoC UART2 debug header**, **115200 8N1**, TX/RX crossed + GND — **not** **`&uart4`** (**MCXC144 MCU** link → **`ttymxc3`** in DTS comments). Mixing those ports is the common lab mistake.

**`SERIAL_CONSOLES = "115200:ttyUSBConsole"`** in **`imx8mm-jaguar-dt510.conf`** only adds a **udev symlink** for a host-side **FTDI (0403:6001)** when that device appears on the USB bus; it does **not** replace **`ttymxc1`** when **`console=ttymxc1`** is on the kernel cmdline (systemd still instantiates **`serial-getty@ttymxc1`**).

**U-Boot:** **`bootcmd`** programs UART4 RDC then **`source 0x44800000`** (Foundries script). Lack of **pre-Linux** spam on serial is usually SPL/U‑Boot build defaults, not missing **`console=`** in Linux — compare with a second adapter on UART2 during power-on.

**Lab note (2026-05):** A stretch where serial appeared “dead” was traced to **bench/hardware** (adapter/header/wiring), **not** DTS or cmdline; after HW correction, **UART2 / `ttymxc1`** console matches this stack end-to-end.

---

## 4. Guiding principles

1. **SSOT:** Pinout / BOM decisions follow the Google Doc unless superseded by a documented schematic change.
2. **One change vector per step:** Prefer small PRs/commits that can be reverted and bisected.
3. **Boot first:** Avoid large simultaneous changes to pinctrl, clock parents, and built-in kernel options.
4. **Prefer `=m`:** For new drivers, prefer modules until the integration is proven, where the kernel policy allows.
5. **DT before `CONFIG`:** Add or adjust nodes with correct `compatible` and `reg`; then enable **`CONFIG_*`** via existing fragment layout under `recipes-kernel/linux/linux-lmp-fslc-imx/imx8mm-jaguar-dt510/`.
6. **DT510 SSOT overrides Sentai inheritance:** The board DTS builds on **`imx8mm-evk`** and has historically shared snippets with **`imx8mm-jaguar-sentai.dts`**. Where the **DT510 hardware Google Doc / schematic** disagrees with something carried over from Sentai or EVK, **DT510 wins** — drop or replace inherited **gpio-hogs**, duplicate GPIO claims, or placeholders (e.g. TAS2563 **CODEC_SD#** vs `tas2563` **`reset-gpios`**) after review.

---

## 5. Phased work plan (priority × risk)

Work **in order** within each tier unless a dependency forces otherwise.

### Tier A — Do first (high value, low boot risk)

| ID | Task | Notes |
|----|------|--------|
| A1 | **Single DTS source** | **Done:** `linux-lmp-fslc-imx/imx8mm-jaguar-dt510.dts` → symlink to `lmp-device-tree/imx8mm-jaguar-dt510.dts` (canonical). |
| A2 | **SSOT header in DTS** | **Done:** Comment block after NXP copyright in canonical DTS (SSOT pointer, symlink note, plan + reference folder). |
| A3 | **Audit spreadsheet / checklist** | **Done:** [`docs/DT510-HARDWARE-AUDIT-CHECKLIST.md`](DT510-HARDWARE-AUDIT-CHECKLIST.md) — SSOT blocks vs BSP; update as doc/hardware changes. |
| A4 | **Placeholder nodes** | **Done:** `&i2c3` — **`bq25792@6b` enabled (Tier B1)**; `lt9611@39` **enabled (Tier C3, build 718)**. **SE050:** same as **Sentai** — **no** SE050 child in Jaguar DTS; **OpTEE** + **`se05x`** / **`SE05X_OEFID`** (see [`DT510-SE050.md`](DT510-SE050.md)). Optional explicit **`&i2c4` / `se050@48`** in kernel DT is **not** required for parity with Sentai — **Tier B4** if you want Linux-visible node. |

**Tier A — status:** **Complete** on `main` (software + interim lab smoke: factory images boot, OTA/SSH, DTS intent). **Full validation** (BOM/schematic, per-block electrical test, SSOT sign-off) is **queued for prototype hardware** — use §9 and Tier **B/C** when boards land. Git tag: **`dt510-tier-a-test-1`** (annotated, points at BSP `main` at tag time).

### Tier B — Medium priority (important features, moderate risk)

| ID | Task | Notes |
|----|------|--------|
| B1 | **BQ25792** (charger, I2C3 `0x6B`, `CHGR_INT#`) | **Done (DT + lab path):** `battery-dt510` + `bq25792@6b` **okay**. **Kernel:** when **`bq25792-charger`** is enabled, **`linux-lmp-fslc-imx`** applies **0010–0024** (BQ25703A stack + mainline **`ti,bq25703a.yaml`** import + Patchew **v6** BQ25792 series). **`git am`** verified on **`Freescale/linux-fslc`** tip **`97812d71`** (re-verify if **`SRCREV_machine`** differs). **CHGR_INT#** in DTS (GPIO4_IO9). Lab: **`i2c-dev`** + **`i2c-2`**. Factory kernel identity: **`bitbake -e linux-lmp-fslc-imx \| grep SRCREV`**. See issue **#3**. |
| B2 | **Digital I/O** (GPIO1 per doc) | **Done (mux + pad split):** **`pinctrl_gpio1_dio_in`** (GPIO1_IO0/1/4/5 → DI) / **`pinctrl_gpio1_dio_out`** (IO6–9 → DO); EVK clashes disabled. **`SW_PAD_CTL`:** DI **`0x010`** (**`IMX8MM_PAD_GPIO_DIO_INPUT_NOPULL`** — **`PE`** off, min **`DSE`**, fast slew — no internal pull); DO **`0x116`** (**`GPIO_STD`** — internal pull-down + **`DSE_X6`**). **`imx8mm-sw_pad_ctl.h`** / **`imx8mm-sw_pad_ctl-fields.h`**. **`dt510-digital-io`:** **`dt510-dio-toggle-outputs`**, **`dt510-dio-poll-inputs`**, **`libgpiod-tools`**. **Lab 2026-05-08:** **DO** + **DI** validated on target (**O.H.**). |
| B3 | **CP2108** (U13 quad USB‑UART / `cp210x`) | **Validated (lab 2026-05-16, Michael):** **[0],[1]** RS‑232 and **[2],[3]** RS‑485 working on bench; RS‑485 **`GPIO.10`/`GPIO.14` DE** with NVM **`EnhancedFxn_IFC2/3 = 0x0c`** (**`cp2108-set-portconfig --rs485-de-invert`**); DE high on TX confirmed (scope). **`cp2108-get/set-portconfig`** + **`rs485_tx_bytes`** in **`board-scripts`**. **Production:** one-time NVM per unit — checklist § CP2108; alt. **[AN721](https://www.silabs.com/documents/public/application-notes/AN721.pdf)** / Xpress. SoC **`QUART_RES#`**: **SAI1_RXD3 / AF17 → GPIO4_IO5** (not I2C4). |
| B4 | **SE050** (I2C4 `0x48`, SoC **D13/E13**) | **Done (doc):** OpTEE + **`se05x`**; pin table in [`DT510-SE050.md`](DT510-SE050.md). |

### Tier C — Higher effort / higher risk (schedule + validate on hardware)

| ID | Task | Notes |
|----|------|--------|
| C1 | **Ethernet — `&fec1` + KSZ9896** | **Phase 1 (prove hardware):** single CPU netdev, **`&fec1` + `fixed-link`**, **no** DSA, **no** I²C switch node — in-tree **`microchip,ksz9896`** DSA uses **I²C/SPI** regmap, not MIIM as full switch management for this product’s strap; see [`docs/DT510-ETHERNET-KSZ9896.md`](DT510-ETHERNET-KSZ9896.md) (*Phased plan* + *Simple bring-up*). RGMII pinctrl = **SSOT / board (Ollie)**, not EVK, unless schematics match EVK ENET. **Future:** I²C/SPI strap + DSA or richer switch control when the product needs per-port / VLAN / manageability; incremental bring-up, risk of boot hang if MDIO/PHY wrong — validate link before “full” bridge features. |
| C2 | **Audio vs SSOT** | **TAS6424 — working (kernel + userspace “Tannoy” ALSA; lab):** **`alsa-state`** [`docs/DT510-TAS6424-TANNOY-ALSA.md`](DT510-TAS6424-TANNOY-ALSA.md) — **`pcm`/`ctl` `tannoys`**, IEC **`tannoy_slot2`/`slot3`**, **`tannoy_both_*`**, **`tas6424-init`**. **`TAS6422`** (2‑ch) later: move PCM **`ttable`** from **IEC 2–3 → 0–1** (`slot0`/`slot1`). **TAS2563 (driver speaker):** **`driver_speaker`/`drivers`/`driver_slot`/`driver_out`**, **`tas2563-init`** [**`DT510-TAS2563-DRIVER-SPEAKER-ALSA.md`**](DT510-TAS2563-DRIVER-SPEAKER-ALSA.md). **TAA5412‑Q1 (Driver Mic):** **`driver_mic`** (**capture-only**) [**`DT510-TAA5412-DRIVER-MIC-ALSA.md`**](DT510-TAA5412-DRIVER-MIC-ALSA.md) — needs **`taa5412`** **`MACHINE_FEATURES`** + TI **firmware** + **`&micfil` off**. **TAC5301-Q1 (analog loop / aux):** **`audio_loop`** (playback), **`aux`** (capture — **asym** aliases) [**`DT510-TAC5301-AUDIO-LOOP-ALSA.md`**](DT510-TAC5301-AUDIO-LOOP-ALSA.md). DTS: **`pinctrl_sai1_tas6424`**, **`&sai1`**, **`sound-tas6424`** / **`tas6424-classd`**, **`tas6424@6a`**, **`tas6424_hi_rail`**, **`CONFIG_SND_SOC_TAS6424=m`**, **`sound-tas2563`** **`&sai3`**, **`sound-taa5412`** **`&sai5`**, **`sound-tac5301`** **`&sai6`**, **micfil** off. **Still to do (C2):** TAA5412 **lab + firmware** polish, optional TDM / extra TAC routing. **I2C2 `0x50`:** TAC5301. |
| C3 | **HDMI — LT9611** (I2C3 `0x39` 7-bit / `0x72` 8-bit) | **22 November, build 718:** U-Boot splash and G2D Weston working; Linux retains display state across takeover. Three sampled warm-reboot recordings found no blank, but Alex subsequently reports a possible handover black interval; investigation is deferred. Cold-power and broader regression qualification remain open. The prototype requires the 1 MΩ crystal repair. HDMI audio is unconnected. See [test-release limits](releases/dt510-hdmi-handover-test-1.md) and [HDMI integration notes](DT510-LT9611-HDMI.md). |
| C4 | **CAN — MCP2518xx on ECSPI2** | **DT510 has no XM125** (Sentai only). `&ecspi2` free for CAN bring-up when ready. |
| C5 | **GNSS** | **Lab 2026-05-05:** NEO-M9V + antenna — valid NMEA fix. **2026-05-18:** **NDTR container** path validated — **`/dev/gnss`** (CP2102N **`10c4:ea60`**, udev **`99-dt510-gnss.rules`**, BSP **`36f1b22`** / target **378**), **`onboard_gps = true`**, **38400**, Compose **`/dev/gnss`** (**`vix-apps` `6f1935a`**, containers **377**); engineering SSH **`status l`** shows lock with antenna. Reset/`gnss-res#` per DTS hog. See checklist + **`meta-subscriber-overrides/docs/DT510-HARDWARE-BRINGUP.md`**. |

#### Tier C3 — Exact LT9611 and display handover (updated 2026-11-22)

**Current test evidence:** build 718 passed three complete recorded warm reboots,
retaining the U-Boot AESL splash into G2D-accelerated Weston without observed
handover blanking or TV console. The LT9611 is enabled, not the UXC/UXD variant.
See [test-release identities and limits](releases/dt510-hdmi-handover-test-1.md)
and [current HDMI notes](DT510-LT9611-HDMI.md). Cold-power, suspend/resume and
broader GPIO/USB qualification remain open; HDMI audio is unconnected. Older
build-specific findings below are historical, not the current shipping state.
Alex subsequently reports a possible black interval during handover. It remains
an unresolved test-release limitation, with investigation deferred at his request.

Alex requested investigation of the specific **LT9611**, following Michael Hull's report that the chips had arrived, explicitly **not LT9611UXC or LT9611UXD**. Alex subsequently requested a DT510-only driver patch, then HDMI enablement, followed by the reviewed build/push workflow. Build 682 passed and reached Michael's designated development board. TV console video and 1080p60 with valid EDID were confirmed after driver rebind, but an earlier boot failed; repeatable boot/reboot operation and the underlying timing/state cause remain unresolved. (Briar helped draft this)

Build 688 is now the running baseline (`5.0.9-688-96`), and Alex confirmed
visible video after the live recovery described in the HDMI notes. This does not
close startup acceptance: EDID recovery alone did not make forced-modeset video
work. Keep startup initialization and playback modesetting as separate defects.
Do not edit boot arguments, BLS entries, `/boot/loader/uEnv.txt` or bootloader
environment for further diagnosis. The earlier live tracing boot edits preceded
a boot failure; the clean flash removed them. Current investigation uses scoped
live diagnostics and source analysis, not more speculative image builds.

**Historical source candidate (19 November):** Michael scoped a stopped crystal
on three failed starts; adding 1 MΩ across it gave three successful console
starts. This is reported hardware evidence, not hardware-design signoff.
Local cleanup retains genuine Linux fixes 0031–0035 and U-Boot HDMI support,
removes temporary experiments 0036–0044, and restores the prior I2C3/KSZ settings.
Image 698 contains the U-Boot driver and Linux console works, but its boot
partition lacks the splash bitmap. The local packaging fix adds that bitmap
to the existing OTA boot-firmware payload, with a bounded, verified load after
the common boot header resolves its deployment path. Native tests pass; these
source changes are not yet built or deployed. Boot arguments remain untouched.

The **HDMI** section of the [hardware specification](https://docs.google.com/document/d/1dlVcfW7SrOifR-rGjkJnVbnQBO4uU8HeS1MEfDmgcYE/edit) was read directly on 2026-11-16 and states:

| Item | Specification |
|------|---------------|
| Bridge | LT9611, I2C3 address `0x39` |
| Reset | `MX8MM_IOMUXC_SD1_STROBE_GPIO2_IO11`, `HDMI_RES#`, output from i.MX, **active-low** |
| Interrupt | `MX8MM_IOMUXC_SD1_DATA4_GPIO2_IO06`, `HDMI_INT`, input to i.MX, **active-high** |

The DTS matches those stated polarities: `reset-gpios = <&gpio2 11 GPIO_ACTIVE_LOW>` and `interrupts = <6 IRQ_TYPE_LEVEL_HIGH>`. Its compatible is `lontium,lt9611`, and the driver is now built in with `CONFIG_DRM_LONTIUM_LT9611=y`; do not substitute UXC/UXD support.

**Reset driver correction:** The manifest pins meta-lmp at `4dffdff79b4df49c683c9a7faea406595cb7e9ca`, whose `linux-lmp-fslc-imx_6.6.bb` selects Linux 6.6.52, `6.6-2.2.x-imx`, commit `e0f9e2afd4cff3f02d71891244b4aa5899dfc786`. That exact driver's `lt9611_reset()` writes logical `1`, `0`, `1`, leaving the documented active-low reset asserted. Patch `0031-drm-bridge-lt9611-fix-dt510-active-low-reset.patch` changes it to `0`, `1`, `0`: physical high, low, high with the existing 20/20/100 ms delays. GPIO acquisition stays `GPIOD_OUT_HIGH`, initially asserting reset while power is enabled. The recipe includes the patch only under `SRC_URI:append:imx8mm-jaguar-dt510`; other machine builds are unchanged. DTS retains `GPIO_ACTIVE_LOW`. This board-only correction must not be applied unconditionally to legacy boards describing reset as active-high. The correction is deployed in build 688 and visible playback is confirmed after live recovery; reliable automatic HDMI startup is still not established.

**Hardware confirmations relayed by Alex (2026-11-16):** Michael Hull confirms all four DSI data lanes connect to MIPI port A and that the power sequence is correct; Alex also relayed that RSTn is active-low. The HDMI audio interface is physically unconnected. The original wiring reports have now been supplemented by successful 1080p video testing on build 682, recorded in the Google hardware spec and [HDMI notes](DT510-LT9611-HDMI.md).

**Integration and checks (2026-11-16):** [DT510 HDMI notes](DT510-LT9611-HDMI.md) record patch 0032 for NXP connector ownership, probe-order/lifetime cleanup and active-high chip IRQ setup. Build 682 built/deployed patches 0031/0032 and demonstrated 1080p60 with a valid 256-byte EDID after recovery. Local patch 0033 preserves the configured I2C address during sleep; all three apply strictly to the pinned kernel and pass focused native regression, but 0033 is not yet deployed. Native tests simulate register/host logic, not kernel boots. The enabled DT compiles with only inherited duplicate PCIe/SNVS unit-address warnings. The original boot EDID issue remains open.

**Positioning and diagnostics:** Michael confirmed the apparent console clipping was TV overscan; disabling it made the image "perfect". Do not compensate by changing board timing or framebuffer offsets. The next candidate includes the manual overscan pattern/console-edge test and silent GStreamer KMS/MP4/H.264 playback dependencies. These additions are not yet deployed. The 720p60 switch on build 682 produced black video despite KMS acceptance; it is not a pass.

Remaining acceptance: publish/build/deploy the reviewed next candidate, confirm its final configuration/packages, then test sleep/re-enable, cold/warm boot, hot-plug, native 720p/1080p geometry, full-console edge characters and silent MP4 playback. Map the actual upstream 1.8 V supply and check reset/IRQ waveforms. Build 682 proves video operation but not startup reliability; no wired HDMI audio or 4K support is claimed.

#### Tier C2 — Scoped codec sequence (prototype hardware)

**Lab / product order (Ollie, issue #2):** **TAS6424** → **TAA5412** → **TAC5301** — do **not** enable all three in one DT PR without a working slice in between. **TAC5301** is explicitly **lowest priority** until the first two are stable.

**TAS6424 DAI format:** Use **I2S** for initial software and lab testing (`sound-tas6424` already sets `simple-audio-card,format = "i2s"`). **TDM / 4-channel** stays a follow-on with hardware SSOT and issue #2 — not required for the first bring-up pass.

**TAS6424 userspace ALSA (“Tannoy” naming — 2026‑05):** **`alsa-state`** ships **`/etc/asound.conf`** with **`pcm`/`ctl` `tannoys`** (kernel card id **`tas6424classd`**) plus route PCMs (**`tannoy_slot2`/`slot3`**, **`tannoy_both_mono`/`tannoy_both_lr`**, **`tannoy_all`** for lab) and systemd **`tas6424-init`** (lab **`-17.5dB`** via **`sset --`**; kernel **`0026`** rename + **`0027`** **`SOC_SINGLE`**). Reference: **`docs/DT510-TAS6424-TANNOY-ALSA.md`**.

**TAS2563 userspace ALSA (“driver speaker” — 2026‑05):** same **`asound.conf`** adds **`drivers`**, **`driver_speaker`**, **`driver_slot`** / **`driver_out`** IEC route helpers, systemd **`tas2563-init`** (card **`tas2563audio`**). **`docs/DT510-TAS2563-DRIVER-SPEAKER-ALSA.md`**.

**TAC5301‑Q1 userspace (analog loop / aux — 2026‑05):** **`audio_loop`** ( **`asym`** playback only) and **`aux`** (capture only) on card **`tac5301codec`**. **`docs/DT510-TAC5301-AUDIO-LOOP-ALSA.md`**.

**TAA5412‑Q1 userspace (“Driver Mic” — 2026‑05):** **`driver_mic`** (**`asym`**, **capture‑only**) on **`taa5412codec`** when the Mic card probes. **`docs/DT510-TAA5412-DRIVER-MIC-ALSA.md`**.

**IEC slot note for **`TAS6422E‑Q1`** (future 2‑ch):** Replumb **`asound.conf`** so the analogue pair rides **IEC indices 0 and 1**, not today’s **`tannoy_slot2`/`slot3`** (indices 2–3 on the 4‑open **`TAS6424`** PCM). Update **`tas6424-init`** (or tas6422 successor) and DTS/driver when swapping silicon — see **`docs/DT510-TAS6424-TANNOY-ALSA.md`** § Future.

**Test-release tag:** **`dt510-tier-c2-tannoy-test-1`** (annotated) — snapshot of **`main`** documenting Tier C2 TAS6424 + “Tannoy” userspace (**`alsa-state`** / IEC **2–3**); same scope as **`docs/DT510-TAS6424-TANNOY-ALSA.md`** and Tier C2 notes here (mirrors **`dt510-tier-a-test-1`** for Tier A).

| Step | Part | Bus | Audio link (SSOT / tool mux) | BSP focus |
|------|------|-----|------------------------------|-----------|
| 1 | **TAS6424** (class-D) | I2C2 `0x6A` | **SAI1** (+ SAI6 pins muxed via `pinctrl_sai1_tas6424`) | **Validated (BSP + lab)** — **`tannoy_*`** ALSA + **`tas6424-init`** (**[`DT510-TAS6424-TANNOY-ALSA.md`](DT510-TAS6424-TANNOY-ALSA.md)**); revisit rails/GPIO SSOT vs placeholder **`tas6424_hi_rail`**; TDM vs I2S if product revisits issue #2. |
| 2 | **TAA5412** (mic) | I2C2 `0x51` | **SAI5** | When **`taa5412`** feature + firmware OK: **`arecord -D driver_mic`** — [**`DT510-TAA5412-DRIVER-MIC-ALSA.md`**](DT510-TAA5412-DRIVER-MIC-ALSA.md); kernel backport **`CONFIG_SND_SOC_PCM6240`**, **`&micfil` disabled** |
| 3 | **TAC5301** (analog audio) | I2C2 `0x50` | Per SSOT (enable after **0x50** free — TCPC already removed) | Node + supplies/MCLK/`simple-audio-card` link; align with kernel `CONFIG_*` when driver story is clear. |

**TAA5412 — kernel driver status (investigated 2026-04-14)**

- **Step-by-step backport plan (phases, rollback, firmware):** [`docs/DT510-TAA5412-PCM6240-BACKPORT-PLAN.md`](DT510-TAA5412-PCM6240-BACKPORT-PLAN.md) (note: **PCM6240**, not PCM6420 — confirm part if unsure).
- **Factory / LmP kernel** is **`linux-lmp-fslc-imx`** → NXP **`linux-fslc`** at **`SRCREV_machine`** pinned by **meta-lmp** (e.g. **`e0f9e2afd4cff3f02d71891244b4aa5899dfc786`**, **`LINUX_VERSION ?= 6.6.52`**, branch **`6.6-2.2.x-imx`** on **`meta-lmp`** `4dffdff79b4df49c683c9a7faea406595cb7e9ca`).
- At that commit: **no** `sound/soc/codecs/pcm6240.c`; **no** `CONFIG_SND_SOC_PCM6240` / **`ti,taa5412`** in `sound/soc/codecs/Kconfig`.
- **Mainline** carries **`ti,taa5412`** in **`sound/soc/codecs/pcm6240.c`** from **Linux 6.10** onward (same file covers PCM6240 family devices).
- **Practical options:** (1) **Backport** pcm6240 + `Kconfig`/`Makefile` + DT binding from **mainline ≥ 6.10** into a **`linux-lmp-fslc-imx`** `.bbappend` patch series (review for merge conflicts with NXP delta); (2) **Advance** factory kernel to a revision that already includes pcm6240 (if/when NXP/imx ships it); (3) **Out-of-tree** module recipe until (1) or (2). **Do not** enable the codec in DT for production until one path is chosen and probe is verified.

**Cross-links:** [`DT510-HARDWARE-AUDIT-CHECKLIST.md`](DT510-HARDWARE-AUDIT-CHECKLIST.md) table rows; **I2C2** also carries **TAS2563** @ `0x4C` (already enabled).

### Tier D — Defer / careful batching

| ID | Task | Notes |
|----|------|--------|
| D1 | **Wide pinctrl / hog rewrites** | e.g. pins shared between HDMI int, Wi‑Fi wake, etc. — **only** with schematic sign-off. |
| D2 | **Bulk built-in `CONFIG_*` changes** | Prefer incremental fragments and test images between steps. |

---

## 6. DTS duplication — action item

**Status:** **Implemented (2026-04-13).** Canonical: `recipes-bsp/device-tree/lmp-device-tree/imx8mm-jaguar-dt510.dts`. Kernel recipe: `recipes-kernel/linux/linux-lmp-fslc-imx/imx8mm-jaguar-dt510.dts` → relative symlink to the canonical file.

**Verify on next build:** `bitbake virtual/kernel` / `lmp-device-tree` unpack the symlink correctly; `dtc` / image still contains expected `imx8mm-jaguar-dt510.dtb`.

**Clones:** Windows checkouts without symlink support may need `git config core.symlinks true` or WSL; Linux/macOS are fine.

---

## 7. Known spec ↔ BSP gaps (from first-pass review)

Use [**`DT510-HARDWARE-AUDIT-CHECKLIST.md`**](DT510-HARDWARE-AUDIT-CHECKLIST.md) as the live table; §7 is a short summary.

| Area | SSOT (doc) | BSP today (summary) |
|------|------------|---------------------|
| Driver speaker | TAS2563 @ `0x4C`, SAI3 | Present |
| Analog / mic / class-D | TAC5301, TAA5412, TAS6424, TAS2563 on I2C2 + SAI5/6/1/3 | **TAS6424 / SAI1** (**`tas6424-classd`**). **TAS2563 / SAI3** (**`tas2563-audio`**): [`DT510-TAS2563-DRIVER-SPEAKER-ALSA.md`](DT510-TAS2563-DRIVER-SPEAKER-ALSA.md). **TAC5301 / SAI6** (**`tac5301-codec`**): [`DT510-TAC5301-AUDIO-LOOP-ALSA.md`](DT510-TAC5301-AUDIO-LOOP-ALSA.md). **TAA5412 / SAI5** (**`taa5412-codec`** — Driver Mic): [`DT510-TAA5412-DRIVER-MIC-ALSA.md`](DT510-TAA5412-DRIVER-MIC-ALSA.md). **Userspace (“Tannoy”):** [`DT510-TAS6424-TANNOY-ALSA.md`](DT510-TAS6424-TANNOY-ALSA.md). Tier C2 follow-on: levels / firmware / TDM. |
| I2C `0x50` | TAC5301 | **TCPC node removed** from DT510 DTS — address free for TAC5301 when Tier C2 enables it |
| Charger | BQ25792 @ `0x6B` | **DT enabled** — kernel charger driver pending suitable upstream/kernel version |
| HDMI | LT9611 (`0x72` 8-bit → `0x39` 7-bit) | **Build 718 deployed/tested:** U-Boot splash, retained Linux display and accelerated Weston. Alex reports a possible residual handover blackout; deferred investigation and qualification remain open. HDMI audio unconnected |
| Ethernet | KSZ9896 RGMII | `fec1` disabled |
| SE050 | I2C4 `0x48` | **OpTEE/Sentai-aligned** — see [`DT510-SE050.md`](DT510-SE050.md); optional explicit DT child |
| CAN | MCP2518xx, ECSPI2 | `&ecspi2` disabled — enable for CAN (no XM125 on DT510) |
| GNSS | NEO-M9V | UART NMEA + reset in DTS; **lab 2026-05-05:** satellite lock confirmed with antenna |

---

## 8. Execution rhythm (how we work together)

1. **Kickoff:** Confirm SSOT revision (append date to §2 or errata below).
2. **Per slice:** Pick one Tier A/B item → DT + fragment + `defconfig`/fragment → build → **boot smoke test** → merge.
3. **Reviews:** BSP PRs reference this doc section ID (e.g. “B1”) and the Google Doc section if applicable.
4. **Errata:** Log schematic/doc corrections here before re-editing DTS.

### Errata / revisions (fill in)

| Date | Change |
|------|--------|
| 2026-05-16 | **Stakeholder report:** [`DT510-BRINGUP-STATUS-REPORT.md`](DT510-BRINGUP-STATUS-REPORT.md) — Vix-facing timeline, validated vs remaining work; links from plan §1. |
| 2026-05-06 | **Tier C2 — TAS6424 (“Tannoy” ALSA):** **`alsa-state`** **`/etc/asound.conf`** + **`tas6424-init`** (**`tannoys`**, **`tannoy_slot2`/`slot3`**, **`tannoy_both_*`**). Doc: **`docs/DT510-TAS6424-TANNOY-ALSA.md`**. Checklist / I²C status **validated** for class-D userspace path. **Future `TAS6422E-Q1`:** replumb IEC to **`slot0`/`slot1`** (vs today’s **`slot2`/`slot3`**). **Annotated tag:** **`dt510-tier-c2-tannoy-test-1`** (Tier C2 doc snapshot). |
| 2026-05-08 | **Digital I/O:** **`pinctrl_gpio1_dio_in`/`_out`** — DI **`SW_PAD`** **`0x010`** (**PE** disabled, **`DSE_X1`**, no SoC bias); DO **`0x116`** (**`GPIO_STD`**). Scripts **`dt510-dio-toggle-outputs`**, **`dt510-dio-poll-inputs`**. RM bit decode: **`imx8mm-sw_pad_ctl-fields.h`**. **Lab:** **O.H.** confirmed **DO** + **DI** (GPIO inputs) on target. See **`DT510-HARDWARE-AUDIT-CHECKLIST.md`** / **`meta-subscriber-overrides/docs/DT510-HARDWARE-BRINGUP.md`**. |
| 2026-05-07 | **Serial console:** Confirmed **working** on bench after **hardware** repair; BSP **`stdout-path` / `ttymxc1`** unchanged. |
| 2026-05-06 | **Serial console:** Documented UART2/`ttymxc1` vs UART4 MCU (`ttymxc3`), **`chosen.stdout-path`**, **`SERIAL_CONSOLES` ↔ FTDI symlink — lab SSH checks showed Linux printk + getty on **`ttymxc1`** unchanged; “no serial” triage is usually **wrong header / baud / wiring**. |
| 2026-05-06 | **Cellular:** ModemManager **`mmcli`** on lab DT510 — LTE modem + **SIM recognised** (primary SIM active, IMSI/operator readable post-reboot); checklist row + DTS bring-up note updated. Bearer/data **TBD**. |
| 2026-05-19 | **Cellular:** **External cellular modem connectivity verified** on lab DT510 (modem, SIM, **data**). Checklist + **`DT510-BRINGUP-STATUS-REPORT.md`** updated — not only SIM detect. |
| 2026-05-18 | **Tier C5 / GNSS (apps):** **`vix-ndtr`** + **`/dev/gnss`** validated on bench — CP2102N udev (**`36f1b22`**), containers **377** / **`vix-apps` `6f1935a`**, engineering terminal **`status l`** navigation lock with antenna. |
| 2026-05-05 | **Tier C5 / GNSS:** NEO-M9V validated on bench — NMEA indicates valid fix with antenna; checklist + DTS bring-up comment updated. |
| 2026-04-13 | Tier A3 audit checklist; A4 I2C3 placeholders; plan §3/§7 synced. |
| 2026-04-13 | Linked §2 to **Sentai vs DT510** clarification in `DT510-HARDWARE-AUDIT-CHECKLIST.md` (issue #2 / product questions). |
| 2026-04-13 | DT510: **removed** `tcpc@50` from DTS; **`stusb4500`** from `MACHINE_FEATURES` (no TCPC / STUSB4500 on board per Ollie). Docs + `production-test.sh` + `stusb4500-nvm` bbappend aligned. |
| 2026-04-13 | **Tier B1:** `battery-dt510` + `bq25792@6b` enabled in DTS; CHGR_INT# + in-tree kernel driver **TBD**. |
| 2026-04-13 | **Tier C2 step 1:** TAS6424 — `&sai1` + SSOT `pinctrl_sai1_tas6424`; `tas6424@6a` **disabled** pending supplies/GPIO; micfil off; **`MACHINE_FEATURES` `tas6424`** gates `tas6424-audio-codec.cfg` (same pattern as **`tas2562`**). |
| 2026-04-13 | **Tier C2 step 2:** TAS6424 — `sound-tas6424` + **`tas6424@6a` okay**; **`tas6424_hi_rail`** placeholder (12V) for vbat+pvdd; **`tas6424-audio-codec.cfg`** uses active `CONFIG_SND_SOC_TAS6424=m` (not commented). |
| 2026-04-13 | **Verification:** Documented **software-first vs prototype lab** criteria (§9) — pre-prototype images prove **enablement in rootfs/DT/kernel**, not fitted-silicon discovery. |
| 2026-04-14 | **Tier C2 scope:** Documented codec order **TAS6424 → TAA5412 (SAI5, `0x51`) → TAC5301 (`0x50`, last)** for prototype bring-up; cross-links checklist. |
| 2026-04-14 | **TAA5412:** Confirmed **no `pcm6240` / `CONFIG_SND_SOC_PCM6240`** in **linux-fslc** @ LmP-pinned **`SRCREV`** (6.6.52); driver is **mainline ≥ 6.10** — backport, kernel advance, or out-of-tree (see plan §5 Tier C2). |
| 2026-04-14 | **DT510 `&i2c2`:** **`/delete-node/ tcpc@50;`** — drop EVK-inherited PTN5110 TCPC; frees **0x50** for TAC5301 per SSOT. |
| 2026-04-14 | **Factory / §3:** Documented **follow `meta-dynamicdevices-bsp` `main`** for build testing; **Tier C2:** lock **I2S** for initial TAS6424 test (TDM later). |
| 2026-04-14 | **Lab / §9:** BSP stack verified on **current lab DT510** (e.g. Foundries target **151**) — **interim** hardware, **not** final prototype BOM; full electrical sign-off when prototype boards land. |
| 2026-04-15 | **TAS2563 / §4:** Removed Sentai **`audio-shutdown-hog`** on **GPIO5_IO4** (**CODEC_SD#**); **`tas2563` `reset-gpios`** now sole owner — **DT510 SSOT** over Sentai inheritance. |
| 2026-04-15 | **DTS:** Removed unused **`pinctrl_pdm`** (SAI1 PDM mux) — **micfil** disabled; **TAS6424** owns SAI1; group was never referenced. |
| 2026-04-15 | **DTS / §4:** Removed Sentai **`xm125@52`** + **`pinctrl_xm125_radar`** — XM125 **Sentai-only** per SSOT; DT510 keeps **I2C3 `0x52`** free for other use if BOM allows. |
| 2026-04-15 | **Foundries #150 / USB:** **`/delete-node/ tcpc@50`** removed **`typec1_dr_sw`**; **`&usbotg1`** still had **`remote-endpoint = <&typec1_dr_sw>`** (imx8mm-evk.dtsi) → DTC **phandle_references** failure. Fix: **`&usbotg1`** **`/delete-node/ port;`** + **`/delete-property/ usb-role-switch`** for peripheral-only gadget. |
| 2026-04-14 | **Lab log / #10:** Logged @ohull456 **TAS6424** input (always-on rails; **AMP_STBY#** / **AMP_MUTE#** pending ball→GPIO); **I2C3** GPIOs for charger/HDMI **deferred**. |
| *earlier* | Initial plan from engineering review. |
| 2026-04-14 | **A4 / SE050:** Aligned with **Sentai** — neither DTS adds an SE050 node; **OpTEE** handles I²C. Removed incorrect “wait for `&i2c4` in DT” gate for A4; optional DT child stays **B4** / [`DT510-SE050.md`](DT510-SE050.md). |
| 2026-04-14 | **Tier A:** Marked **complete**; interim lab validation done — **prototype hardware** is the next gate for full electrical/SSOT testing. Annotated tag **`dt510-tier-a-test-1`**. |
| 2026-04-14 | **Tier B:** BQ25792 kernel **cfg** notes; **GPIO1_IO0–9** pinmux + disabled clashing EVK nodes (**`ir_recv`**, **`reg_pcie0`**, **`backlight`**); CP2108/SE050 documentation in DTS + plan. |

---

## 9. Boot & regression checklist (minimal)

After each BSP change set:

- [ ] Image builds (`lmp-factory-image` or agreed target).
- [ ] Board boots to userspace / SSH or serial console.
- [ ] `dmesg` — no new critical probe failures on **unchanged** peripherals.
- [ ] If audio/USB/Wi‑Fi touched: run existing **DT510 smoke** (team script or manual) as available.

### Verification phases — software enablement vs prototype hardware

Use the right bar for the board you are flashing:

**Before the new prototype hardware is available** (interim boards, EVK-derived bring-up, or images exercised without fitted silicon), validate **software readiness** — not whether parts respond on the bus:

**Status (2026-04):** The BSP changes to date (Sentai tidyups, TCPC/USB gadget path, codec/DT alignment) have been **validated on current lab hardware** — boot, OSTree, SSH, live DT, and key drivers as checked — but that hardware is **not** the **final prototype BOM** yet. Treat this as **software + interim electrical** confidence; **re-run checklist and SSOT review** when prototype boards are available (pinmux, rails, fitted vs disabled nodes).

- **Image / machine:** Correct Foundries factory, machine, tag, and build number (e.g. `IMAGE_VERSION` / `os-release`); DT **`compatible`** includes **`fsl,imx8mm-jaguar-dt510`**.
- **Kernel:** Expected **`CONFIG_*`** and **`.ko`** modules under `/lib/modules/$(uname -r)/` for the BSP fragments you added (codecs, gadget, I²C/SAI as applicable). Use `zcat /proc/config.gz` and module paths when available.
- **Device tree shipped:** The booted DTB matches the **canonical DTS intent** (nodes, `status`, disabled blocks). **Success = boot to userspace without fatal DT errors** — **do not require** I²C devices to appear, drivers to bind to real chips, or ALSA playback.
- **Userspace / distro:** Recipes, systemd units, and **`MACHINE_FEATURES`**-gated behaviour as designed.

**After prototype hardware is in the lab**, add **electrical validation**: bus scans, ALSA cards and audio path, charger / power, and targeted `dmesg` review for probe failures.

**Note:** DT510 includes **`freescale/imx8mm-evk.dts`**. Interim units may still show **EVK-inherited** peripherals in DT or on buses. **Do not** treat “component not found on the bench” as a failed BSP merge unless the goal of that milestone was lab proof — distinguish **software delivered in the image** from **silicon present on the PCB**.

---

## 10. Owners & contacts

| Role | Name | Notes |
|------|------|--------|
| Hardware SSOT | Ollie Hull | Pinout / schematic clarifications; **lab verification** on DT510 hardware |
| BSP / DT | Alex Lennon | `meta-dynamicdevices-bsp`; implements changes and **posts handoff** on the tracking issue |
| Factory / apps | *assign* | `vixdt` / containers as needed |

---

## 11. Keeping the tracking issue up to date (BSP ↔ lab)

**Tracking issue:** [DynamicDevices/meta-dynamicdevices-bsp#2](https://github.com/DynamicDevices/meta-dynamicdevices-bsp/issues/2)

Use that issue as the **running thread** for “what landed” and “what was verified on hardware.” This markdown file stays the **structured plan**; the issue holds **time-ordered** handoffs and results so nothing relies on chat memory.

### Roles

| Who | Responsibility |
|-----|----------------|
| **Alex (BSP)** | After each meaningful change (or stack of small commits): add an **Implementation** comment on #2 (use template below). Link the **PR or commit SHA** and name the **tier ID** (e.g. A1). Flash/build instructions if non-obvious. |
| **Ollie (lab)** | When a build is available, run **agreed checks** on the DT510 in the hardware lab and add a **Lab result** reply on **the same thread** (template below). Note **PASS / FAIL / PARTIAL**, anomalies, and whether the pinout doc needs errata. |

### Cadence (lightweight)

1. **Implement** → merge to `main` (or share a PR build for early test).
2. **Comment on #2** (Implementation) — same day.
3. **Ollie tests** when the image is on the bench — **Lab result** comment.
4. **Update this doc** (PR): errata (§8), **lab log** (below), or tier notes — so the repo stays auditable.

### Comment template — Implementation (Alex)

Paste into [#2](https://github.com/DynamicDevices/meta-dynamicdevices-bsp/issues/2):

```text
### Implementation — [Tier XX] short title

- **Commit / PR:** `<sha>` / `#<pr>`
- **Scope:** (1–3 bullets: what changed in DT / kernel / recipes)
- **Image / artifact:** (e.g. Foundries build #, local WIC path, OTA target — whatever Ollie should flash)
- **Please verify in lab:**
  - [ ] Boot / serial or SSH
  - [ ] (specific checks for this change, e.g. `i2cdetect`, interface up, audio path)
- **Risks if any:** (regressions to watch)
```

### Comment template — Lab result (Ollie)

Reply under the matching Implementation thread (or quote it):

```text
### Lab result — [same Tier / title]

- **Build tested:** `<how identified — commit/sha/build #>`
- **Outcome:** PASS | FAIL | PARTIAL
- **Notes:** (what worked, what failed, `dmesg` snippets if useful)
- **Pinout doc / schematic:** OK | needs errata — (details)
```

### Lab verification log (update via PR to this file)

| Date | Tier | Commit / ref | Summary | Lab outcome |
|------|------|--------------|---------|-------------|
| 2026-04-14 | **B** | `1062677` | GPIO1 DIO pinmux; EVK **ir_recv** / **reg_pcie0** / **backlight** off; **bq25792-charger.cfg** kernel notes. | Prototype: validate mux + **CHGR_INT#** when SSOT ready. |
| 2026-04-14 | **A (complete)** | **`dt510-tier-a-test-1`** → `main` @ tag | **A1–A4** done; Sentai parity + DT cleanup; SE050 via OpTEE like Sentai. | Interim HW: PASS smoke (boot/SSH/DT). **Prototype BOM:** full test **pending** new boards. |
| 2026-04-14 | C2 / HW | [#2](https://github.com/DynamicDevices/meta-dynamicdevices-bsp/issues/2) @ohull456 | **TAS6424:** rails always-on (no SW sequencing); **AMP_STBY#** / **AMP_MUTE#** high for run, no pulls, no other use; **ball→GPIO TBD** for DTS. **I2C3** charger/HDMI GPIOs deferred (low pri). | N/A lab until GPIO mapping + prototype bench. |
| 2026-04-13 | A1–A2 | `d78fe3b` | Single DTS symlink + SSOT header; no hardware change. | N/A — confirm next image builds / boots unchanged. |
| 2026-04-13 | A3–A4 | `66d5c1f` | Audit checklist + disabled `bq25792` / `lt9611` placeholders on `&i2c3`. | Expect boot unchanged; `i2cdetect` may show `6b` / `39` if bus scanned. |

### Tips

- **One Implementation comment per “testable slice”** — avoids Ollie guessing what changed.
- If a change is **software-only** (no lab needed), say so in the Implementation comment and still log “N/A lab” in the table when you update the doc.
- For **FAIL**, open a **sub-issue** or reply with `@mention` only if you need a follow-up fix; keep #2 as the parent tracker.

---

*Last updated: 2026-05-06 — B2 GPIO1 DIO: **`GPIO_DEFAULT`** pad recipe + external pull-ups (doc / bring-up / checklist). 2026-04-14 — Tier B implemented (BQ25792 cfg notes, GPIO1 DIO mux, EVK disables, doc).*
