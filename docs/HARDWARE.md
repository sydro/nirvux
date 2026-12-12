# Hardware supportato

| Componente | Implementazione |
| --- | --- |
| SoC | MediaTek MT6589, ARMv7 |
| Schermo | DRM/DSI 1280×800 e retroilluminazione MT6589 BLS |
| Touch | Synaptics RMI4 |
| Wi-Fi e Bluetooth | MT6628 su WMT/STP, Wi-Fi SDIO e Bluetooth HCI |
| Batteria | BQ27541 a indirizzo I²C `0x55`; percentuale da `StateOfCharge` |
| Caricatore | BQ24196, classificazione sorgente BC1.1 |
| Audio | MT6589 AFE con PulseAudio su `hw:0,0` |
| Memoria interna | eMMC; root ext4 su partizione `USRDATA` p20 |

La numerazione `/dev/i2c-*` può cambiare. Il DTB associa il gauge al
controller fisico `11011000.i2c`. L'init dell'eMMC identifica il dispositivo
per tipo, CID, capacità e layout, non per numero `mmcblkX`.

Il limite di ingresso del caricatore è 500 mA per una porta USB dati e
1,5 A solo quando il rilevamento identifica un caricatore da parete. Sono
limiti impostati dal software, non misure della corrente realmente assorbita.
La stima della batteria dalla sola tensione è esclusa; se il BQ27541 non
risponde, la percentuale resta indisponibile.

Il port è stato verificato su un B8000-F. Il layout delle partizioni e il CID
devono essere controllati prima dell'installazione su un altro esemplare.
