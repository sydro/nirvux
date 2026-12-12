# Architettura

```mermaid
flowchart LR
  K[Kernel 7.1 + DTB B8000-F] --> B[BOOTIMG MediaTek]
  B --> R[Initramfs BusyBox]
  R -->|RAM| I[Installer Alpine su tmpfs]
  R -->|microSD| S[Root ext4 su microSD]
  R -->|eMMC| E[Root ext4 USRDATA p20]
  I -->|archivio via USB ECM| E
  I -->|archivio via USB ECM| S
  S --> P[Phosh + Phoc + Squeekboard]
  E --> P
```

`scripts/build-boot.py` produce immagini con lo stesso kernel e due profili DTB:

- `nirvux-installer-ram.img`: caricato dal preloader con `da-boot` senza
  scrivere partizioni. L'initramfs espone USB ECM e riceve un piccolo
  installer Alpine verificato con SHA-256. L'installer può preparare p20.
- `nirvux-emmc.img`: l'initramfs identifica la eMMC con CID e layout,
  protegge le altre partizioni e monta p20 come root ext4. La versione
  riempita a 6 MiB è il candidato per BOOTIMG p10.
- `nirvux-sd-installer-ram.img`: usa il DTB che abilita la microSD a 1 MHz.
  L'installer in RAM formatta soltanto la scheda identificata come SD, poi
  verifica e avvia la rootfs Phosh copiata via USB.
- `nirvux-sd-root-ram.img`: avvia la microSD già preparata senza formattarla.
  Viene caricato in RAM dal PC dopo ogni spegnimento.

Il boot image non contiene la rootfs grafica: il limite BOOTIMG è 6 MiB.
La rootfs completa è costruita da Alpine ARMv7 e riceve i moduli, i firmware
esterni e i file in `runtime/`. Il profilo utente, la macchina D-Bus, le
impostazioni e le credenziali Wi-Fi sono creati sul tablet, mai copiati dal
sistema di sviluppo.

Le porte diagnostiche 19790, 19791 e 19792 sono accessibili solo dal link
USB ECM `169.254.1.1`. Sono strumenti di bring-up: non esporre il gadget
USB a host non fidati finché queste shell sono abilitate.
