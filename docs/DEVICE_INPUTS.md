# Acquisire gli input dal proprio tablet

La procedura legge solo ciò che serve alla build dal Lenovo YOGA Tablet 10
B8000-F tramite USB in modalità preloader. Funziona anche se sul tablet è già
installato Nirvux: non richiede Android né il permesso di root sul sistema
avviato. Il layout supportato è quello del B8000-F con board ID `249`;
altre revisioni vengono rifiutate prima di creare gli input della build.
**Non invia comandi di scrittura alla eMMC.**

## Preparazione sul PC

Da un PC Linux con Python 3, Git, `python3-venv`, `debugfs` (pacchetto
`e2fsprogs`), accesso alla porta USB MediaTek e almeno 2 GiB liberi:

```sh
sh scripts/setup-device-reader.sh
python3 scripts/acquire-device-inputs.py --plan
python3 scripts/acquire-device-inputs.py
```

`setup-device-reader.sh` scarica il commit fissato di MTKClient e installa nel
venv locale solo le dipendenze della sua CLI. Usa per default il Download
Agent MT6590 incluso in quel commit. Se si dispone dell'archivio firmware
Lenovo `B8000_A442_001_028_141219_WW_WIFI`, il comando
`python3 scripts/extract-stock-firmware.py --da-only /percorso/firmware.zip`
salva il DA già usato nelle prove sul B8000-F senza copiare alcuna immagine
dal pacchetto: lo script di acquisizione lo preferisce automaticamente. Si
può scegliere un DA con `--da /percorso/DA.bin`.
Il Download Agent è un programma del PC: non è un'immagine memorizzata nel
tablet e quindi non si può estrarre via USB dal tablet stesso.

Spegnere il tablet e scollegarlo dal PC. Avviare lo script, poi collegarlo
quando compare «listener». Il programma richiede di scollegare e ricollegare
il tablet per le successive due sessioni preloader. Durante la lettura di
`ANDROID` trasferisce circa 1 GiB e mostra i MiB ricevuti. Al termine
conserva soltanto i file necessari:

| File locale ignorato da Git | Lettura USB |
| --- | --- |
| `inputs/preloader.bin` | 2 MiB della partizione eMMC boot1 |
| `inputs/lk.bin` | partizione `UBOOT`, 384 KiB |
| `inputs/device-boot.img` | partizione `BOOTIMG`, 6 MiB |
| `inputs/firmware/*` | sei file MT6628 estratti da `ANDROID` |
| `config/device.env` | CID eMMC ricavato dai log del DA |

L'immagine completa `ANDROID` è temporanea e viene eliminata dopo
l'estrazione. Lo script controlla CID identico in tutte le sessioni,
dimensioni, layout MediaTek e firma delle immagini prima di collocare i file
in `inputs/`. Gli hash sono registrati in `inputs/device-SHA256SUMS` e
`inputs/firmware.sha256`. Se il firmware differisce dalla release Lenovo già
verificata, l'hash del proprio tablet viene usato per la build e la differenza
viene segnalata. Quella variante richiede una prova funzionale di Wi-Fi e
Bluetooth sul tablet.

Se i sei firmware sono già stati estratti dal pacchetto Lenovo, si possono
evitare il trasferimento di `ANDROID` e la terza riconnessione:

```sh
python3 scripts/acquire-device-inputs.py --boot-only
```

Se `inputs/` contiene già immagini, lo script si ferma senza sovrascriverle.
`--replace` permette di aggiornarle **solo se il CID nel file di configurazione
appartiene allo stesso tablet**. I log privati sono in
`build/device-acquisition/`, esclusa da Git. In caso di errore, consultare
il log relativo alla sessione e ripetere l'operazione dopo aver riavviato o
spento il tablet. La sequenza completa è riuscita sul B8000-F di sviluppo
con il DA estratto dall'archivio Lenovo. Il DA incluso in MTKClient non ha
ancora una prova USB sul tablet; se non effettua l'handshake usare quello
dell'archivio Lenovo.

La lettura di BOOTIMG cattura l'immagine **attualmente** installata. Se c'è
Nirvux, non costituisce un backup Android originale: serve come riferimento
per il formato dell'header. Conservare separatamente un eventuale backup
originale prima di installare un altro sistema.
