# Avvio in RAM e installazione

> **Attenzione:** questa guida contiene comandi che cancellano la microSD o la
> partizione eMMC `USRDATA` e scrivono la partizione `BOOTIMG`. Un errore,
> un'interruzione o un dispositivo incompatibile possono causare perdita di dati
> o impedire l'avvio. Verificare modello, input e backup prima di procedere.
> Leggere l'[avvertenza sull'uso](../README.md#avvertenza-sulluso).

## Installazione guidata sulla microSD

Preparare prima gli input del proprio B8000-F e la build seguendo
[BUILD.md](BUILD.md). Serve una microSD da almeno 2 GiB inserita nel tablet;
**tutti i dati presenti sulla scheda saranno cancellati**. La memoria interna
eMMC viene impostata in sola lettura durante questa procedura.

Da un terminale sul PC Linux, nella radice del repository:

```sh
python3 scripts/install-to-microsd.py --check
python3 scripts/install-to-microsd.py
```

Lo script chiede di spegnere e scollegare il tablet, poi mette in ascolto il
loader e indica quando collegare il cavo USB. Carica kernel e installer in RAM,
riconosce la microSD dal tipo e dal controller, mostra nome e capacità e chiede
di digitare `FORMATTA`. Solo dopo questa conferma cancella e formatta **l'intera
microSD** come ext4, senza tabella delle partizioni. Trasferisce la rootfs Phosh
generata dalla build, controlla SHA-256 e avvia il sistema dalla scheda.
Mostra periodicamente l'avanzamento; il controller microSD del B8000-F usa il
profilo prudente a 1 MHz e richieste massime di 64 KiB, quindi la copia può
durare decine di minuti. Non scollegare il cavo durante la copia.
Se il trasferimento si interrompe, i file sulla microSD sono incompleti:
spegnere il tablet e ripetere lo script dall'inizio. La nuova conferma
`FORMATTA` cancella la copia parziale e reinstalla la rootfs verificata.

L'immagine di boot rimane in RAM. Dopo uno spegnimento, per avviare di nuovo
**la stessa microSD senza cancellarla**, eseguire:

```sh
python3 scripts/install-to-microsd.py --boot-existing
```

Anche questo comando guida il collegamento del tablet spento, poi verifica che
la root montata sia ext4 sulla microSD e che Phosh parta. L'installazione su
eMMC descritta sotto è una procedura distinta.

## Installazione su eMMC

Questa guida prepara l'installazione; la procedura generata da questo
repository non è ancora stata provata end-to-end su un tablet pulito.
Controllare sempre gli output prima dei passaggi con `--execute`.

## 1. Avvio temporaneo

Collegare il B8000-F al PC. Se Android è avviato e ADB è autorizzato:

```sh
python3 scripts/boot-ram.py --adb-reboot
```

Se il tablet è spento, avviare il listener con `python3 scripts/boot-ram.py`
e poi collegarlo o riavviarlo. `da-boot` carica kernel e initramfs **solo in
RAM**. Preloader e LK in `inputs/` devono corrispondere al tablet. Il log è
`build/boot-ram.log`, ignorato da Git.

Il tablet espone USB ECM con indirizzo `169.254.1.1`. Sul PC impostare
`169.254.1.2/16` sull'interfaccia ECM corretta, identificata con `ip link`:

```sh
sudo ip addr add 169.254.1.2/16 dev NOME_INTERFACCIA_ECM
python3 scripts/send-installer-rootfs.py
```

Su PC con NetworkManager, l'indirizzo si può impostare temporaneamente senza
modificare il profilo salvato:

```sh
nmcli device modify NOME_INTERFACCIA_ECM ipv4.method manual ipv4.addresses 169.254.1.2/16
```

Eseguire poi `scripts/send-installer-rootfs.py` come sopra.

`scripts/send-installer-rootfs.py` trasferisce l'installer Alpine (circa 4 MiB), ne fa
controllare l'hash al tablet e richiede il passaggio alla shell in RAM.
La porta di comando è `169.254.1.1:19792`.
Sul B8000-F di sviluppo questo percorso è stato verificato fino alla scritta
`NIRVUX_INSTALLER_RAM_READY`; la root risultava `tmpfs` e nessuna partizione
eMMC era montata.

## 2. Installazione della root su eMMC

La partizione `USRDATA` p20 viene **formattata**: i dati che conteneva
vengono cancellati. La partizione BOOTIMG p10 è trattata nel passo 4.

```sh
python3 scripts/install-emmc.py
python3 scripts/install-emmc.py --execute
```

Il primo comando controlla CID, capacità, partizioni e ambiente RAM. Il
secondo sblocca solo p20, crea ext4, trasferisce la rootfs verificata con
SHA-256, la estrae e controlla ext4. L'archivio passa direttamente via USB
e viene conservato temporaneamente su p20; la rootfs grafica non occupa la
RAM del tablet. Il completamento è `NIRVUX_EMMC_ROOT_INSTALLED`.

## 3. Prova del sistema completo senza flash di BOOTIMG

Riavviare il tablet nel preloader e caricare l'immagine eMMC **in RAM**:

```sh
python3 scripts/boot-ram.py --emmc-root
```

Il kernel e la initramfs restano temporanei; la root è la p20 appena
installata. Verificare che Phosh, schermo, touch, gauge, Wi-Fi e Bluetooth
funzionino e che p20 sia montata `rw,noatime`. Questo passaggio non scrive p10.

## 4. BOOTIMG persistente

MTKClient usa il DA scelto durante l'acquisizione degli input. Se il venv non
è già presente, prepararlo con:

```sh
sh scripts/setup-device-reader.sh
python3 scripts/flash-boot.py check
```

La procedura è in tre sessioni preloader, con riconnessione del tablet
quando MTKClient termina una sessione:

```sh
python3 scripts/flash-boot.py read-current
python3 scripts/flash-boot.py write --execute
python3 scripts/flash-boot.py verify
```

`read-current` salva una lettura locale di p10 sotto `build/flash/`, ignorata
da Git; la scrittura è ammessa solo se immagine, hash e CID corrispondono
alla lettura. `verify` rilegge l'intera partizione e confronta l'hash con il
candidato. Lo script scrive **solo** `bootimg`, non RECOVERY o altre
partizioni. Dopo la verifica, riavviare normalmente e controllare Phosh e
il log di avvio.

Se l'avvio fallisce, conservare `build/flash/preflash-bootimg.img` sul PC:
è una copia privata da usare per il ripristino, mai un file da pubblicare.
