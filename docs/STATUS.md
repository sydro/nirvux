# Stato e verifiche

## Confermato sul tablet di sviluppo

- Avvio da eMMC con Phosh, Phoc e Squeekboard.
- Schermo, touch, luminosità persistente e pulsante Power.
- Wi-Fi MT6628 e Bluetooth HCI; radio Bluetooth spenta dopo il boot.
- Audio tramite PulseAudio, sospensione e ripresa.
- Gauge BQ27541; percentuale batteria corretta in Phosh.
- Indicatore CPU, RAM e batteria nell'ordine richiesto.
- Pulsante di chiusura della tastiera dentro l'area Squeekboard.

## Verifiche del repository

- Checkout pulito al commit fissato, applicazione delle patch e compilazione
  di kernel, DTB e moduli esterni: `7.1.0-b8000h29`.
- Loader host e payload ARM compilati da sorgente; l'eseguibile host è
  statico. Il parser riconosce offline preloader e LK letti dal tablet.
- Plugin Phosh, modulo Squeekboard e programmi Rust ARMv7 compilati da
  sorgente. Rootfs Alpine 3.24 ARMv7 rigenerata con gli stessi moduli kernel.
- Immagini BOOTIMG per installer RAM, microSD ed eMMC generate e verificate
  con SHA-256; tutte le immagini non riempite sono sotto il limite di 6 MiB.
- Acquisizione USB completa sul B8000-F di sviluppo, con tre sessioni
  preloader e CID identico: boot1, `UBOOT`, `BOOTIMG` e `ANDROID` letti in
  sola lettura. I sei firmware estratti da `ANDROID` coincidono con la
  release Lenovo già verificata. Per `UBOOT` il DA riporta il settore 80128.
- Immagini di boot rigenerate usando il BOOTIMG appena acquisito, con hash e
  dimensioni verificati. Boot1 e LK coincidono con le letture locali precedenti.
- Avvio della nuova `nirvux-installer-ram.img` provato sul B8000-F: `da-boot`
  ha caricato l'immagine in RAM e il tablet ha esposto USB ECM. Il trasferimento
  dell'archivio Alpine verificato e lo `switch_root` sono riusciti; sullo
  schermo compare `NIRVUX_INSTALLER_RAM_READY`. La shell remota riporta kernel
  `7.1.0-b8000h29`, Alpine `3.24.4`, root `tmpfs` da 256 MiB e nessuna
  partizione eMMC montata.
- Installazione guidata sulla microSD del tablet di sviluppo: scheda SMI da
  14,8 GiB riconosciuta come `mmcblk1` sul controller atteso, con eMMC in
  sola lettura e limite I/O microSD di 64 KiB. Formattazione ext4 riuscita,
  archivio rootfs da 271,6 MiB trasferito e SHA-256 verificato dal tablet,
  `sync` completato. Il sistema ha montato `/dev/mmcblk1` come root
  `rw,noatime` con Alpine 3.24.4 e kernel `7.1.0-b8000h29`; Phosh è partito
  e l'utente ne ha confermato il funzionamento.
- La rootfs generata contiene entrambi gli sfondi Nirvux. L'override GSettings
  di Phosh imposta Lotus come sfondo iniziale chiaro, scuro e della schermata
  di blocco. Lo schema è stato verificato localmente e lo sfondo Lotus è stato
  confermato visivamente dopo il riavvio di Phosh sulla microSD.
- Gli input del tablet e i prodotti della build sono ignorati da Git.

## Ancora da provare

- Procedura automatizzata di installazione di p20 e BOOTIMG generati da
  questo repository. I suoi controlli statici non sostituiscono la prova
  di readback sul dispositivo.
- Prova della procedura USB su un secondo esemplare B8000-F; il DA incluso
  nel checkout MTKClient è disponibile ma non è stato provato via USB.
- Prova funzionale sul tablet dei plugin ARMv7 ricompilati da questo
  repository.
- Prova hardware di `nirvux-sd-root-ram.img` dopo uno spegnimento, senza
  formattare nuovamente la microSD.

Il percorso completo microSD è riuscito sul tablet di sviluppo. L'avvio
successivo dalla microSD e il percorso di installazione su eMMC restano da
verificare separatamente.
