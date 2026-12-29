# Slidenet: contribuire al tema grafico

*Per chi deve modificare il tema comune: aggiungere un pacchetto, una macro, un colore o un’immagine. Valido per slidenet 1.1.0.*

## 1. Cos’è il tema e perché ha regole proprie

Il tema è la cartella `common/` che ogni modulo riceve da **un’unica repository sorgente**. Il file principale e gli `standalone.tex` di ogni sezione lo caricano con `\input{preamble}`: tutto ciò che le sezioni richiedono (colori, macro, pacchetti) deve quindi essere definito lì.

Una modifica al tema arriva a tutti i moduli che si aggiornano, quindi si tratta con più cautela di una sezione: revisione, versioni e compatibilità all’indietro.

### Cosa contiene la repository del tema

```text
preamble.tex     # OBBLIGATORIO: pacchetti, tema beamer, colori, valori predefiniti
*.sty            # file di stile del tema
pics/            # immagini comuni (loghi, icone): trovate per nome da tutte le sezioni
greetings.tex    # esempio: slide di chiusura, richiamabile con il campo "chiusura" di modulo.json
esempio.tex      # presentazione di prova per verificare il tema da solo
README.md        # cosa contiene e come si propone una modifica
CHANGELOG.md     # cosa cambia in ogni versione
```

I nomi dei file diversi da `preamble.tex` dipendono dal tema; ciò che conta è che `preamble.tex` stia alla radice.

## 2. Principi

1. **Una sola sorgente.** Il tema si modifica solo nella sua repository. Nei moduli `common/` è in sola lettura: una modifica locale verrebbe persa o creerebbe conflitti al successivo `update`.
2. **Compatibilità all’indietro.** Colori, macro e ambienti che le sezioni usano non si rimuovono né si rinominano senza una versione maggiore.
3. **Versioni con tag** `vMAGGIORE.MINORE.PATCH`. I moduli si fissano a un tag e passano a quello nuovo quando decidono.
4. **Provato prima di proporre.** `esempio.tex` compila e almeno un modulo reale compila con la nuova versione.
5. **Valido per ogni modulo.** Le sezioni devono compilare in qualunque modulo: il tema non può dipendere da un modulo specifico.

| Tipo di modifica | Esempi | Versione |
| --- | --- | --- |
| Aggiunta | nuovo pacchetto, macro, colore, immagine | minore (1.0.0 → 1.1.0) |
| Correzione | refuso, colore sbagliato, margine | patch (1.1.0 → 1.1.1) |
| Rimozione, rinomina, o cambio che altera l’aspetto di molte slide (font, dimensioni) | togliere una macro, cambiare il font delle formule | maggiore (1.1.1 → 2.0.0) |

## 3. Chi fa cosa

| Ruolo | Compito |
| --- | --- |
| **Proponente** (un docente o chi ha l’esigenza) | prepara la modifica su un branch e apre la pull request |
| **Revisore** (chi coordina la formazione o mantiene il tema) | controlla la checklist, prova la modifica e approva |
| **Mantenitore** | unisce su `main`, pubblica il tag e aggiorna il changelog |

Sulla repository del tema solo poche persone hanno il permesso di scrittura, e `main` è protetto: si modifica solo tramite pull request.

## 4. Il flusso, passo per passo

L’esempio seguito in tutto il documento: le sezioni sui database richiedono il pacchetto `tcolorbox` e la macro `\MYhref`, che nel tema non ci sono.

### Passo 1: preparare un branch

```bash
git clone https://github.com/ORG/tema-presentazioni.git
cd tema-presentazioni
git switch -c aggiungi-tcolorbox
```

### Passo 2: modificare

Apri `preamble.tex` e aggiungi la novità nel punto giusto (i pacchetti insieme agli altri, le macro dopo i pacchetti), con un commento che spieghi a cosa serve.

```latex
% --- Riquadri colorati e collegamenti (richiesti dalle sezioni sui database) ---
\usepackage[most]{tcolorbox}
\newcommand{\MYhref}[3][blue]{\href{#2}{\color{#1}{#3}}}
```

Altri casi tipici:

```latex
% un colore nuovo
\definecolor{azzurrochiaro}{RGB}{173,216,230}
```

Per un’immagine comune (logo, icona) copia il file in `pics/` con un nome **unico**: se una sezione ha un’immagine con lo stesso nome, `check` lo segnala come errore.

### Passo 3: provare nella repository del tema

Aggiungi a `esempio.tex` un frame che usa la novità, poi compila (serve una distribuzione TeX locale):

```bash
latexmk -pdf -outdir=dist esempio.tex
```

Controlla il PDF: la novità funziona e il resto è invariato.

### Passo 4: provare in un modulo reale, senza toccare `common/`

Pubblica il branch e usalo da un modulo, **su un branch di prova del modulo** per non sporcare `main`:

```bash
git push -u origin aggiungi-tcolorbox

cd ../modulo-a
git switch -c prova-tema
```

In `slidenet.json`, nella voce `derivati` > `common`, cambia il campo `ref` in `aggiungi-tcolorbox`. Poi:

```bash
git commit -am "Prova del tema dal branch aggiungi-tcolorbox"
python tools/slidenet.py update common
python tools/slidenet.py compose
python tools/slidenet.py check
python tools/slidenet.py build
```

Il commit prima di `update` è necessario: il comando richiede che non ci siano modifiche non salvate. Quando hai finito, abbandona la prova:

```bash
git switch main
git branch -D prova-tema
```

Prova almeno due moduli diversi, di cui uno con molte formule o immagini.

### Passo 5: checklist prima della pull request

- [ ] **Il pacchetto esiste nell’ambiente di compilazione.** Da un modulo: `docker compose run --rm --entrypoint kpsewhich latex tcolorbox.sty`. Se non stampa un percorso, il pacchetto manca nell’immagine Docker (va aggiunto al `Dockerfile` degli strumenti). Controlla anche che sia disponibile su Overleaf.
- [ ] **Nessuna slide esistente cambia aspetto**, se non voluto. Confronta il PDF di un modulo prima e dopo (numero di pagine e controllo a occhio delle slide con formule, blocchi e immagini).
- [ ] **Nessun conflitto di nomi.** Cerca nelle sezioni e nel tema che la macro non esista già (`grep -rn "MYhref" .`).
- [ ] **Effetti globali valutati.** Alcuni pacchetti cambiano il comportamento di tutto il documento: `fourier` cambia i font delle formule, `ulem` senza l’opzione `normalem` rende `\emph` sottolineato, `babel` cambia la lingua.
- [ ] **Ordine di caricamento corretto**, se il pacchetto deve stare prima o dopo altri.
- [ ] **Nulla di esistente rimosso o rinominato**, altrimenti serve una versione maggiore.
- [ ] **Documentato:** commento nel preambolo e voce nel `CHANGELOG.md`.

### Passo 6: pull request

Apri la pull request verso `main` con una descrizione di questo tipo:

```text
Cosa cambia
  Aggiunge tcolorbox (opzione most) e la macro \MYhref.

Perché
  Servono alle sezioni sui database.

Provato con
  esempio.tex; modulo-a (77 pagine, invariato); modulo-b

Compatibilità
  Solo aggiunte: versione minore (v1.1.0)
```

### Passo 7: rilascio (mantenitore)

Dopo l’approvazione e il merge:

```bash
git switch main && git pull
# aggiungi la voce al CHANGELOG.md, poi:
git commit -am "Changelog v1.1.0" && git push
git tag -a v1.1.0 -m "v1.1.0: aggiunge tcolorbox e MYhref"
git push origin v1.1.0
```

Avvisa chi lavora sui moduli. Non spostare e non cancellare mai un tag già pubblicato: i moduli lo usano come riferimento.

### Passo 8: adozione nei moduli

Ogni modulo passa alla nuova versione quando lo decide chi lo gestisce, non prima di una lezione:

```bash
# in slidenet.json, voce common: "ref": "v1.1.0"
git commit -am "Passo al tema v1.1.0"
python tools/slidenet.py update common
python tools/slidenet.py compose
python tools/slidenet.py check
python tools/slidenet.py build
git push
```

## 5. Cosa non fare

- **Modificare `common/` dentro un modulo.** Le correzioni si fanno qui.
- **Rimuovere o rinominare** colori, macro o ambienti che le sezioni usano, senza una versione maggiore e le istruzioni di migrazione.
- **Cambiare font, dimensioni o colori di base** senza averne valutato l’effetto su moduli diversi.
- **Aggiungere pacchetti pesanti, rari o non necessari.** Ogni pacchetto va installato nell’ambiente di tutti.
- **Inserire immagini con licenza non chiara** o con dati personali o riservati.
- **Forzare il push su `main`** o riscrivere i tag già pubblicati.

## 6. Problemi frequenti

| Sintomo | Causa probabile | Cosa fare |
| --- | --- | --- |
| `update common` segnala modifiche non salvate | `slidenet.json` modificato e non committato | `git commit -am "..."` e rilancia |
| Il pacchetto non viene trovato in compilazione | manca nell’immagine Docker | aggiungilo al `Dockerfile` degli strumenti (pacchetti `texlive-*`), ricostruisci con `docker compose build` e rilascia una nuova versione degli strumenti |
| Dopo l’aggiornamento una sezione non compila | incompatibilità tra la nuova versione e una sezione | correggi nel tema con una patch; se il cambio è voluto, rilascia una versione maggiore con le istruzioni |
| Conflitto durante `update common` | qualcuno ha modificato `common/` nel modulo | ripristina `common/` all’ultima versione della sorgente e riapplica la modifica nella repository del tema |
| Overleaf non trova il pacchetto | versione di TeX Live diversa o pacchetto non incluso | verifica le impostazioni del progetto Overleaf; se necessario scegli un’alternativa |

## 7. Modello di voce per il CHANGELOG

```markdown
## v1.1.0

- Aggiunti: pacchetto tcolorbox (opzione most) e macro \MYhref.
- Compatibilità: solo aggiunte, nessuna migrazione necessaria.
```
