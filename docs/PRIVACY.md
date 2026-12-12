# File esclusi dalla pubblicazione

`.gitignore` esclude `inputs/`, `build/` e `config/device.env`. Possono
contenere firmware non redistribuibili, preloader, Download Agent, CID,
immagini di BOOTIMG, copie temporanee della root e log del tablet.
Lo script USB conserva solo preloader, LK, BOOTIMG e i sei firmware necessari;
la lettura completa temporanea di `ANDROID` viene eliminata. I log della
lettura e il CID restano esclusivamente nei percorsi locali ignorati da Git.

Nel repository sono stati importati solo sorgenti, patch, script, configurazioni
generiche e artwork. Le vecchie directory `backup-*` del workspace non sono
state copiate. Non sono stati importati profili Wi-Fi, dconf, indirizzi MAC
letti dal dispositivo o la home del tablet.

Prima di pubblicare:

```sh
python3 scripts/check-publication.py
git status --short --untracked-files=all
```

La verifica controlla anche che nessun collegamento simbolico incluso punti
fuori dal repository. Evitare `git add -f` sui percorsi ignorati.
