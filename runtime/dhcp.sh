#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# BusyBox udhcpc script for the volatile B8000-F Wi-Fi RAM environment.

case "$1" in
  bound|renew)
    ifconfig "$interface" "$ip" netmask "$subnet" up || exit 1
    set -- $router
    if [ -n "$1" ]; then
      route del default 2>/dev/null || true
      route add default gw "$1" dev "$interface" || exit 1
    fi
    if [ -n "$dns" ]; then
      mkdir -p /etc || exit 1
      : > /etc/resolv.conf
      for nameserver in $dns; do
        printf 'nameserver %s\n' "$nameserver" >> /etc/resolv.conf
      done
    fi
    echo "DHCP_BOUND interface=$interface ip=$ip subnet=$subnet router=$1"
    ;;
esac
exit 0
