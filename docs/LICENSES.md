# Licenze e provenienza

Questo repository contiene opere con licenze diverse. Il file [LICENSE](../LICENSE)
riassume la scelta; i testi integrali sono in [`LICENSES/`](../LICENSES/).
Le intestazioni SPDX nei singoli file prevalgono sulla regola della directory.

| Percorso o componente | Licenza | Provenienza e note |
| --- | --- | --- |
| `.dockerignore`, `.gitignore`, `Dockerfile.*`, `scripts/`, `tests/`, `apps/wayland-ui/`, `apps/rust-ui/generate_font.py`, `boot/init-*`, `boot/stage2*`, `runtime/` salvo le eccezioni sotto, `config/` salvo le chiavi Alpine, `artwork/nirvux.xml`, `artwork/os-release` | [GPL-3.0-only](../LICENSES/GPL-3.0-only.txt) | Software e configurazioni originali Nirvux. Le dipendenze scaricate durante la build mantengono le proprie licenze. |
| `kernel/` salvo le DTS con SPDX diverso | [GPL-2.0-only](../LICENSES/GPL-2.0-only.txt) | Kernel, driver, configurazione e patch derivati dalle fonti indicate sotto. Gli identificatori storici `GPL-2.0` indicano la versione 2 del kernel. |
| `kernel/overlay/arch/arm/boot/dts/mediatek/*.dts` con SPDX `(GPL-2.0-only OR BSD-2-Clause)` | [GPL-2.0-only](../LICENSES/GPL-2.0-only.txt) **oppure** [BSD-2-Clause](../LICENSES/BSD-2-Clause.txt) | Conservata la doppia licenza dei file. |
| `boot/da-boot-arm-preloader.patch` | [AGPL-3.0-or-later](../LICENSES/AGPL-3.0-or-later.txt) | Modifiche Nirvux al loader `da-boot.c`, datate 2026-12-13 nel file `.license` adiacente. |
| `runtime/cpu-percent-status-icon.c`, `runtime/ram-percent-status-icon.c` | [GPL-3.0-or-later](../LICENSES/GPL-3.0-or-later.txt) | La licenza è dichiarata nei rispettivi sorgenti. |
| `apps/rust-ui/font.bin` | [Bitstream Vera](../LICENSES/Bitstream-Vera.txt) e [avvisi DejaVu](../LICENSES/DejaVu.txt) | Glifi ASCII rasterizzati da DejaVu Sans Mono 2.37; avviso nel file `.license` adiacente e generatore nel repository. |
| `README.md`, `docs/`, `artwork/wallpaper1.png`, `artwork/wallpaper2.png` | [CC-BY-4.0](../LICENSES/CC-BY-4.0.txt) | Attribuzione: **Nirvux**. Gli sfondi sono opere del titolare del progetto generate con ChatGPT. Le schermate contengono anche l'interfaccia dei programmi visualizzati, che conserva le rispettive licenze. |
| `config/apk-keys/*.rsa.pub` | chiavi pubbliche Alpine | Chiavi di verifica dei pacchetti Alpine, copiate come dati tecnici; Nirvux non le rilicenzia. |
| `LICENSES/*` | testo della licenza corrispondente | Copie integrali dei testi, senza modifiche. |

## Fonti importate e usate dalla build

| Componente | Fonte fissata | Uso |
| --- | --- | --- |
| Kernel | [TeamYogaBlade2/linux](https://github.com/TeamYogaBlade2/linux), commit `df53029131d4af964c52f26f2394d067632c2915` | Base kernel GPL-2.0-only; `kernel/patches/` e `kernel/overlay/` apportano le modifiche B8000-F. |
| Port B8000-H | [haltia-de/device-lenovo-b8000h](https://github.com/haltia-de/device-lenovo-b8000h), commit `c75b2b8cd27712f2173ef34d7cc77d66a803d0ae` | Base tecnica GPL-2.0 per driver, DTS e alcune modifiche. Il port dichiara GPL-2.0 per i driver Lenovo/MediaTek. |
| Loader RAM | [TeamYogaBlade2/da-boot.c](https://github.com/TeamYogaBlade2/da-boot.c), commit `9d8f44ef84716bc599e10f27b75ab6587ed00d9d` | Programma AGPL-3.0-or-later scaricato e modificato dalla patch in `boot/`. |
| MTKClient | [bkerler/mtkclient](https://github.com/bkerler/mtkclient), commit `f591dcffa90684ea6e6973c373dd06a8a0a5c640` | Solo strumento host GPL-3.0; non copiato nell'immagine. |
| Userspace | Alpine Linux 3.24 ARMv7 | Pacchetti e minirootfs scaricati durante la build; le licenze dei singoli pacchetti restano applicabili. |

### Verifica della sorgente Wi-Fi MT6628

Lenovo pubblica il pacchetto [Open Source Code per YOGA Tablet B6000/B8000](https://pcsupport.lenovo.com/it/it/products/tablets/yoga-series/yoga-tablet-10-b8000/downloads/ds00320).
Il 2026-12-13 sono stati scaricati e verificati i due archivi ufficiali:

| Archivio | SHA-256 pubblicato da Lenovo e verificato localmente | Contenuto rilevante |
| --- | --- | --- |
| `b6000-8000_source_part1.zip` | `a13dfe161bc707535c8bc1a24abdcd22d1c5a9c503fe265f93a76a1c528d784b` | `mediatek/kernel/drivers/combo/drv_wlan/mt6628/wlan/` |
| `b6000-8000_source_part2.zip` | `6f43934598fd2a940d343e79f6d6caf09cf85aaf9016ad3195d49520fc42aa69` | `kernel/COPYING`, che indica GPL versione 2 per il kernel |

Dei 150 file Wi-Fi in `kernel/overlay/drivers/net/wireless/mediatek/mt6628/wlan/`,
135 sono byte per byte identici ai file nell'archivio Lenovo; 13 sono modificati
nel port e 2 (`os/linux/cfg80211_compat.c` e `os/linux/legacy_stubs.c`) sono
aggiunte del port. I 149 file originali del mirror
[TeamYogaBlade/lenovo_b6000-8000_kernel_source](https://github.com/TeamYogaBlade/lenovo_b6000-8000_kernel_source)
sono byte per byte identici a quelli nell'archivio ufficiale. Nell'import
iniziale Nirvux ha copiato 149 file identici al port fissato e modificato
ulteriormente `os/linux/gl_init.c`. I 13 file diversi dall'originale Lenovo
ora riportano anche un avviso di modifica e licenza. Alcuni file originali
conservano l'avviso di copyright
MediaTek «All Rights Reserved»; tale avviso è mantenuto insieme alla
provenienza e alla licenza GPL-2.0 del pacchetto kernel Lenovo.

## Font e artwork

`apps/rust-ui/font.bin` è stato generato da `DejaVuSansMono.ttf` tramite
[`generate_font.py`](../apps/rust-ui/generate_font.py). La fonte usata era
DejaVu Sans Mono 2.37, SHA-256
`c805f9436dbc268644c1d9584f01a601a653e028e08fd74b9b949f6cf8304d88`.
Il font generato ha SHA-256
`b27c6f7c05001e2098f5a7234621b3f9d35da92cdfad8cc8476e0a2e0bfcab59`.
Il testo [DejaVu](../LICENSES/DejaVu.txt) conserva gli avvisi Bitstream e
degli altri contributori. La conversione non usa il nome «Bitstream Vera» per
il file distribuito.

Per attribuire gli sfondi o la documentazione, indicare «Nirvux», il titolo
del materiale, il link al progetto e la licenza CC BY 4.0; segnalare eventuali
modifiche. La titolarità degli output generati con ChatGPT è descritta nei
[termini europei di OpenAI](https://openai.com/policies/eu-terms-of-use/).

## File esclusi e immagini compilate

Firmware MT6628, preloader, LK, BOOTIMG e Download Agent non sono tracciati
da Git: sono acquisiti dal tablet o dal checkout locale degli strumenti e
restano in `inputs/` e `build/`. BusyBox statico proviene dal pacchetto Alpine
firmato. L'immagine compilata può incorporare firmware e pacchetti di terzi;
la pubblicazione di un'immagine richiede una verifica delle loro licenze
separata da quella del repository sorgente.
