# Nirvux per Lenovo YOGA Tablet 10 B8000-F

Nirvux è un port Linux per il Lenovo B8000-F (`blade10_row_wifi`, board `249`). Usa il
kernel TeamYogaBlade2 7.1 con modifiche specifiche per il tablet e una rootfs
Alpine Linux 3.24 ARMv7. L'interfaccia è Phosh/Phoc con tastiera Squeekboard.

Sul tablet di sviluppo sono stati verificati avvio autonomo dalla eMMC,
display e touch, Wi-Fi, Bluetooth, audio, luminosità, sospensione e ripresa.
La batteria è letta dal gauge BQ27541; la carica usa il BQ24196. Gli indicatori
numerici nella barra sono ordinati CPU, RAM, batteria. Il Bluetooth parte spento.

## Struttura

| Percorso | Contenuto |
| --- | --- |
| `docs/` | Architettura, hardware, acquisizione USB, build, installazione e stato |
| `kernel/` | Configurazione, patch e file sorgente aggiunti al kernel fissato |
| `boot/` | Due initramfs: installer temporaneo in RAM e avvio da eMMC |
| `runtime/` | Servizi, configurazioni e componenti Phosh |
| `apps/` | Sorgente dell'app Wayland di prova |
| `artwork/` | Nome e sfondi Nirvux |
| `scripts/` | Preparazione, build, avvio RAM, installazione e verifiche |

## Percorso rapido

1. [Acquisire gli input dal proprio tablet via USB](docs/DEVICE_INPUTS.md),
   poi leggere i [prerequisiti della build](docs/BUILD.md).
2. Eseguire `scripts/prepare-sources.sh`, compilare kernel e loader, quindi
   `scripts/build-rootfs.sh` e `scripts/build-boot.py`.
3. Seguire [avvio in RAM e installazione](docs/INSTALL.md). La modalità RAM
   carica un **installer Alpine minimale** tramite USB; il sistema Phosh
   completo risiede nella rootfs per eMMC.

La build pubblica contiene il codice e le istruzioni. Preloader, LK,
BOOTIMG, firmware MT6628 e CID sono acquisiti dal tablet con lo script USB
di sola lettura. Il Download Agent proviene dal checkout fissato di MTKClient
o dall'archivio Lenovo. Gli input restano in `inputs/`, ignorata da Git.
Nessun backup, profilo Wi-Fi, identificativo eMMC, log del tablet o immagine
della sua memoria è incluso nel repository.

**Stato della riproduzione:** kernel, moduli, loader, componenti UI, rootfs e
immagini di boot sono stati ricostruiti da un checkout pulito. L'acquisizione
USB completa è riuscita sul B8000-F di sviluppo e le immagini sono state
rigenerate usando i file appena letti. Il primo avvio di queste nuove
immagini richiede ancora una prova hardware. Vedi [stato e limiti](docs/STATUS.md).

Questo repository non esegue scritture sul tablet durante la build. La
formattazione di `USRDATA` e la scrittura di `BOOTIMG` richiedono comandi
espliciti descritti nella guida di installazione.
