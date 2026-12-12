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
- Tre immagini BOOTIMG generate e verificate con SHA-256; le due immagini
  non riempite sono sotto il limite di 6 MiB.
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
- Gli input del tablet e i prodotti della build sono ignorati da Git.

## Ancora da provare

- Procedura automatizzata di installazione di p20 e BOOTIMG generati da
  questo repository. I suoi controlli statici non sostituiscono la prova
  di readback sul dispositivo.
- Prova della procedura USB su un secondo esemplare B8000-F; il DA incluso
  nel checkout MTKClient è disponibile ma non è stato provato via USB.
- Prova funzionale sul tablet dei plugin ARMv7 ricompilati da questo
  repository.

La rootfs e le immagini generate qui sono un progetto riproducibile in
preparazione; la prova hardware del percorso completo resta aperta.
