#!/bin/sh
# SPDX-License-Identifier: MIT
# Disposable virtual guest only. Assisted-by: Briar.
set -eu
# shellcheck source=/dev/null
. /etc/os-release
test "$ID" = lmp-base
printf 'DISTRO=%s\n' "$ID"
test "$(cat /proc/1/comm)" = systemd
systemctl --version | head -n 1
test "$(id -u fio)" = 1000
test "$(id -g fio)" = 1000
if id user >/dev/null 2>&1; then echo UNEXPECTED_SYNTHETIC_USER; exit 1; fi
printf 'LMP_ACCOUNT='; id fio
# Never print shadow entries or password hashes into acceptance evidence.
if awk -F: '$1 == "fio" { found++; locked = ($2 ~ /^[!*]/) } END { exit !(found == 1 && locked) }' /etc/shadow; then
    printf 'FIO_PASSWORD_LOGIN=locked\n'
else
    echo FAIL_FIO_PASSWORD_NOT_LOCKED; exit 1
fi
systemctl is-system-running --wait
failed_units=$(systemctl --failed --no-legend --no-pager) || {
    echo FAIL_FAILED_UNIT_QUERY; exit 1
}
test -z "$failed_units"
systemctl is-active multi-user.target unkernel-runtime.service unkernel-tty.service
test -c /dev/hvc0
test -c /dev/console
systemctl is-active dev-hvc0.device
printf 'CGROUP_CONTROLLERS='; cat /sys/fs/cgroup/cgroup.controllers
grep Cpus_allowed_list /proc/self/status
printf outside > /tmp/briar-lmp-outside
systemd-run --unit=briar-lmp-sandbox --wait --pipe \
    -p NoNewPrivileges=yes -p PrivateTmp=yes -p ProtectSystem=strict \
    /bin/sh -ec '
        grep -Eq "^NoNewPrivs:[[:space:]]+1$" /proc/self/status
        test ! -e /tmp/briar-lmp-outside
        printf private > /tmp/briar-lmp-inside
        if touch /etc/briar-lmp-write-probe 2>/dev/null; then
            rm /etc/briar-lmp-write-probe
            echo FAIL_PROTECT_SYSTEM
            exit 1
        fi
        echo PASS_NNP_PRIVATE_TMP_PROTECT_SYSTEM
    '
test ! -e /tmp/briar-lmp-inside
rm /tmp/briar-lmp-outside
printf 'NETWORK_DEVICES\n'; ls /sys/class/net
test "$(ls /sys/class/net)" = lo
printf 'LMP_SYSTEMD_PROOF_PASS\n'
