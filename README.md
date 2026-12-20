# slidenet-tools

Strumenti condivisi per le repository di modulo di **slidenet** (presentazioni Beamer modulari e riutilizzabili):

- `slidenet.py`: lo script a riga di comando che gestisce sezioni, derivazioni, aggiornamenti e composizione;
- `docker/`: l'ambiente Docker per compilare i PDF.

Questa repository è la **sorgente unica**: nelle repository di modulo la cartella `tools/` è una copia collegata con
`git subtree`, che si aggiorna con il comando `update`.

## Collegare un modulo a questa repository

Dalla radice della repository del modulo (creata dal template):

```bash
python tools/slidenet.py componente tools <url-di-questa-repository> v1.0.0
```

Il comando sostituisce la copia di `tools/` presente nel modulo con questa repository e registra la provenienza in
`slidenet.json`. Se la cartella esiste già chiede conferma (`--si` per non chiederla): eventuali modifiche locali
vanno perse.

Consiglio: **fissa i moduli su un tag**, non su `main`, e passa alla versione successiva solo dopo aver letto il
[CHANGELOG](CHANGELOG.md).

## Passare a una nuova versione (nel modulo)

1. Leggi il CHANGELOG della versione che vuoi adottare.
2. In `slidenet.json` cambia il campo `ref` della voce `tools` (ad esempio da `v1.0.0` a `v1.1.0`).
3. Lancia `python tools/slidenet.py update tools`.
4. Rilancia `python tools/slidenet.py compose` e `check`, guarda cosa è cambiato in `main.tex` e fai commit.

## Regole

- **Nei moduli `tools/` è in sola lettura.** Le modifiche si fanno solo qui: un conflitto dentro `slidenet.py` renderebbe
  inutilizzabile lo strumento che serve a risolverlo.
- **Pochi hanno il permesso di scrittura** su questa repository, con revisione delle pull request: i moduli eseguono il
  codice che contiene.
- **Un bug o una richiesta di funzione si aprono qui**, non nei singoli moduli.

## Come si rilascia una nuova versione

1. Modifica il codice su un branch e provalo in almeno un modulo di prova (ad esempio con `check`, `compose` e un ciclo
   `derive` / `contribute` / `update` tra due repository locali).
2. Aggiorna `VERSIONE` in `slidenet.py` e aggiungi la voce al `CHANGELOG.md` (con le istruzioni di migrazione se la
   versione è maggiore).
3. Unisci su `main` con una pull request rivista.
4. Pubblica il tag: `git tag -a v1.1.0 -m "v1.1.0" && git push origin v1.1.0`.
5. Avvisa chi lavora sui moduli.

Versione dello script in uso in un modulo: `python tools/slidenet.py --version`.
