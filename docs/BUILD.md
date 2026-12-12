# Build da zero

## Host e input

Serve un PC Linux con Git, Python 3, Docker, `cpio`, `debugfs` e spazio
libero per il kernel e la rootfs (almeno 15 GiB). Tutti i comandi partono dalla
radice del repository. La build usa repository Alpine 3.24 ARMv7 e quattro sorgenti
Git fissati a commit in `scripts/prepare-sources.sh`.

Prima [acquisire gli input dal proprio tablet](DEVICE_INPUTS.md) via USB.
Il programma scrive questi file in `inputs/`, **ignorata da Git**:

| File | Origine |
| --- | --- |
| `alpine-minirootfs-3.24.4-armv7.tar.gz` | `python3 scripts/fetch-alpine.py` |
| `preloader.bin`, `lk.bin`, `device-boot.img` | `python3 scripts/acquire-device-inputs.py` |
| `firmware/*`, `firmware.sha256` | acquisizione USB della partizione `ANDROID`, oppure estrazione dal firmware Lenovo |
| `MTK_AllInOne_DA_mt6590.bin` | opzionale: DA già provato, estratto dall'archivio Lenovo; in assenza si usa quello del checkout MTKClient |

L'archivio Lenovo `B8000_A442_001_028_141219_WW_WIFI` è una fonte alternativa
per i sei firmware MT6628 e per il DA già provato. Usare
`python3 scripts/extract-stock-firmware.py /percorso/firmware-lenovo.zip`
prima della build, se si sceglie questo percorso, e quindi acquisire i soli
file di boot con `python3 scripts/acquire-device-inputs.py --boot-only`.
Il BOOTIMG dell'archivio
dichiara board `229`, mentre il tablet di sviluppo dichiara `249`: lo script
di build rifiuta il primo come modello. Il BOOTIMG **live** acquisito via USB
è il riferimento predefinito; si può anche passare un file privato tramite
`NIRVUX_STOCK_BOOT=/percorso/boot.img`. Se sul tablet gira già Nirvux, il
file live non è un backup di Android: fornisce solo il formato dell'header.

Lo script di acquisizione legge il CID della eMMC e crea `config/device.env`.
Il valore è locale e verrà incorporato solo nelle immagini generate sotto
`build/`. Lo script di installazione rifiuta CID e layout differenti.

## Comandi

```sh
python3 scripts/fetch-alpine.py
sh scripts/setup-device-reader.sh
python3 scripts/acquire-device-inputs.py
sh scripts/prepare-sources.sh
docker build -t nirvux-builder:alpine-3.24 -f Dockerfile.build config/apk-keys
docker run --rm -v "$PWD:/work" -w /work nirvux-builder:alpine-3.24 sh scripts/build-kernel.sh
docker run --rm -v "$PWD:/work" -w /work nirvux-builder:alpine-3.24 sh scripts/build-loader.sh
docker build -t nirvux-ui-builder:alpine-3.24 -f Dockerfile.ui config/apk-keys
docker run --rm -v "$PWD:/work" -w /work nirvux-ui-builder:alpine-3.24 sh scripts/build-ui.sh
sh scripts/build-rootfs.sh
sh scripts/fetch-busybox.sh
python3 scripts/build-boot.py
python3 scripts/check-publication.py
```

`build-kernel.sh` produce `build/zImage`, `build/b8000-f.dtb`,
`build/b8000-f-sd.dtb` e i moduli.
`build-rootfs.sh` produce l'installer Alpine minimo e la rootfs completa
con Phosh. `build-boot.py` produce in `build/images/` le immagini temporanee
RAM, comprese `nirvux-sd-installer-ram.img` e `nirvux-sd-root-ram.img`,
l'immagine che monta p20 e la versione BOOTIMG riempita a 6 MiB.
Gli SHA-256 sono in `build/*SHA256SUMS`.

Il container UI ricompila i plugin Phosh, il modulo Squeekboard e i due
programmi Rust dai sorgenti in `runtime/` e `apps/`. Vedi
[stato](STATUS.md) per le verifiche hardware ancora aperte.

`build/` e `inputs/` possono contenere firmware e identificativi del tablet:
non aggiungerli forzatamente a Git e non distribuirli con un archivio del
repository. La verifica automatica in `scripts/check-publication.py` controlla
i file che Git includerebbe.
