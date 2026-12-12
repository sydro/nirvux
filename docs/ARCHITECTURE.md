# Architettura

```mermaid
flowchart LR
  K[Kernel 7.1 + DTB B8000-F] --> B[BOOTIMG MediaTek]
  B --> R[Initramfs BusyBox]
  R -->|RAM| I[Installer Alpine su tmpfs]
  R -->|eMMC| E[Root ext4 USRDATA p20]
  I -->|archivio via USB ECM| E
  E --> P[Phosh + Phoc + Squeekboard]
```

`scripts/build-boot.py` produce due immagini con lo stesso kernel e DTB:

- `nirvux-installer-ram.img`: caricato dal preloader con `da-boot` senza
  scrivere partizioni. L'initramfs espone USB ECM e riceve un piccolo
  installer Alpine verificato con SHA-256. L'installer può preparare p20.
- `nirvux-emmc.img`: l'initramfs identifica la eMMC con CID e layout,
  protegge le altre partizioni e monta p20 come root ext4. La versione
  riempita a 6 MiB è il candidato per BOOTIMG p10.

Il boot image non contiene la rootfs grafica: il limite BOOTIMG è 6 MiB.
La rootfs completa è costruita da Alpine ARMv7 e riceve i moduli, i firmware
esterni e i file in `runtime/`. Il profilo utente, la macchina D-Bus, le
impostazioni e le credenziali Wi-Fi sono creati sul tablet, mai copiati dal
sistema di sviluppo.

Le porte diagnostiche 19790, 19791 e 19792 sono accessibili solo dal link
USB ECM `169.254.1.1`. Sono strumenti di bring-up: non esporre il gadget
USB a host non fidati finché queste shell sono abilitate.
