#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Install Nirvux files into Alpine root trees; never read tablet backups."""

from pathlib import Path
import hashlib
import os
import shutil
import subprocess

REPO = Path('/work')
BUILD = REPO / 'build'
RUNTIME = REPO / 'runtime'
SYSTEM = BUILD / 'system-root'
INSTALLER = BUILD / 'installer-root'


def copy(source: Path, relative: str, mode: int = 0o644, root: Path = SYSTEM) -> None:
    if not source.is_file():
        raise SystemExit(f'Missing source: {source}')
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    target.chmod(mode)


def add_user(name: str, uid: int, home: str) -> None:
    group = SYSTEM / 'etc/group'
    passwd = SYSTEM / 'etc/passwd'
    shadow = SYSTEM / 'etc/shadow'
    if not any(row.startswith(name + ':') for row in passwd.read_text().splitlines()):
        with passwd.open('a') as f:
            f.write(f'{name}:x:{uid}:{uid}:{name}:{home}:/sbin/nologin\n')
    if not any(row.startswith(name + ':') for row in shadow.read_text().splitlines()):
        with shadow.open('a') as f:
            f.write(f'{name}:!:0:0:99999:7:::\n')


def main() -> None:
    for root in (SYSTEM, INSTALLER):
        if (root / 'etc/alpine-release').read_text().strip() != '3.24.4':
            raise SystemExit(f'Wrong Alpine release in {root}')
    copy(REPO / 'boot/stage2-installer', 'init', 0o755, INSTALLER)
    copy(REPO / 'scripts/install-emmc-on-tablet.sh', 'usr/local/sbin/nirvux-install-emmc', 0o755, INSTALLER)
    copy(REPO / 'boot/stage2', 'init', 0o755)
    copy(BUILD / 'kernelrelease', 'etc/b8000-kernel-release')
    (SYSTEM / 'etc/b8000-emmc-root-id').write_text('B8000-F-EMMCROOT-v1\n')
    (SYSTEM / 'etc/machine-id').write_text('')  # unique ID generated at first boot
    (SYSTEM / 'var/lib/b8000-phosh/.config').mkdir(parents=True, exist_ok=True)
    localtime = SYSTEM / 'etc/localtime'
    localtime.unlink(missing_ok=True)
    localtime.symlink_to('/usr/share/zoneinfo/Europe/Rome')

    commands = ('b8000-bluetooth', 'b8000-wifi', 'b8000-suspend',
                'b8000-usb-recover', 'b8000-charge-auto', 'b8000-gauge-start',
                'b8000-phosh-direct', 'b8000-phosh-session',
                'b8000-display-control', 'b8000-display-monitor',
                'b8000-elogind-session.py', 'b8000-power-command',
                'b8000-rtc-restore', 'b8000-osk-touch-monitor.py',
                'b8000-squeekboard-launch')
    for name in commands:
        copy(RUNTIME / name, 'usr/local/sbin/' + name, 0o755)
    ui = BUILD / 'ui'
    copy(ui / 'b8000-powerd', 'usr/local/sbin/b8000-powerd', 0o755)
    copy(ui / 'b8000-wayland-ui', 'usr/local/bin/b8000-wayland-ui', 0o755)
    copy(RUNTIME / 'dhcp.sh', 'usr/local/libexec/b8000-dhcp.sh', 0o755)
    copy(RUNTIME / 'b8000-wayland-ui.desktop', 'usr/share/applications/b8000-wayland-ui.desktop')
    copy(RUNTIME / '10-b8000-networkmanager.conf', 'etc/NetworkManager/conf.d/10-b8000-networkmanager.conf')
    copy(RUNTIME / '90-b8000-suspend.conf', 'etc/elogind/sleep.conf.d/90-b8000-suspend.conf')
    copy(RUNTIME / 'b8000-pulse.pa', 'etc/pulse/default.pa.d/b8000.pa')
    pulse_config = SYSTEM / 'etc/pulse/default.pa'
    include = '.include /etc/pulse/default.pa.d/b8000.pa\n'
    text = pulse_config.read_text()
    if include not in text:
        with pulse_config.open('a') as f:
            f.write('\n' + include)
    copy(RUNTIME / 'b8000-osk-touch-monitor.desktop', 'etc/xdg/autostart/b8000-osk-touch-monitor.desktop')
    copy(ui / 'libsqueekboard-hide.so', 'usr/local/lib/b8000-squeekboard-hide.so', 0o755)
    for name in ('sm.puri.Squeekboard.desktop', 'sm.puri.OSK0.desktop'):
        target = SYSTEM / 'usr/share/applications' / name
        data = target.read_text()
        if data.count('Exec=/usr/bin/squeekboard') == 1:
            target.write_text(data.replace('Exec=/usr/bin/squeekboard',
                'Exec=/usr/local/sbin/b8000-squeekboard-launch'))
        elif data.count('Exec=/usr/local/sbin/b8000-squeekboard-launch') != 1:
            raise SystemExit(f'Unexpected Squeekboard launcher: {name}')
    for kind in ('cpu', 'ram'):
        stem = f'b8000-{kind}-percent-status-icon'
        copy(RUNTIME / f'{stem}.plugin', f'usr/lib/phosh/plugins/{stem}.plugin')
        copy(ui / f'libphosh-plugin-{stem}.so',
             f'usr/lib/phosh/plugins/libphosh-plugin-{stem}.so', 0o755)
    for name in ('wallpaper1.png', 'wallpaper2.png'):
        copy(REPO / 'artwork' / name, f'usr/share/backgrounds/nirvux/{name}')
    copy(REPO / 'artwork/nirvux.xml', 'usr/share/gnome-background-properties/nirvux.xml')
    copy(RUNTIME / '90_nirvux.gschema.override',
         'usr/share/glib-2.0/schemas/90_nirvux.gschema.override')
    copy(REPO / 'artwork/os-release', 'etc/os-release')

    for name in ('wmt', 'cfg80211', 'wlan_mt6628', 'rfkill', 'bluetooth',
                 'bt_mt6628', 'ecc', 'kpp', 'ecdh_generic', 'libaes'):
        copy(BUILD / 'modules' / (name + '.ko'),
             'usr/local/lib/b8000-modules/' + name + '.ko')
    for name in ('bq27xxx_battery', 'bq27xxx_battery_i2c'):
        copy(BUILD / 'modules' / (name + '.ko'),
             'usr/local/lib/b8000-battery/' + name + '.ko')
    copy(BUILD / 'modules/b8000-bc11-probe.ko',
         'usr/local/lib/b8000-charge/b8000-bc11-probe.ko')
    firmware = REPO / 'inputs/firmware'
    hashes = REPO / 'inputs/firmware.sha256'
    if not hashes.is_file():
        hashes = REPO / 'config/stock-firmware.sha256'
    expected_names = {line.split(maxsplit=1)[1].strip()
                      for line in (REPO / 'config/stock-firmware.sha256').read_text().splitlines()}
    entries = hashes.read_text().splitlines()
    if {line.split(maxsplit=1)[1].strip() for line in entries} != expected_names or len(entries) != 6:
        raise SystemExit('Firmware manifest does not describe the six required files')
    for line in entries:
        digest, name = line.split(maxsplit=1)
        source = firmware / name.strip()
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise SystemExit(f'Firmware checksum mismatch: {name}')
        copy(source, 'lib/firmware/' + name.strip())

    group = SYSTEM / 'etc/group'
    groups = {'messagebus': 450, 'polkitd': 451, 'colord': 452,
              'geoclue': 453, 'pulse': 454, 'pulse-access': 455,
              'feedbackd': 456, 'seat': 457, 'weston-launch': 458}
    existing = {row.split(':')[0] for row in group.read_text().splitlines()}
    with group.open('a') as f:
        for name, gid in groups.items():
            if name not in existing:
                f.write(f'{name}:x:{gid}:\n')
    for name, uid, home in (('messagebus', 450, '/dev/null'),
                            ('polkitd', 451, '/var/empty'),
                            ('colord', 452, '/var/lib/colord'),
                            ('geoclue', 453, '/var/lib/geoclue'),
                            ('pulse', 454, '/var/run/pulse')):
        add_user(name, uid, home)
    group_rows = group.read_text().splitlines()
    for i, row in enumerate(group_rows):
        if row.startswith('audio:'):
            parts = row.split(':')
            members = [member for member in parts[3].split(',') if member]
            if 'pulse' not in members:
                members.append('pulse')
                parts[3] = ','.join(members)
                group_rows[i] = ':'.join(parts)
            break
    group.write_text('\n'.join(group_rows) + '\n')
    helper = SYSTEM / 'usr/libexec/dbus-daemon-launch-helper'
    if helper.exists():
        os.chown(helper, 0, 450)
        helper.chmod(0o4750)
    resolver = SYSTEM / 'etc/resolv.conf'
    resolver.unlink(missing_ok=True)
    resolver.symlink_to('/run/NetworkManager/resolv.conf')
    subprocess.run(['glib-compile-schemas', '--strict',
                    str(SYSTEM / 'usr/share/glib-2.0/schemas')], check=True)
    print('NIRVUX_ROOTFS_FINALIZED')


if __name__ == '__main__':
    main()
