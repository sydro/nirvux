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
- Lettura USB simulata con controllo del CID fra sessioni; estrazione dei
  sei firmware verificata su un filesystem Android di prova.
- Gli input del tablet e i prodotti della build sono ignorati da Git.

## Ancora da provare

- Acquisizione USB reale degli input su un B8000-F e avvio della nuova
  immagine in RAM sul tablet.
- Procedura automatizzata di installazione di p20 e BOOTIMG generati da
  questo repository. I suoi controlli statici non sostituiscono la prova
  di readback sul dispositivo.
- Acquisizione USB di boot1, UBOOT, BOOTIMG e ANDROID con lo script pubblico:
  i comandi e i controlli locali sono verificati, ma la sequenza completa
  di riconnessioni non è stata ancora eseguita su un secondo tablet.
- Prova funzionale sul tablet dei plugin ARMv7 ricompilati da questo
  repository.

La rootfs e le immagini generate qui sono un progetto riproducibile in
preparazione; la prova hardware del percorso completo resta aperta.
