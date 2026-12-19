#!/bin/bash
#
# DT510 (i.MX8MM Jaguar DT510) production test — manufacturing line.
# Invoked via /usr/sbin/production-test.sh (machine dispatcher).
#
#  sudo production-test.sh [--ignore-container-errors]
#
# 0.4: GNSS (11) — NMEA required; fix optional (report UTC time or WARNING).
# 0.3: RS-232 cross-port loopback (8) — manufacturing fixture RS232_1 ↔ RS232_2.
# 0.2: assert real hardware evidence per step, not just operator [y/N]:
#      - Ethernet (6) hard-checks the KSZ9896 switch (dt510-ksz9896-check.sh) and
#        pings strictly via the Ethernet egress port (no Wi-Fi fallback masking).
#      - DIO (3) fails if inputs never change; RS-485 (9) fails on echo mismatch.
#      - Mic/cabin capture asserts non-silent PCM (dead codec); BLE asserts a
#        powered controller enumerates.
#
set -euo pipefail

VERSION=0.4
IGNORE_CONTAINER_ERRORS=0
BSP_SHARE="${BOARD_SCRIPTS_SHARE:-/usr/share/board-scripts}"
FACTORY_FEATURES="${FACTORY_FEATURES_FILE:-/usr/share/dynamicdevices/factory-features}"
PING_TARGET="${PRODUCTION_TEST_PING_TARGET:-8.8.8.8}"
WIFI_CON="${PRODUCTION_TEST_WIFI_CON:-VixProduction}"
PLAY_WAV="${BSP_SHARE}/board-testing-now-starting-up-stereo-48k.wav"
DONE_WAV="${BSP_SHARE}/tests-all-completed-stereo-48k.wav"
FALLBACK_WAV="/usr/share/sounds/alsa/Front_Left.wav"
LOG=""

# V2 retains the parent's test sequence and ALSA aliases, but not its component
# names. Match a whole NUL-separated compatible token: v2 also lists the parent.
set_board_component_labels() {
	local compatible_file=${1:-/proc/device-tree/compatible}
	DRIVER_MIC_CODEC=TAA5412
	RADIO_MODULE=MAYA-W2/IW612
	if [[ -r "$compatible_file" ]] &&
		tr '\0' '\n' <"$compatible_file" | grep -Fxq 'fsl,imx8mm-jaguar-dt510-v2'; then
		DRIVER_MIC_CODEC=TAC5212
		RADIO_MODULE=MAYA-W266/IW611
	fi
}

set_board_component_labels

while [[ $# -gt 0 ]]; do
	case $1 in
	--ignore-container-errors)
		IGNORE_CONTAINER_ERRORS=1
		shift
		;;
	-h | --help)
		echo "Usage: production-test.sh [--ignore-container-errors]"
		exit 0
		;;
	*)
		echo "Unknown option: $1" >&2
		exit 1
		;;
	esac
done

fail() {
	echo "TEST FAILED: $*" >&2
	exit 1
}

has_factory_feature() {
	[ -f "$FACTORY_FEATURES" ] && grep -qx "$1" "$FACTORY_FEATURES"
}

confirm_yes() {
	local prompt=$1
	local response
	read -r -p "${prompt} [y/N] " response
	[[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]] || fail "operator declined: ${prompt}"
}

step_optional() {
	local prompt=$1
	local response
	read -r -p "${prompt} [y/N] " response
	[[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]
}

init_log() {
	local log_dir="/var/log"
	LOG="${log_dir}/production-test-$(date +%Y%m%d-%H%M%S).log"
	: >"$LOG"
	exec > >(tee -a "$LOG") 2>&1
	echo "Production test log: $LOG"
}

require_root() {
	[ "$EUID" -eq 0 ] || fail "run as root: sudo production-test.sh"
}

playback_wav() {
	local wav=$1
	local dev=${2:-default}
	if [ ! -f "$wav" ]; then
		wav=$FALLBACK_WAV
	fi
	[ -f "$wav" ] || fail "no playback WAV (tried ${BSP_SHARE} and ${FALLBACK_WAV})"
	aplay -q -D "$dev" "$wav"
}

# A live capture codec produces dithered (non-zero) samples; a dead one yields
# pure silence (all-zero PCM). Skip the 44-byte WAV header, then look for any
# non-zero payload byte. Catches a dead mic/loop codec even if the operator is
# unsure whether they heard the playback. Returns 0 if the capture has signal.
capture_has_signal() {
	local f=$1 nz
	[ -s "$f" ] || return 1
	nz=$(tail -c +45 "$f" 2>/dev/null | tr -d '\000' | wc -c)
	[ "${nz:-0}" -gt 0 ]
}

stop_vix_apps() {
	echo "Stopping vix-apps containers (Foundries registration check)..."
	local names failed=0
	names=$(docker ps --format '{{.Names}}' 2>/dev/null | grep -E '^vix-apps-' || true)
	if [ -z "$names" ]; then
		if [ "$IGNORE_CONTAINER_ERRORS" -eq 1 ]; then
			echo "DEBUG: no vix-apps containers running (--ignore-container-errors)"
			return 0
		fi
		fail "no vix-apps containers running — unit may not have registered with Foundries"
	fi
	for n in $names; do
		if [ "$IGNORE_CONTAINER_ERRORS" -eq 1 ]; then
			docker stop "$n" 2>/dev/null || true
		else
			docker stop "$n" || failed=1
		fi
	done
	if [ "$failed" -ne 0 ]; then
		fail "failed to stop vix-apps containers — use --ignore-container-errors to debug"
	fi
}

ensure_cp2108_nvm() {
	command -v cp2108-get-portconfig >/dev/null 2>&1 || {
		echo "(2) CP2108 NVM — skipped (cp2108-usb-serial tools not installed)"
		return 0
	}
	if cp2108-get-portconfig --quiet-text 2>/dev/null | grep -qE 'EnhancedFxn_IFC[23].*raw=0x0c'; then
		echo "(2) CP2108 NVM already programmed (IFC2/3 = 0x0c)"
		return 0
	fi
	echo "(2) CP2108 NVM needs programming for RS-485 (IFC2/3 → 0x0c)"
	if ! step_optional "Program CP2108 NVM now?"; then
		fail "CP2108 NVM not programmed"
	fi
	cp2108-get-portconfig >"/tmp/cp2108-nvm-before.txt" || true
	cp2108-set-portconfig --rs485-de-invert -y --bus-reset
	cp2108-get-portconfig --quiet-text | grep -E '^--- IFC|raw=' || true
	confirm_yes "Did CP2108 programming complete successfully?"
}

test_dio_loopback() {
	command -v dt510-dio-toggle-outputs >/dev/null 2>&1 || {
		echo "(3) DIO loopback — skipped (dt510-digital-io scripts not installed)"
		return 0
	}
	if ! step_optional "(3) Run DIO loopback test (fixture DO↔DI)?"; then
		fail "DIO test skipped by operator"
	fi
	echo "Ensure DO1–DO4 ↔ DI1–DI4 loopback fixture is connected."
	# Sample DI several times across the DO toggle window and require the inputs to
	# actually change. A stuck DI (dead GPIO / broken fixture) yields one constant
	# value — that is a hard fail, not a warning, so a dead DIO path can't slip past
	# on an over-eager operator "y".
	local samples="" s got=0
	dt510-dio-toggle-outputs 10 25 &
	local tpid=$!
	for _ in 1 2 3 4 5 6; do
		s=$(dt510-dio-poll-inputs --once 2>/dev/null | tail -1 || true)
		[ -n "$s" ] && {
			samples="${samples}${s}\n"
			got=$((got + 1))
		}
		sleep 0.4
	done
	wait "$tpid" 2>/dev/null || true
	echo "DI samples:"
	printf '%b' "$samples" | sed 's/^/  /'
	[ "$got" -ge 2 ] || fail "DIO poll returned no usable samples (dt510-dio-poll-inputs)"
	local distinct
	distinct=$(printf '%b' "$samples" | sort -u | grep -c .)
	if [ "$distinct" -lt 2 ]; then
		fail "DI lines never changed during DO toggle — loopback/GPIO fault or fixture not connected"
	fi
	confirm_yes "Did DI inputs follow DO toggle on the loopback fixture?"
}

driver_speaker_test() {
	local mixer=drivers dev=driver_speaker
	amixer -q -D "$mixer" cset name='ASI1 Sel' 1 2>/dev/null || true
	amixer -q -D "$mixer" cset name='Digital Volume Control' 100
	amixer -q -D "$mixer" cset name='Amp Gain Volume' 20
	timeout 1 aplay -q -D "$dev" -f S16_LE -r 48000 -c 2 -t raw /dev/zero 2>/dev/null || true
	playback_wav "$PLAY_WAV" "$dev"
	confirm_yes "Did you hear audio on the DRIVER cab speaker?"
}

tannoy_test() {
	local mixer=tannoys dev=tannoy_both_mono ch
	for n in 1 2 3 4; do
		for ch in "Tannoy CH${n}" "Speaker Driver CH${n}"; do
			if amixer -D "$mixer" sset "$ch" -- -17.5dB 2>/dev/null; then
				break
			fi
		done
	done
	playback_wav "$PLAY_WAV" "$dev"
	confirm_yes "Did you hear audio on the PASSENGER tannoy horns?"
}

driver_mic_test() {
	local rec=/tmp/dt510-prod-mic.wav
	if ! step_optional "Record 5s on driver_mic and play back on driver_speaker?"; then
		fail "driver mic test skipped"
	fi
	read -r -p "Press RETURN and speak toward the driver mic..."
	arecord -q -D driver_mic -f S16_LE -r 48000 -c 2 -d 5 "$rec"
	capture_has_signal "$rec" ||
		fail "driver_mic captured pure silence — ${DRIVER_MIC_CODEC} capture path dead (not just quiet)"
	playback_wav "$rec" driver_speaker
	rm -f "$rec"
	confirm_yes "Did you hear the driver mic recording on the driver speaker?"
}

cabin_loop_test() {
	if ! step_optional "Play and record on cabin audio loop (audio_loop / aux)?"; then
		echo "Cabin loop sub-step skipped by operator"
		return 0
	fi
	playback_wav "$FALLBACK_WAV" audio_loop
	confirm_yes "Did you hear audio on the cabin loop (audio_loop)?"
	local rec=/tmp/dt510-prod-loop.wav
	read -r -p "Press RETURN and play audio into the cabin loop input..."
	arecord -q -D aux -f S16_LE -r 48000 -c 2 -d 5 "$rec" || arecord -q -D audio_loop -f S16_LE -r 48000 -c 2 -d 5 "$rec"
	capture_has_signal "$rec" ||
		fail "cabin loop captured pure silence — TAC5301 capture path dead (not just quiet)"
	playback_wav "$rec" driver_speaker
	rm -f "$rec"
	confirm_yes "Did you hear the cabin loop recording?"
}

test_audio() {
	if ! step_optional "(4) Perform audio testing?"; then
		fail "audio testing skipped"
	fi
	driver_speaker_test
	tannoy_test
	driver_mic_test
	cabin_loop_test
}

provision_foundries_se050() {
	if ! has_factory_feature foundries-se050-hsm; then
		echo "(4b) SE050 HSM provision — skipped (dev image; DISTRO foundries-se050-hsm not enabled)"
		return 0
	fi
	if ! command -v provision-foundries-se050.sh >/dev/null 2>&1; then
		fail "foundries-se050-hsm image but provision-foundries-se050.sh not installed"
	fi
	if ! step_optional "(4b) Provision SE050 for Foundries HSM (required before Wi-Fi on this image)?"; then
		fail "SE050 provision required on foundries-se050-hsm images — run before step 5"
	fi
	provision-foundries-se050.sh || fail "SE050 Foundries provision failed"
	confirm_yes "Did SE050 provision complete (PKCS#11 token + /etc/sota/hsm)?"
}

verify_foundries_se050_after_network() {
	if ! has_factory_feature foundries-se050-hsm; then
		return 0
	fi
	if [ ! -f /etc/sota/hsm ]; then
		echo "WARNING: foundries-se050-hsm image but /etc/sota/hsm missing — device registered without SE050 HSM"
		return 0
	fi
	if [ ! -f /var/sota/sql.db ]; then
		echo "NOTE: not yet registered with Foundries (expected after step 5 Wi-Fi if token present)"
		return 0
	fi
	if journalctl -u lmp-device-auto-register.service --no-pager 2>/dev/null |
		grep -q 'hsm-module'; then
		echo "Foundries registration used SE050 HSM (lmp-device-auto-register --hsm-module)"
		return 0
	fi
	echo "WARNING: /var/sota/sql.db exists but lmp-device-auto-register log shows no --hsm-module"
	echo "         Unit may have registered before step 4b — re-flash or factory re-provision required"
}

test_wifi() {
	if ! step_optional "(5) Connect to factory Wi-Fi (${WIFI_CON})?"; then
		fail "Wi-Fi test skipped"
	fi
	nmcli con up "$WIFI_CON" || fail "nmcli con up ${WIFI_CON} failed"
	local n=0
	while [ "$n" -lt 30 ]; do
		if nmcli -t -f ACTIVE,SSID dev wifi | grep -q "^yes:${WIFI_CON}$"; then
			break
		fi
		sleep 1
		n=$((n + 1))
	done
	nmcli dev wifi list | head -5 || true
	ping -c 3 -W 5 "$PING_TARGET" || fail "ping ${PING_TARGET} via Wi-Fi failed"
	confirm_yes "Did Wi-Fi associate to ${WIFI_CON} and ping succeed?"
	verify_foundries_se050_after_network
}

test_ethernet() {
	if ! step_optional "(6) Run Ethernet switch health + link/ping?"; then
		fail "Ethernet test skipped"
	fi
	# Hardware evidence FIRST: the KSZ9896 switch must actually be alive.
	# A dead/un-reset switch fails silently — the FEC "eth0" conduit still shows
	# state UP (fixed-link) so a plain link+ping test would PASS on dead hardware.
	# dt510-ksz9896-check.sh asserts the ksz driver bound over I2C at 0x5f and DSA
	# enumerated lan1..lan4. This is the check that stops us shipping a dead switch.
	if command -v dt510-ksz9896-check.sh >/dev/null 2>&1; then
		dt510-ksz9896-check.sh --verbose || fail "KSZ9896 switch health check failed — dead/un-reset switch (no lan1-lan4 / I2C -ENXIO at 0x5f)"
	else
		fail "dt510-ksz9896-check.sh missing — cannot validate the Ethernet switch"
	fi
	# Bring up the conduit and all switch user ports.
	ip link set eth0 up 2>/dev/null || true
	local p
	for p in lan1 lan2 lan3 lan4; do
		ip link set "$p" up 2>/dev/null || true
	done
	# Find the Ethernet egress interface (the switch port the fixture cable is on
	# that obtained a DHCP lease). Ping is scoped strictly to it — NO unscoped
	# fallback, so a Wi-Fi route (already up from step 5) can never mask a dead
	# Ethernet data path.
	local eth_if="" n=0
	while [ "$n" -lt 20 ]; do
		for p in lan1 lan2 lan3 lan4 eth0; do
			if ip -4 addr show "$p" 2>/dev/null | grep -q 'inet '; then
				eth_if="$p"
				break
			fi
		done
		[ -n "$eth_if" ] && break
		sleep 1
		n=$((n + 1))
	done
	[ -n "$eth_if" ] ||
		fail "no Ethernet port (lan1-lan4/eth0) obtained an IPv4 address — check fixture cable / DHCP"
	echo "Ethernet egress interface: ${eth_if}"
	ping -c 3 -W 5 -I "$eth_if" "$PING_TARGET" ||
		fail "ping ${PING_TARGET} via ${eth_if} failed (Ethernet path only — no Wi-Fi fallback)"
	confirm_yes "Did the Ethernet switch pass and ping via ${eth_if} succeed?"
}

test_ble() {
	if ! step_optional "(7) Perform Bluetooth BLE scan?"; then
		fail "BLE test skipped"
	fi
	# Hardware evidence: a controller must enumerate (dead/unbound radio => none).
	# This does not depend on the RF environment, unlike counting advertisers.
	hciconfig >/dev/null 2>&1 && hciconfig | grep -q '^hci' ||
		bluetoothctl list 2>/dev/null | grep -qi 'Controller' ||
		fail "no Bluetooth controller enumerated — radio not present/bound (check ${RADIO_MODULE} + firmware)"
	bluetoothctl power on
	bluetoothctl show 2>/dev/null | grep -qi 'Powered: yes' ||
		fail "Bluetooth controller present but will not power on"
	bluetoothctl --timeout 10 scan on
	local seen
	seen=$(bluetoothctl devices 2>/dev/null | grep -c 'Device' || true)
	echo "BLE devices discovered: ${seen:-0}"
	bluetoothctl power off
	confirm_yes "Did you see BLE device names or MAC addresses?"
}

# Cross-port echo: TX on $1 must arrive on $2 (reader starts before writer).
rs232_cross_echo() {
	local tx=$1 rx=$2 baud=$3 label=$4
	local tx_hex="a55a0102" rx_hex
	stty -F "$tx" "$baud" cs8 -cstopb -parenb raw -echo
	stty -F "$rx" "$baud" cs8 -cstopb -parenb raw -echo min 0 time 10
	timeout 0.2 dd if="$rx" bs=256 count=1 status=none 2>/dev/null || true
	echo "${label}: TX ${tx_hex} on ${tx} → expect on ${rx}..."
	rx_hex=$( ( timeout 3 dd if="$rx" bs=1 count=4 status=none 2>/dev/null |
		hexdump -v -e '4/1 "%02x"' || true ) &
		sleep 0.15
		printf '%b' '\xA5\x5A\x01\x02' >"$tx"
		wait )
	echo "RX: ${rx_hex:-<none>}"
	[ "$rx_hex" = "$tx_hex" ]
}

test_rs232_loopback() {
	# CP2108 IFC0/1 — board nets RS232_1 / RS232_2 (not RS-485 /dev/etm).
	local rs232_1=/dev/ttyUSB0 rs232_2=/dev/ttyUSB1
	for dev in "$rs232_1" "$rs232_2"; do
		[ -e "$dev" ] || fail "${dev} missing (CP2108 RS-232 not ready)"
	done
	if ! step_optional "(8) Run RS-232 loopback RS232_1 ↔ RS232_2 (9600 8N1)?"; then
		fail "RS-232 test skipped"
	fi
	echo "Manufacturing fixture required: connect RS232_1 ↔ RS232_2 (cross-port loopback)."
	echo "  RS232_1 = ${rs232_1} (CP2108 IFC0 — RS232TXD1 / RS232RXD1)"
	echo "  RS232_2 = ${rs232_2} (CP2108 IFC1 — RS232TXD2 / RS232RXD2)"
	echo "  TX on one port must reach RX on the other (not a same-port TX→RX jumper)."
	local baud=9600
	rs232_cross_echo "$rs232_1" "$rs232_2" "$baud" "RS232_1 → RS232_2" ||
		fail "RS-232 loopback RS232_1 → RS232_2 failed (fixture not installed or wiring fault)"
	rs232_cross_echo "$rs232_2" "$rs232_1" "$baud" "RS232_2 → RS232_1" ||
		fail "RS-232 loopback RS232_2 → RS232_1 failed (fixture not installed or wiring fault)"
	confirm_yes "Did RS-232 cross-port loopback pass (fixture installed)?"
}

test_rs485_loopback() {
	if [ ! -e /dev/etm ]; then
		fail "/dev/etm missing (CP2108 / udev not ready)"
	fi
	if ! step_optional "(9) Run RS-485 loopback on /dev/etm (9600 8O1)?"; then
		fail "RS-485 test skipped"
	fi
	local baud=9600
	stty -F /dev/etm "$baud" cs8 -cstopb parenb -parodd raw -echo min 0 time 10
	local tx_hex="a55a"
	echo "TX ${tx_hex} on /dev/etm..."
	local rx
	rx=$( ( printf '%b' "\\xA5\\x5A" > /dev/etm ) &
		sleep 0.2
		timeout 2 dd if=/dev/etm bs=1 count=2 2>/dev/null | hexdump -v -e '2/1 "%02x"' || true )
	wait || true
	echo "RX: ${rx:-<none>}"
	# Operator opted in with the fixture connected, so a bad/absent echo is a real
	# transceiver/wiring fault — fail rather than warn.
	if [ "$rx" != "a55a" ]; then
		fail "RS-485 loopback mismatch on /dev/etm: expected a55a, got '${rx:-empty}' (transceiver/fixture fault)"
	fi
	if command -v rs485_tx_bytes >/dev/null 2>&1; then
		rs485_tx_bytes --tty /dev/etm --baud "$baud" --hex "01020304" || true
	fi
	confirm_yes "Did RS-485 loopback on /dev/etm pass (fixture connected)?"
}

test_can_loopback() {
	if ! ip link show can0 >/dev/null 2>&1; then
		fail "can0 interface missing"
	fi
	if ! step_optional "(10) Run CAN loopback on can0 (500 kbit/s)?"; then
		fail "CAN test skipped"
	fi
	ip link set can0 down 2>/dev/null || true
	ip link set can0 up type can bitrate 500000 loopback on ||
		ip link set can0 up type can bitrate 500000 ||
		fail "cannot bring can0 up"
	if command -v cansend >/dev/null 2>&1 && command -v candump >/dev/null 2>&1; then
		cansend can0 123#DEADBEEF
		if ! timeout 3 candump can0 -n 1; then
			fail "candump saw no frame on can0"
		fi
	else
		echo "can-utils not installed — checking can0 is UP only"
		ip link show can0 | grep -q 'state UP' || fail "can0 not UP"
	fi
	confirm_yes "Did CAN loopback test pass?"
}

# Parse collected NMEA: print UTC time when fix present; WARNING only if no fix.
gnss_report_fix() {
	local sample=$1
	local rmc gga status time_utc date_utc qual
	rmc=$(printf '%s\n' "$sample" | grep -E '^\$G[NP]RMC,' | tail -1)
	if [ -n "$rmc" ]; then
		status=$(echo "$rmc" | cut -d, -f3)
		time_utc=$(echo "$rmc" | cut -d, -f2)
		date_utc=$(echo "$rmc" | cut -d, -f10)
		if [ "$status" = "A" ]; then
			echo "GNSS fix: valid (RMC status A)"
			if [ -n "$time_utc" ]; then
				echo "GNSS UTC time: ${time_utc} (RMC date ${date_utc:-unknown})"
			fi
			return 0
		fi
	fi
	gga=$(printf '%s\n' "$sample" | grep -E '^\$G[NP]GGA,' | tail -1)
	if [ -n "$gga" ]; then
		qual=$(echo "$gga" | cut -d, -f7)
		time_utc=$(echo "$gga" | cut -d, -f2)
		if [ -n "$qual" ] && [ "$qual" -gt 0 ] 2>/dev/null; then
			echo "GNSS fix: valid (GGA fix quality ${qual})"
			if [ -n "$time_utc" ]; then
				echo "GNSS UTC time: ${time_utc} (from GGA)"
			fi
			return 0
		fi
	fi
	echo "WARNING: GNSS receiving NMEA but no navigation fix — no sky view or antenna indoors (not a production-test failure)"
	return 1
}

test_gnss() {
	if ! step_optional "(11) Run GNSS NMEA check on /dev/gnss?"; then
		fail "GNSS test skipped"
	fi
	[ -e /dev/gnss ] || fail "/dev/gnss missing"
	if command -v dt510-gnss-reset-pulse >/dev/null 2>&1; then
		dt510-gnss-reset-pulse
	fi
	stty -F /dev/gnss 38400 raw -echo min 0 time 20 2>/dev/null || true
	echo "Collecting NMEA from /dev/gnss (up to 15s; fix not required)..."
	local sample="" n=0 bytes=0
	while [ "$n" -lt 15 ]; do
		local chunk
		chunk=$(timeout 2 dd if=/dev/gnss bs=1 count=512 2>/dev/null || true)
		if [ -n "$chunk" ]; then
			sample="${sample}${chunk}"
			bytes=$((bytes + ${#chunk}))
		fi
		[ "$bytes" -gt 0 ] &&
			printf '%s' "$sample" | tr '\r' '\n' | grep -qE '^\$G[NP](RMC|GGA),' && break
		sleep 1
		n=$((n + 1))
	done
	echo "GNSS bytes received: ${bytes}"
	[ "$bytes" -gt 0 ] || fail "no NMEA data on /dev/gnss — GNSS UART path dead or not enumerating"
	# Show a short sample for the log (first few talker sentences).
	printf '%s' "$sample" | tr '\r' '\n' | grep -E '^\$G' | head -5 | sed 's/^/  /' || true
	gnss_report_fix "$(printf '%s' "$sample" | tr '\r' '\n')" || true
}

test_modem() {
	if ! step_optional "(12) Run cellular modem data ping?"; then
		fail "modem test skipped"
	fi
	command -v mmcli >/dev/null 2>&1 || fail "mmcli not found (ModemManager)"
	local modem_id
	modem_id=$(mmcli -L 2>/dev/null | sed -n 's|.*/Modem/\([0-9]*\).*|\1|p' | head -1)
	[ -n "$modem_id" ] || fail "no modem reported by mmcli -L"
	echo "Modem /Modem/${modem_id}:"
	mmcli -m "$modem_id" || true
	mmcli -m "$modem_id" --enable 2>/dev/null || true
	sleep 3
	mmcli -m "$modem_id" --simple-connect="apn=auto" 2>/dev/null || true
	local n=0
	while [ "$n" -lt 45 ]; do
		if mmcli -m "$modem_id" 2>/dev/null | grep -qiE 'state.*connected|state.*registered'; then
			break
		fi
		sleep 2
		n=$((n + 2))
	done
	ping -c 3 -W 10 "$PING_TARGET" || fail "ping ${PING_TARGET} via cellular failed"
	confirm_yes "Did cellular data ping ${PING_TARGET} succeed?"
}

secure_device() {
	echo
	read -r -p "(13) Secure the device? NOTE YOU CAN ONLY DO THIS ONCE [y/N] " response
	if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
		echo SECURING DEVICE
		if has_factory_feature foundries-se050-hsm; then
			verify_foundries_se050_after_network
			if [ -f /var/sota/sql.db ] &&
				! journalctl -u lmp-device-auto-register.service --no-pager 2>/dev/null |
					grep -q 'hsm-module'; then
				echo "WARNING: Foundries identity may not be SE050-backed — review before shipping"
			fi
		fi
		# Vix DT510 salt ships from meta-subscriber-overrides (board-scripts bbappend),
		# installed as /etc/salt — not from public BSP. Do not secure without it.
		[ -f /etc/salt ] ||
			fail "/etc/salt missing — factory image must include Vix salt from subscriber board-scripts"
		# shellcheck disable=SC1091
		. /etc/salt
		[ -n "${SALT:-}" ] || fail "/etc/salt invalid — SALT not set"
		[ "${SALT}" != "AlexAndDionne2026" ] ||
			fail "wrong /etc/salt on DT510 — Sentai salt must not be used for Vix manufacturing"
		[ "${SALT}" != "DynamicDevices" ] ||
			fail "refusing default DynamicDevices salt — image must ship Vix salt from subscriber"
		echo "Manufacturing salt: loaded from /etc/salt (Vix DT510; value not logged)"
		# Password = sha256("${SALT}|${soc_serial}|")
		set-fio-passwd.sh
		rm -f /etc/salt
		enable-firewall.sh
	else
		echo "Skipping secure step (operator declined)"
	fi
}

main() {
	require_root
	init_log
	echo "Running DT510 Production Test - Version ${VERSION}"
	stop_vix_apps
	echo "(1) Board information"
	board-info.sh
	ensure_cp2108_nvm
	test_dio_loopback
	test_audio
	provision_foundries_se050
	test_wifi
	test_ethernet
	test_ble
	test_rs232_loopback
	test_rs485_loopback
	test_can_loopback
	test_gnss
	test_modem
	secure_device
	echo "Production test successful"
	date >/etc/.production-test-successful
	playback_wav "$DONE_WAV" driver_speaker || playback_wav "$DONE_WAV" default
	echo "Log saved: $LOG"
	exit 0
}

main "$@"
