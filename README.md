# Nirvux per Lenovo YOGA Tablet 10 B8000-F

Nirvux è un port Linux per il Lenovo B8000-F (`blade10_row_wifi`, board `249`). Usa il
kernel TeamYogaBlade2 7.1 con modifiche specifiche per il tablet e una rootfs
Alpine Linux 3.24 ARMv7. L'interfaccia è Phosh/Phoc con tastiera Squeekboard.

## Avvertenza sull'uso

Nirvux è un progetto sperimentale. Usare questo repository, avviare immagini
sul tablet o seguire le procedure di installazione comporta rischi: gli script
possono cancellare i dati della microSD o della eMMC e la scrittura di BOOTIMG
può impedire l'avvio del dispositivo. Prima di eseguire un comando, verifica
che il tablet sia un Lenovo B8000-F compatibile, controlla i file acquisiti
dal tuo dispositivo e conserva una copia dei dati e delle partizioni necessari
al ripristino. Chi esegue le procedure si assume la responsabilità delle proprie
scelte e delle operazioni effettuate.

Il repository, il software e le istruzioni sono forniti **«così come sono»**,
senza garanzie di funzionamento, idoneità o assenza di errori. Gli autori e i
contributori non rispondono di perdite di dati o danni derivanti dall'uso del
progetto, nei limiti consentiti dalla legge applicabile. Questa avvertenza
integra le clausole di assenza di garanzia e limitazione di responsabilità
delle [licenze dei componenti](docs/LICENSES.md).

Sul tablet di sviluppo sono stati verificati avvio autonomo dalla eMMC,
display e touch, Wi-Fi, Bluetooth, audio, luminosità, sospensione e ripresa.
La batteria è letta dal gauge BQ27541; la carica usa il BQ24196. Gli indicatori
numerici nella barra sono ordinati CPU, RAM, batteria. Il Bluetooth parte spento.
Le due immagini Nirvux sono disponibili come sfondi; Lotus è il valore iniziale
di Phosh e si può cambiare dalle impostazioni.

## Documentazione

L'[indice della documentazione](docs/README.md) collega tutte le guide per
acquisizione degli input, build, installazione, hardware, licenze e verifiche.

## Schermate

**Schermata iniziale**

![Schermata iniziale di Nirvux con sfondo Lotus e indicatori CPU, RAM e batteria](docs/images/home.png)

**Impostazioni → Aspetto**

![Scheda Aspetto con i due sfondi Nirvux e Lotus selezionato](docs/images/appearance.png)

## Struttura

| Percorso | Contenuto |
| --- | --- |
| `docs/` | Architettura, hardware, acquisizione USB, build, installazione e stato |
| `kernel/` | Configurazione, patch e file sorgente aggiunti al kernel fissato |
| `boot/` | Initramfs per installer RAM, microSD ed eMMC |
| `runtime/` | Servizi, configurazioni e componenti Phosh |
| `apps/` | Sorgente dell'app Wayland di prova |
| `artwork/` | Nome e sfondi Nirvux |
| `scripts/` | Preparazione, build, avvio RAM, installazione e verifiche |

## Percorso rapido

1. [Acquisire gli input dal proprio tablet via USB](docs/DEVICE_INPUTS.md),
   poi leggere i [prerequisiti della build](docs/BUILD.md).
2. Eseguire `scripts/prepare-sources.sh`, compilare kernel e loader, quindi
   `scripts/build-rootfs.sh` e `scripts/build-boot.py`.
3. Seguire [l'installazione guidata su microSD](docs/INSTALL.md) con
   `python3 scripts/install-to-microsd.py`, oppure la procedura eMMC. Il kernel
   e l'installer sono caricati in RAM; la rootfs Phosh completa viene copiata
   sulla microSD o sulla eMMC in base alla procedura scelta.

La build pubblica contiene il codice e le istruzioni. Preloader, LK,
BOOTIMG, firmware MT6628 e CID sono acquisiti dal tablet con lo script USB
di sola lettura. Il Download Agent proviene dal checkout fissato di MTKClient
o dall'archivio Lenovo. Gli input restano in `inputs/`, ignorata da Git.
Nessun backup, profilo Wi-Fi, identificativo eMMC, log del tablet o immagine
della sua memoria è incluso nel repository.

## Repository di riferimento

| Repository | Uso nel progetto |
| --- | --- |
| [TeamYogaBlade2/linux](https://github.com/TeamYogaBlade2/linux) | Base del kernel per MT6589/MT8389 e device tree; versione fissata in `scripts/prepare-sources.sh`. |
| [haltia-de/device-lenovo-b8000h](https://github.com/haltia-de/device-lenovo-b8000h) | Riferimento per l'hardware B8000-H e sorgente di alcuni driver adattati al B8000-F; versione fissata nello script di preparazione. |
| [TeamYogaBlade2/da-boot.c](https://github.com/TeamYogaBlade2/da-boot.c) | Loader per l'avvio tramite USB in RAM; versione fissata nello script di preparazione. |
| [bkerler/mtkclient](https://github.com/bkerler/mtkclient) | Strumento host per leggere gli input dal proprio tablet; versione fissata nello script di preparazione. |
| [TeamYogaBlade2/lenovo-b8000_postmarketos_files](https://github.com/TeamYogaBlade2/lenovo-b8000_postmarketos_files) | Riferimento per il porting postmarketOS della famiglia B8000. |
| [TeamYogaBlade/lenovo_b6000-8000_kernel_source](https://github.com/TeamYogaBlade/lenovo_b6000-8000_kernel_source) | Sorgenti legacy usati come riferimento per l'hardware e i driver Lenovo/MediaTek. |
| [Lenovo Open Source Code B6000/B8000](https://pcsupport.lenovo.com/it/it/products/tablets/yoga-series/yoga-tablet-10-b8000/downloads/ds00320) | Archivi originali del kernel Android usati per verificare la provenienza del driver MT6628. |
| [TeamYogaBlade/android_device_lenovo_b8000](https://github.com/TeamYogaBlade/android_device_lenovo_b8000) | Configurazioni Android legacy usate come riferimento per il dispositivo. |
| [dejavu-fonts/dejavu-fonts](https://github.com/dejavu-fonts/dejavu-fonts) | Fonte del carattere DejaVu Sans Mono da cui è stato generato `apps/rust-ui/font.bin`. |

## Licenze

Il codice originale Nirvux è GPL-3.0-only. Kernel e driver importati
mantengono GPL-2.0-only o la doppia licenza indicata nei file; la patch di
da-boot.c resta AGPL-3.0-or-later e gli indicatori Phosh mantengono
GPL-3.0-or-later. Documentazione, schermate e sfondi sono CC BY 4.0, con
attribuzione a **Nirvux**. Il font rasterizzato conserva la licenza DejaVu.
Le chiavi pubbliche Alpine non sono rilicenziate da Nirvux.

Consulta [LICENSE](LICENSE) e [Licenze e provenienza](docs/LICENSES.md)
per la mappa completa, le revisioni dei sorgenti e gli avvisi richiesti.
La pubblicazione delle immagini compilate richiede una verifica separata
dei firmware e degli altri pacchetti inclusi.

**Stato della riproduzione:** kernel, moduli, loader, componenti UI, rootfs e
immagini di boot sono stati ricostruiti da un checkout pulito. L'acquisizione
USB completa e l'installazione guidata su microSD con avvio di Phosh sono
riuscite sul B8000-F di sviluppo. Vedi [stato e limiti](docs/STATUS.md) per le
prove ancora aperte.

Questo repository non esegue scritture sul tablet durante la build. La
formattazione di `USRDATA` e la scrittura di `BOOTIMG` richiedono comandi
espliciti descritti nella guida di installazione.
