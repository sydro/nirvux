# Provenienza dei componenti

| Componente | Fonte | Nota |
| --- | --- | --- |
| Kernel | [TeamYogaBlade2/linux](https://github.com/TeamYogaBlade2/linux), commit `df53029131d4af964c52f26f2394d067632c2915` | patch e file in `kernel/` seguono le rispettive licenze del kernel |
| Port B8000-H | [haltia-de/device-lenovo-b8000h](https://github.com/haltia-de/device-lenovo-b8000h), commit `c75b2b8cd27712f2173ef34d7cc77d66a803d0ae` | base tecnica per alcune modifiche |
| Loader RAM | [TeamYogaBlade2/da-boot.c](https://github.com/TeamYogaBlade2/da-boot.c), commit `9d8f44ef84716bc599e10f27b75ab6587ed00d9d` | patch in `boot/` |
| Userspace | Alpine Linux 3.24 ARMv7 | pacchetti e minirootfs scaricati durante la build |
| MTKClient | [bkerler/mtkclient](https://github.com/bkerler/mtkclient), commit `f591dcffa90684ea6e6973c373dd06a8a0a5c640` | solo strumento host, non copiato nell'immagine |
| Firmware MT6628 | acquisizione USB del tablet o firmware Lenovo | esclusi dal repository; hash MT6628 verificati in `config/` |
| Download Agent | incluso nel checkout MTKClient o estratto dal firmware Lenovo | usato solo sul PC; nessun DA aggiunto a Git |

I componenti UI custom sono compilati dai sorgenti nel repository. BusyBox
statico viene estratto dal pacchetto Alpine firmato durante la build e resta
in `build/`. Prima della pubblicazione va completata la verifica delle
licenze dei componenti importati. Il repository non assegna una
licenza unica ai nuovi script e all'artwork: il titolare del progetto deve
sceglierla prima della pubblicazione su GitHub.
