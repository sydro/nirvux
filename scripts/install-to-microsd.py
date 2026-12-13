#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Guide a B8000-F RAM boot, microSD installation and first Phosh start."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parent.parent
BUILD = REPO / 'build'
TABLET = '169.254.1.1'
ECM_MAC = '02:50:b8:00:0f:01'
LOCAL_IP = '169.254.1.2/16'


def say(message: str) -> None:
    print(message, flush=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for data in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(data)
    return digest.hexdigest()


def verified_archive(name: str) -> Path:
    path = BUILD / name
    manifest = BUILD / 'rootfs-SHA256SUMS'
    if not path.is_file() or not manifest.is_file():
        raise RuntimeError(f'Manca {path} o il manifesto. Esegui la build in docs/BUILD.md.')
    digest = sha256_file(path)
    if f'{digest}  {name}' not in manifest.read_text().splitlines():
        raise RuntimeError(f'Hash non valido per {name}; ricostruisci la rootfs.')
    return path


def verified_image(name: str) -> Path:
    image = BUILD / 'images' / name
    manifest = BUILD / 'images/SHA256SUMS'
    if not image.is_file() or not manifest.is_file():
        raise RuntimeError(f'Manca {image} o il suo manifesto. Segui docs/BUILD.md.')
    digest = sha256_file(image)
    if f'{digest}  {image.name}' not in manifest.read_text().splitlines():
        raise RuntimeError(f'Hash non valido per {image.name}.')
    return image


def preflight() -> Path:
    installer = verified_archive('installer-rootfs.tar.gz')
    system = verified_archive('system-rootfs.tar.gz')
    for path in (BUILD / 'b8000-f-sd.dtb', BUILD / 'zImage',
                 BUILD / 'busybox-armv7-static', REPO / 'inputs/device-boot.img',
                 REPO / 'inputs/preloader.bin', REPO / 'inputs/lk.bin',
                 BUILD / 'loader/da-boot', BUILD / 'loader/payload.bin'):
        if not path.is_file():
            raise RuntimeError(f'Manca {path}. Segui docs/BUILD.md.')
    subprocess.run([sys.executable, str(REPO / 'scripts/build-boot.py')],
                   cwd=REPO, check=True)
    verified_image('nirvux-sd-installer-ram.img')
    say(f'Archivi verificati: installer {installer.stat().st_size // 1048576} MiB, '
        f'sistema {system.stat().st_size // 1048576} MiB.')
    return system


def preflight_existing() -> None:
    for path in (REPO / 'inputs/preloader.bin', REPO / 'inputs/lk.bin',
                 BUILD / 'loader/da-boot', BUILD / 'loader/payload.bin'):
        if not path.is_file():
            raise RuntimeError(f'Manca {path}. Segui docs/BUILD.md.')
    verified_image('nirvux-sd-root-ram.img')
    say('Immagine di avvio microSD verificata; nessuna formattazione prevista.')


def find_ecm() -> str | None:
    matches = []
    for path in Path('/sys/class/net').glob('*/address'):
        try:
            if path.read_text().strip().lower() == ECM_MAC:
                matches.append(path.parent.name)
        except OSError:
            continue
    if len(matches) > 1:
        raise RuntimeError('Più interfacce USB ECM del B8000-F: scollega gli altri dispositivi.')
    return matches[0] if matches else None


def privileged(command: list[str]) -> None:
    if os.geteuid() == 0:
        subprocess.run(command, check=True)
    elif shutil.which('sudo'):
        subprocess.run(['sudo', *command], check=True)
    else:
        raise RuntimeError('Servono i permessi per configurare USB ECM; installa sudo o avvia come root.')


def configure_ecm(iface: str) -> None:
    address = subprocess.run(['ip', '-4', '-o', 'addr', 'show', 'dev', iface],
                             capture_output=True, text=True, check=True).stdout
    if LOCAL_IP in address:
        return
    if shutil.which('nmcli'):
        result = subprocess.run(['nmcli', 'device', 'modify', iface,
                                 'ipv4.method', 'manual', 'ipv4.addresses', LOCAL_IP],
                                capture_output=True, text=True)
        if result.returncode == 0:
            say(f'Indirizzo USB ECM impostato su {iface}: {LOCAL_IP}.')
            return
    say(f'Configuro {iface} con {LOCAL_IP}; può essere richiesta la password sudo.')
    privileged(['ip', 'addr', 'replace', LOCAL_IP, 'dev', iface])
    privileged(['ip', 'link', 'set', iface, 'up'])


def wait_ecm(timeout: int = 100) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        iface = find_ecm()
        if iface:
            configure_ecm(iface)
            return
        time.sleep(1)
    raise RuntimeError('Il tablet non ha esposto USB ECM. Controlla build/boot-ram.log.')


def repair_ecm() -> None:
    try:
        iface = find_ecm()
        if iface:
            configure_ecm(iface)
    except (OSError, subprocess.CalledProcessError):
        pass  # The gadget may be re-enumerating during switch_root.


def connect(port: int, timeout: int) -> socket.socket:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            return socket.create_connection((TABLET, port), timeout=5)
        except OSError:
            time.sleep(1)
    raise RuntimeError(f'Il tablet non risponde sulla porta USB {port}.')


def command(line: str, timeout: int = 8) -> str:
    with socket.create_connection((TABLET, 19792), timeout=timeout) as connection:
        connection.settimeout(timeout)
        connection.sendall((line + '\n').encode())
        connection.shutdown(socket.SHUT_WR)
        parts = []
        while chunk := connection.recv(4096):
            parts.append(chunk)
    return b''.join(parts).decode(errors='replace').strip()


def state() -> str:
    return command('cat /sd-stage').strip()


def wait_state(wanted: set[str], timeout: int, label: str) -> str:
    deadline = time.monotonic() + timeout
    last = ''
    announced = time.monotonic()
    while time.monotonic() < deadline:
        try:
            current = state()
        except OSError:
            current = ''
        if current.startswith('failed:'):
            raise RuntimeError(f'Il tablet segnala: {current}')
        if current in wanted:
            return current
        if current and current != last:
            say(f'{label}: {current}')
            last = current
        if time.monotonic() - announced >= 30:
            say(f'{label}: attendo; ultimo stato: {last or "nessuna risposta"}')
            announced = time.monotonic()
        time.sleep(2)
    raise RuntimeError(f'Tempo scaduto durante {label}; ultimo stato: {last or "nessuno"}.')


def boot_from_ram(mode: str) -> None:
    process = subprocess.Popen([sys.executable, str(REPO / 'scripts/boot-ram.py'), mode],
                               cwd=REPO, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, bufsize=1)
    assert process.stdout is not None
    first = process.stdout.readline().strip()
    if 'Listener armed' not in first:
        process.terminate()
        raise RuntimeError(f'Il loader non è partito: {first}. Vedi build/boot-ram.log.')
    say('Il PC è in ascolto. Collega ADESSO via USB il tablet spento, con la microSD inserita.')
    try:
        result = process.wait(timeout=180)
    except subprocess.TimeoutExpired:
        process.terminate()
        raise RuntimeError('Avvio RAM non rilevato entro 3 minuti. Vedi build/boot-ram.log.') from None
    if result:
        raise RuntimeError(f'Avvio RAM fallito (codice {result}). Vedi build/boot-ram.log.')
    say('Kernel e installer caricati in RAM.')


def send_small_installer() -> None:
    subprocess.run([sys.executable, str(REPO / 'scripts/send-installer-rootfs.py')],
                   cwd=REPO, check=True)
    wait_state({'awaiting-format-approval'}, 120, 'Rilevamento microSD')


def card_info() -> dict[str, str]:
    response = command('cat /sd-info')
    info = dict(line.split('=', 1) for line in response.splitlines() if '=' in line)
    if (info.get('TYPE') != 'SD' or not info.get('DEVICE', '').startswith('mmcblk')
            or not info.get('SECTORS', '').isdigit()):
        raise RuntimeError(f'Identificazione microSD non valida: {response!r}')
    return info


def transfer_rootfs(path: Path) -> None:
    size = path.stat().st_size
    say(f'Copio la rootfs Phosh sulla microSD ({size / 1048576:.1f} MiB compressi). '
        'Il controller microSD è lento: questa fase può richiedere molto tempo.')
    start = time.monotonic()
    last_report = start
    sent = 0
    with connect(19793, 90) as connection, path.open('rb') as source:
        connection.settimeout(180)
        while data := source.read(256 * 1024):
            connection.sendall(data)
            sent += len(data)
            now = time.monotonic()
            if now - last_report >= 15:
                say(f'Trasferimento: {sent / 1048576:.1f}/{size / 1048576:.1f} MiB '
                    f'({sent * 100 // size}%), {int(now - start)} s.')
                last_report = now
        connection.shutdown(socket.SHUT_WR)
    say('Archivio inviato; attendo verifica SHA-256 e salvataggio completo sulla microSD.')
    wait_state({'ready-for-switch'}, 3600, 'Verifica microSD')


def check_booted_system() -> None:
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        try:
            marker = command('cat /etc/b8000-sd-root-id', timeout=5)
        except OSError:
            marker = ''
            repair_ecm()
        if marker == 'B8000-F-SDROOT-v2':
            break
        time.sleep(2)
    else:
        raise RuntimeError('La rootfs microSD non si è avviata entro 10 minuti. '
                           'Controlla lo schermo del tablet.')
    mount = ''
    mount_deadline = time.monotonic() + 60
    while time.monotonic() < mount_deadline:
        try:
            mount = command("awk '$2 == \"/\" {print $1, $3}' /proc/mounts")
            break
        except OSError:
            repair_ecm()
            time.sleep(2)
    if 'mmcblk' not in mount or 'ext4' not in mount:
        raise RuntimeError(f'Root avviata, ma mount inatteso: {mount!r}')
    say(f'Sistema Alpine avviato dalla microSD: {mount}. Attendo Phosh...')
    deadline = time.monotonic() + 600
    phosh_since = None
    while time.monotonic() < deadline:
        try:
            pids = command('pidof phosh', timeout=5).split()
            running = bool(pids) and all(pid.isdigit() for pid in pids)
        except OSError:
            running = False
            repair_ecm()
        if running:
            if phosh_since is None:
                phosh_since = time.monotonic()
            if time.monotonic() - phosh_since >= 10:
                say('Phosh è avviato e stabile. Installazione completata.')
                return
        else:
            phosh_since = None
        time.sleep(3)
    raise RuntimeError('La rootfs microSD è avviata, ma Phosh non compare entro 10 minuti. '
                       'Controlla /run/b8000-phosh-direct.log sul tablet.')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true',
                      help='verifica la build e rigenera le immagini, senza toccare il tablet')
    mode.add_argument('--boot-existing', action='store_true',
                      help='avvia una microSD Nirvux già installata, senza formattarla')
    mode.add_argument('--attach', action='store_true',
                      help='riprendi dalla prima fase dell’installer RAM già avviato')
    args = parser.parse_args()
    if args.boot_existing:
        preflight_existing()
        system = None
    else:
        system = preflight()
    if args.check:
        say('Build pronta per l’installazione guidata.')
        return
    if not sys.stdin.isatty():
        raise RuntimeError('La procedura richiede un terminale interattivo per confermare la formattazione.')
    say('\nNIRVUX - ' + ('avvio da microSD già pronta' if args.boot_existing else
                        'installazione guidata su microSD') + ' del Lenovo B8000-F')
    if not args.boot_existing:
        say('La microSD sarà CANCELLATA COMPLETAMENTE. La memoria interna eMMC resterà in sola lettura.')
    if not args.attach:
        say('Spegni il tablet, scollegalo dal PC e inserisci la microSD. Premi Invio quando è pronto.')
        input('> ')
        if find_ecm():
            raise RuntimeError('Il tablet risulta ancora collegato e acceso. '
                               'Spegnilo e scollegalo prima di riprovare.')
        boot_from_ram('--sd-root' if args.boot_existing else '--sd-install')
    wait_ecm()
    if args.boot_existing:
        check_booted_system()
        return
    send_small_installer()
    info = card_info()
    gib = int(info['SECTORS']) * 512 / 1073741824
    say(f'\nScheda rilevata: /dev/{info["DEVICE"]}, {info.get("NAME", "")}, {gib:.1f} GiB.')
    say('TUTTI i dati di questa scheda saranno persi. La eMMC interna resta protetta.')
    if input('Per formattare questa microSD scrivi FORMATTA: ').strip() != 'FORMATTA':
        say('Formattazione annullata. Scollega il tablet per uscire dall’installer RAM.')
        return
    command('touch /go-format')
    wait_state({'extracting'}, 900, 'Formattazione microSD')
    if system is None:
        raise RuntimeError('Archivio rootfs non disponibile.')
    transfer_rootfs(system)
    say('Rootfs verificata sul tablet. Avvio il sistema dalla microSD.')
    command('touch /go-sd')
    check_booted_system()


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError, OSError, KeyboardInterrupt) as error:
        say(f'ERRORE: {error}')
        sys.exit(1)
