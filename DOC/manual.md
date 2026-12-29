# Slidenet: manuale dei comandi

*Valido per slidenet 1.1.0. Lo strumento si lancia con `python tools/slidenet.py`.*

## 1. Come usare questo manuale

Questo documento descrive ogni comando di slidenet: a cosa serve, la sintassi, le opzioni, cosa modifica nella repository e un esempio. I percorsi passo-passo per i casi d’uso più comuni sono nella *Guida per i docenti*; chi vuole intervenire sul tema o sullo strumento trova gli altri due documenti dedicati.

### Come si lancia un comando

```bash
python tools/slidenet.py <comando> [argomenti] [opzioni]
```

- Su Windows, se `python` non viene riconosciuto, usa `py tools/slidenet.py ...`.
- Si può lanciare da qualunque cartella della repository: lo script risale da solo alla radice.
- Aiuto: `--help` mostra l’elenco dei comandi, `<comando> --help` il dettaglio di uno, `--version` la versione in uso.
- Per scrivere meno, definisci un alias nel profilo della tua shell:

```bash
# macOS, Linux, Git Bash
alias slidenet='python tools/slidenet.py'
```

```powershell
# PowerShell
function slidenet { python tools/slidenet.py @args }
```

Negli esempi di questo manuale si usa sempre il comando completo.

**Requisiti:** Git con `git subtree` (incluso in Git per Windows e nelle versioni recenti su macOS e Linux), Python 3.8 o successivo, Docker solo per compilare i PDF.

## 2. Concetti e convenzioni

| Termine | Significato |
| --- | --- |
| **Modulo** | una presentazione completa (una lezione, un intervento): è una repository creata dal template |
| **Sezione** | un blocco di slide su un solo argomento, in `sezioni/<nome>/` |
| **Sezione propria** | nata in questa repository: questa è la sua *origine* |
| **Sezione derivata** | copia collegata di una sezione la cui origine è un’altra repository |
| **Origine** | la repository che possiede una sezione e la pubblica sul branch `sezione/<nome>` |
| **Peer** | un’altra repository della rete, da cui si possono riusare sezioni |
| **Componente** | `common/` (tema grafico) o `tools/` (strumenti): cartelle condivise, collegate a una repository sorgente e in sola lettura nei moduli |
| **Proposta** | una modifica a una sezione derivata, inviata all’origine sul branch `proposta/<autore>/<nome>` |

**Nomi delle sezioni.** Solo lettere minuscole, numeri e `_`, con inizio da lettera o numero (esempi: `introduzione`, `sistemi_di_riferimento`). Non si possono usare `common` e `tools`. I nomi sono unici nell’intera rete: due sezioni con lo stesso nome non possono stare nello stesso modulo.

**Albero pulito.** Molti comandi lavorano sulla cronologia di Git e richiedono che non ci siano modifiche non salvate nei file tracciati. Se `git status` mostra modifiche, fai prima `git add -A && git commit -m "..."` (oppure `git stash`).

## 3. Panoramica dei comandi

| Comando | A cosa serve | Albero pulito | Crea commit |
| --- | --- | --- | --- |
| `new-section` | crea una sezione propria | sì | sì |
| `publish` | pubblica le sezioni proprie perché altri le riusino | sì | sì |
| `integrate` | porta nella cartella le modifiche arrivate sul branch della sezione | sì | sì |
| `derive` | riusa una sezione di un’altra repository | sì | sì |
| `update` | aggiorna sezioni derivate, tema e strumenti | sì | sì |
| `contribute` | invia le tue modifiche a una sezione derivata come proposta | no | no (scrive sul remoto) |
| `detach` | rende propria una sezione derivata | sì | sì |
| `remove` | toglie una sezione dalla repository | sì | sì |
| `list` | elenca le sezioni disponibili nella rete | no | no |
| `peer` | gestisce l’elenco delle repository della rete | no | sì (add, rm, import) |
| `componente` / `tema` | collega `common/` o `tools/` alla loro sorgente | sì | sì |
| `status` | mostra lo stato di ogni sezione | no | no |
| `compose` | genera `main.tex` da `modulo.json` | no | no |
| `check` | controlla la coerenza della repository | no | no |
| `build` | compila un file `.tex` con Docker | no | no |

## 4. Riferimento dei comandi

### 4.1 Sezioni proprie

#### `new-section`

**A cosa serve.** Crea una sezione nuova, già pronta per essere scritta e condivisa.

```bash
python tools/slidenet.py new-section <nome> [--titolo "Titolo"] [--usa] [--solo-locale]
```

| Argomento / opzione | Significato |
| --- | --- |
| `<nome>` | nome della sezione (vedi le regole nei concetti) |
| `--titolo` | titolo mostrato nella slide; se manca viene ricavato dal nome |
| `--usa` | aggiunge la sezione anche a `modulo.json` (in fondo all’elenco) |
| `--solo-locale` | non invia il branch a `origin` |

**Cosa fa.**

1. Crea `sezioni/<nome>/` con `<nome>.tex` (una `\section` e un frame di esempio), `standalone.tex` (per compilarla da sola) e `pics/`.
2. La registra come propria in `slidenet.json`.
3. Fa il commit `Nuova sezione <nome>`.
4. Crea il branch `sezione/<nome>` e lo invia a `origin`, così altri moduli possono derivarla.

```bash
python tools/slidenet.py new-section metodologia --titolo "La metodologia" --usa
```

#### `publish`

**A cosa serve.** Rende disponibili agli altri moduli le ultime modifiche alle tue sezioni proprie.

```bash
python tools/slidenet.py publish [nome ...]
```

Senza nomi pubblica tutte le sezioni proprie. Per ognuna confronta la cartella con il branch `sezione/<nome>`: se sono diverse aggiorna il branch e lo invia a `origin`; se sono uguali non fa nulla. Il comando aggiunge alla cronologia un commit di collegamento («Split ‘sezioni/…’ into commit …»): è normale e serve a poter integrare in seguito le proposte altrui.

```bash
python tools/slidenet.py publish metodologia
```

**Attenzione.** Se l’invio viene rifiutato, qualcuno ha scritto sul branch (di solito una proposta accettata): lancia prima `integrate`. Il comando non vale per le sezioni derivate: si pubblicano dalla loro origine.

#### `integrate`

**A cosa serve.** Per il proprietario di una sezione: porta nella cartella `sezioni/<nome>/` le modifiche arrivate sul branch `sezione/<nome>` di `origin`, ad esempio una proposta accettata con un merge.

```bash
python tools/slidenet.py integrate [nome ...]
```

Se il contenuto della cartella è già uguale al branch scrive «nessuna novità»; altrimenti unisce le modifiche (commit `Integra le modifiche arrivate su sezione/<nome>`) e riallinea il branch locale. Se ci sono conflitti, lo script si ferma: risolvili, fai il commit e rilancia il comando. Alla fine ricorda di lanciare `publish`.

```bash
python tools/slidenet.py integrate metodologia
python tools/slidenet.py publish metodologia
```

### 4.2 Sezioni derivate

#### `derive`

**A cosa serve.** Riusa in questo modulo una sezione che esiste in un’altra repository.

```bash
python tools/slidenet.py derive <origine> <nome> [--ref RIF] [--usa]
```

| Argomento / opzione | Significato |
| --- | --- |
| `<origine>` | nome di un peer (vedi `peer ls`) oppure l’URL della repository |
| `<nome>` | nome della sezione da riusare |
| `--ref` | branch o tag da usare; se manca, il branch `sezione/<nome>` |
| `--usa` | aggiunge la sezione a `modulo.json` |

**Cosa fa.** Controlla che il nome non esista già e che il branch d’origine esista, copia la sezione in `sezioni/<nome>/` con `git subtree add` e registra la provenienza (origine, riferimento, commit) in `slidenet.json`.

```bash
python tools/slidenet.py derive modulo-a metodologia --usa
python tools/slidenet.py derive https://github.com/ORG/modulo-a.git risultati
```

#### `update`

**A cosa serve.** Porta nel modulo le novità dell’origine per le sezioni derivate e per i componenti (`common`, `tools`). Non avviene mai in automatico: decidi tu quando.

```bash
python tools/slidenet.py update [nome ...] [--si]
```

| Argomento / opzione | Significato |
| --- | --- |
| `nome ...` | elementi da aggiornare; senza nomi, **tutti** (sezioni derivate, `common` e `tools`) |
| `--si` | non chiedere conferma (la conferma è richiesta solo quando non indichi nomi) |

Per ogni elemento confronta l’ultimo commit dell’origine con quello registrato: se coincidono scrive «già aggiornata», altrimenti unisce le novità. Se la tua copia e l’origine hanno modificato le stesse righe, lo script segnala il conflitto: apri i file, scegli il testo giusto, `git add -A`, `git commit`, poi rilancia `update`.

Per i componenti il riferimento (`ref`) è quello registrato in `slidenet.json`: per passare a un’altra versione modifica quel campo, fai il commit della modifica (il comando richiede che non ci siano modifiche non salvate) e lancia `update <componente>`.

```bash
python tools/slidenet.py update                # tutte le sezioni derivate e i componenti, con conferma
python tools/slidenet.py update metodologia    # solo una sezione
python tools/slidenet.py update tools --si     # solo gli strumenti, senza conferma
```

#### `contribute`

**A cosa serve.** Propone all’origine le modifiche che hai fatto a una sezione derivata.

```bash
python tools/slidenet.py contribute <nome> [--autore NOME] [--pr]
```

| Opzione | Significato |
| --- | --- |
| `--autore` | nome usato nel branch di proposta (altrimenti la variabile `SLIDENET_AUTORE`, poi `git config user.name`) |
| `--pr` | apre la pull request con la GitHub CLI (`gh`), se installata |

Se la tua cartella è identica all’origine scrive che non c’è nulla da proporre. Altrimenti invia il branch `proposta/<autore>/<nome>` all’origine e, se l’origine è su GitHub, stampa il link per aprire la pull request. Il comando non modifica il tuo modulo e non funziona per `common` e `tools`.

```bash
python tools/slidenet.py contribute metodologia --autore "Maria Rossi" --pr
```

#### `detach`

**A cosa serve.** Rende autonoma una sezione derivata, con un nuovo nome, quando le tue esigenze divergono da quelle dell’origine.

```bash
python tools/slidenet.py detach <nome> <nuovo_nome>
```

Il nuovo nome deve essere diverso dall’originale (appartiene all’origine) e libero. Il comando rinomina la cartella e il file `.tex`, aggiorna `standalone.tex` e `modulo.json`, registra la sezione come propria e fa il commit. Poi pubblicala con `publish`.

```bash
python tools/slidenet.py detach metodologia metodologia_avanzata
python tools/slidenet.py publish metodologia_avanzata
```

#### `remove`

**A cosa serve.** Toglie una sezione dal modulo.

```bash
python tools/slidenet.py remove <nome> [--si]
```

Elimina la cartella e le voci in `slidenet.json` e `modulo.json`, e fa il commit. Per una sezione propria chiede conferma (`--si` per saltarla); per una derivata no. Il branch `sezione/<nome>` di una sezione propria resta su `origin`: cancellalo tu se non serve più.

### 4.3 La rete di repository

#### `list`

**A cosa serve.** Mostra quali sezioni sono pubblicate dalle altre repository.

```bash
python tools/slidenet.py list [peer-o-url]
```

```text
SEZIONE                      REPOSITORY         QUI
metodologia                  modulo-a           disponibile
risultati                    modulo-b           gia' presente
```

Senza argomento interroga tutti i peer. «già presente» indica che hai già una sezione con quel nome (propria o derivata).

#### `peer`

**A cosa serve.** Gestisce l’elenco delle repository della rete memorizzato in `slidenet.json`.

```bash
python tools/slidenet.py peer ls
python tools/slidenet.py peer add <nome> <url>
python tools/slidenet.py peer rm <nome>
python tools/slidenet.py peer import <url>
```

| Azione | Effetto |
| --- | --- |
| `ls` | elenca i peer |
| `add <nome> <url>` | aggiunge un peer |
| `rm <nome>` | rimuove un peer |
| `import <url>` | legge i peer dalla repository indicata (ramo `main`) e li aggiunge, insieme alla repository stessa, saltando i duplicati |

`add`, `rm` e `import` creano un commit.

```bash
python tools/slidenet.py peer import https://github.com/ORG/modulo-a.git
python tools/slidenet.py peer add modulo-b https://github.com/ORG/modulo-b.git
```

### 4.4 Componenti condivisi

#### `componente`

**A cosa serve.** Collega `common/` (tema) o `tools/` (strumenti) alla repository sorgente, così da poterli aggiornare con `update`.

```bash
python tools/slidenet.py componente <common|tools> <origine> [rif] [--si]
```

| Argomento / opzione | Significato |
| --- | --- |
| `<common\|tools>` | la cartella da collegare |
| `<origine>` | URL della repository sorgente (o nome di un peer) |
| `rif` | branch o tag; se manca, `main`. Per `tools` è consigliato un tag |
| `--si` | non chiedere conferma se la cartella esiste già |

Se la cartella esiste (ad esempio la copia di `tools/` che arriva dal template) la sostituisce con quella della sorgente: le modifiche locali vanno perse, per questo chiede conferma. Prima di toccare qualunque file controlla che l’URL e il riferimento esistano; se il collegamento non riesce dopo la rimozione, ripristina la situazione precedente.

```bash
python tools/slidenet.py componente tools https://github.com/ORG/slidenet-tools.git v1.1.0 --si
python tools/slidenet.py componente common https://github.com/ORG/tema-presentazioni.git v1.0.0 --si
```

Dopo il collegamento **non modificare** `common/` e `tools/` nel modulo: si cambiano nelle loro repository (vedi i documenti sulla contribuzione).

#### `tema`

Scorciatoia di `componente common`: `python tools/slidenet.py tema <origine> [rif] [--si]`.

### 4.5 Stato, composizione e compilazione

#### `status`

**A cosa serve.** Mostra lo stato di ogni sezione e dei componenti.

```bash
python tools/slidenet.py status
```

```text
SEZIONE                    TIPO       STATO
introduzione               propria    pubblicata
metodologia                derivata   origine aggiornata (usa update metodologia)
common                     tema       allineata
tools                      strumenti  allineata
```

Il significato di ogni stato è nel paragrafo 6.

#### `compose`

**A cosa serve.** Genera `main.tex` a partire da `modulo.json`.

```bash
python tools/slidenet.py compose
```

Richiede `common/preamble.tex` e che ogni sezione elencata esista. Il file generato contiene il preambolo del tema, il titolo, la slide del titolo (con l’eventuale logo), i richiami alle sezioni nell’ordine indicato e l’eventuale chiusura. Costruisce anche il `\graphicspath` con le cartelle `pics/` delle sezioni e segnala se due sezioni hanno immagini con lo stesso nome. Rigeneralo ogni volta che cambi `modulo.json`, e fai commit di `main.tex`. Non modificarlo a mano.

#### `check`

**A cosa serve.** Controlla la coerenza della repository.

```bash
python tools/slidenet.py check [--compila]
```

| Controllo | Esito |
| --- | --- |
| sezione registrata ma senza cartella o senza `<nome>.tex` | errore |
| `common/preamble.tex` mancante | errore |
| `modulo.json` cita una sezione che non c’è | errore |
| immagini con lo stesso nome in sezioni diverse o nel tema | errore |
| `standalone.tex` mancante | avviso |
| cartella in `sezioni/` non registrata in `slidenet.json` | avviso |

Con errori esce con codice 1. Con `--compila` compila anche lo `standalone.tex` di ogni sezione (serve Docker), con una riga di esito per sezione.

#### `build`

**A cosa serve.** Compila un file `.tex` in un contenitore Docker.

```bash
python tools/slidenet.py build [file.tex] [--righe N] [--completo]
```

| Argomento / opzione | Significato |
| --- | --- |
| `file.tex` | percorso del file dalla radice del modulo; se manca, `main.tex` |
| `--righe N` | altezza della finestra di output durante la compilazione (default 8) |
| `--completo` | mostra tutto l’output, senza finestra |

In un terminale interattivo mostra una finestra di poche righe che scorrono con un indicatore di avanzamento, poi solo l’esito: `[OK]` con il percorso del PDF, oppure `[ERRORE]` con gli errori LaTeX principali. Fuori da un terminale (CI, redirezioni) stampa solo l’esito. L’output integrale è salvato in `dist/<nome>.build.log` e il log di LaTeX in `dist/<nome>.log`, nella cartella del file compilato.

```bash
python tools/slidenet.py build
python tools/slidenet.py build sezioni/metodologia/standalone.tex --righe 15
```

L’equivalente senza lo script è `docker compose run --rm latex <file.tex>`. Il controllo dei nomi dei file nel contenitore si regola con la variabile `NAME_CHECK`: `warn` (predefinito), `error` o `off`.

## 5. File di configurazione

### `slidenet.json` (gestito dallo script)

```json
{
  "versione": 1,
  "rete": [{"nome": "modulo-a", "url": "https://github.com/ORG/modulo-a.git"}],
  "proprie": ["introduzione"],
  "derivati": {
    "metodologia": {
      "prefisso": "sezioni/metodologia",
      "origine": "https://github.com/ORG/modulo-a.git",
      "ref": "sezione/metodologia",
      "commit": "<hash dell'ultimo commit dell'origine recepito>"
    }
  }
}
```

Non va modificato a mano, con una sola eccezione: il campo `ref` di un componente, per passare a un’altra versione.

### `modulo.json` (si modifica a mano)

```json
{
  "titolo": "Introduzione ai database",
  "sottotitolo": "Concetti di base",
  "autore": "Maria Rossi",
  "data": "marzo 2026",
  "logo": "logo.png",
  "chiusura": "greetings",
  "sezioni": ["introduzione", "metodologia", "risultati"]
}
```

| Campo | Significato |
| --- | --- |
| `titolo`, `sottotitolo` | compaiono nella slide del titolo |
| `autore` | facoltativo; se vuoto vale il valore predefinito del tema |
| `data` | testo libero; `auto` stampa la data di compilazione |
| `logo` | facoltativo: nome di un’immagine (in `common/pics/` o in una sezione) mostrata sotto il titolo |
| `chiusura` | facoltativo: nome di un file `.tex` del tema (senza estensione) incluso alla fine |
| `sezioni` | elenco ordinato delle sezioni del modulo |

## 6. Gli stati mostrati da `status`

| Tipo | Stato | Significato e cosa fare |
| --- | --- | --- |
| propria | pubblicata | il branch `sezione/<nome>` è allineato alla cartella: nulla da fare |
| propria | non pubblicata | il branch non esiste ancora: `publish` |
| propria | modifiche da pubblicare | la cartella è cambiata dopo l’ultima pubblicazione: `publish` |
| propria | branch non ancora inviato a origin | esiste solo in locale: `publish` |
| propria | push mancante | il branch locale è più avanti di quello remoto: `publish` |
| propria | novità sul branch remoto | qualcuno ha scritto sul branch (una proposta accettata): `integrate` |
| propria | proposte da rivedere: N | ci sono branch `proposta/…` all’origine che non sono ancora stati integrati |
| derivata o componente | allineata | uguale all’origine |
| derivata o componente | origine aggiornata | l’origine ha novità: `update <nome>` quando vuoi |
| derivata | modifiche locali | hai modificato la copia: valuta `contribute <nome>` |
| derivata | origine aggiornata e modifiche locali | cambiate entrambe: `update`, poi controlla gli eventuali conflitti |
| derivata | allineata (l’origine ha accolto le tue modifiche) | la tua proposta è stata accettata: `update <nome>` per registrarlo |
| derivata | origine non raggiungibile | problema di rete o permessi |
| derivata | il branch d’origine non esiste più | l’origine ha rinominato o cancellato la sezione |

Con un tag fissato nel campo `ref` di un componente, `status` non segnala l’uscita di un tag più recente: controlla le release della repository sorgente.

## 7. Variabili d’ambiente e codici di uscita

| Variabile | Effetto |
| --- | --- |
| `SLIDENET_AUTORE` | nome predefinito per il branch di `contribute` |
| `NAME_CHECK` | controllo dei nomi dei file in compilazione: `warn`, `error`, `off` |
| `NO_COLOR` | disattiva i colori nell’output di `build` |
| `TERM=dumb` | disattiva la finestra scorrevole di `build` |

| Codice | Significato |
| --- | --- |
| 0 | operazione riuscita |
| 1 | errore previsto: il messaggio `Errore: ...` spiega la causa; anche `check` con errori |
| 130 | interruzione con Ctrl-C |
| altro | `build`: è il codice di uscita della compilazione |

## 8. Errori frequenti

| Messaggio (in sintesi) | Causa | Cosa fare |
| --- | --- | --- |
| Ci sono modifiche non salvate | albero non pulito | `git add -A && git commit -m "..."` e rilancia |
| git subtree non è disponibile | Git troppo vecchio o incompleto | aggiorna Git |
| Esiste già una sezione chiamata … | nome già in uso nel modulo | scegli un altro nome, oppure `detach` / `remove` |
| Il branch … non esiste in … | l’origine non ha pubblicato la sezione, o il nome è sbagliato | `list <peer>` per vedere cosa c’è |
| Conflitto o errore aggiornando … | stesse righe modificate da te e dall’origine | risolvi i conflitti, commit, rilancia `update` |
| Push del branch non riuscito | il branch remoto ha commit che non hai | `integrate <nome>`, poi `publish` |
| Manca common/preamble.tex | tema non collegato | `componente common <url> <rif> --si` |
| Docker non è installato | `docker` non è nel PATH | installa Docker oppure compila su Overleaf |
| Nome non valido | caratteri non ammessi o nome riservato | usa minuscole, numeri e `_` |
