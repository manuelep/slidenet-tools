# Slidenet: guida per i docenti

*Come costruire, condividere e aggiornare presentazioni modulari. Valido per slidenet 1.1.0.*

## 1. A chi è rivolta e come usarla

Questa guida è per chi scrive e cura i contenuti dei moduli. Non serve conoscere Git a fondo: bastano pochi comandi, e li esegue per te lo strumento `slidenet`.

La guida procede così: prima l’idea di fondo (paragrafo 2), poi la preparazione (3), poi i casi d’uso (4), che puoi consultare uno alla volta, infine le regole e i problemi più frequenti. Per il dettaglio di ogni comando e opzione c’è il *Manuale dei comandi*.

## 2. L’idea in breve

Le presentazioni si costruiscono con dei **mattoncini**: le *sezioni*, ciascuna su un solo argomento. Un **modulo** è una presentazione completa (una lezione, un intervento) fatta con le sezioni scelte per quell’occasione.

- Ogni sezione ha una **casa**, la sua *origine*: il modulo in cui è nata. Chi l’ha scritta ne è il riferimento.
- Chi riusa una sezione ne riceve una **copia collegata** all’origine. La copia non cambia da sola: il tuo modulo resta stabile mentre ci lavori, e lo aggiorni solo quando decidi tu.
- I miglioramenti **tornano all’origine come proposte**, che vengono riviste prima di entrare. Così le correzioni di uno arricchiscono tutti, senza modifiche a sorpresa.
- **Tema grafico e strumenti sono uno solo per tutti** e si cambiano nelle loro repository, non nei moduli.

```text
modulo A (origine di "metodologia")        modulo B
  sezioni/metodologia  ------------------>  sezioni/metodologia   (copia collegata)
          ^                                          |
          |        proposta di modifica (contribute) |
          +------------------------------------------+
```

## 3. Prima di iniziare

**Cosa serve:** Git (con `git subtree`), Python 3.8 o successivo, un account GitHub con accesso alle repository del gruppo e, per compilare i PDF in locale, Docker. In alternativa puoi compilare su Overleaf.

<!-- **Imposta il tuo nome in Git** (compare nelle proposte che invii):

```bash
git config --global user.name "Maria Rossi"
git config --global user.email "maria.rossi@example.org"
``` -->

**Un alias** per scrivere meno (negli esempi di questa guida si usa il comando completo):

```bash
# macOS, Linux, Git Bash
alias slidenet='python tools/slidenet.py'
```

Su Windows, se `python` non funziona, usa `py tools/slidenet.py ...`.

### Il vocabolario essenziale

| Termine | Significato |
| --- | --- |
| Modulo | una presentazione: una repository creata dal template |
| Sezione | un blocco di slide su un argomento, in `sezioni/<nome>/` |
| Sezione propria | l’hai creata tu in questo modulo: ne sei l’origine |
| Sezione derivata | copia collegata di una sezione nata in un altro modulo |
| Peer | un altro modulo della rete, da cui puoi riusare sezioni |
| Proposta | una tua modifica a una sezione altrui, inviata all’origine per la revisione |
| Tema e strumenti | le cartelle `common/` e `tools/`, uguali per tutti e in sola lettura |

### I comandi di tutti i giorni

| Voglio... | Comando |
| --- | --- |
| vedere a che punto sono | `python tools/slidenet.py status` |
| creare una sezione | `python tools/slidenet.py new-section <nome> --usa` |
| rendere disponibile una mia sezione | `python tools/slidenet.py publish` |
| vedere le sezioni disponibili | `python tools/slidenet.py list` |
| riusare una sezione | `python tools/slidenet.py derive <peer> <nome> --usa` |
| proporre una correzione a una sezione altrui | `python tools/slidenet.py contribute <nome>` |
| ricevere le novità | `python tools/slidenet.py update` |
| generare e compilare la presentazione | `python tools/slidenet.py compose` e `python tools/slidenet.py build` |

## 4. I casi d’uso

| Se vuoi... | Vai al caso |
| --- | --- |
| preparare una nuova presentazione | 1 |
| scrivere una sezione nuova | 2 |
| condividere gli aggiornamenti di una tua sezione | 3 |
| usare in un modulo una sezione scritta da altri | 4 |
| lavorare su un modulo già esistente | 5 |
| correggere una sezione altrui e proporre la correzione | 6 |
| ricevere le novità delle sezioni che usi | 7 |
| rivedere e accettare le proposte ricevute (se sei il proprietario) | 8 |
| comporre e compilare il PDF | 9 |
| trasformare una presentazione esistente in un modulo a sezioni | 10 |
| rendere autonoma o togliere una sezione | 11 |
| passare a nuove versioni di strumenti e tema | 12 |
| risolvere un conflitto | 13 |
| prepararti a una lezione | 14 |

### Caso 1. Creare un nuovo modulo

Serve una nuova presentazione. Si parte dalla repository **template**, poi si collegano strumenti e tema.

**Passo 1. Crea la repository dal template e clonala.**

Da GitHub: apri la pagina del template, scegli **Use this template** e poi **Create a new repository** (nome del modulo, visibilità privata). Poi:

```bash
git clone https://github.com/ORG/corso-database.git
cd corso-database
```

Oppure in un solo comando, con la GitHub CLI:

```bash
gh repo create ORG/corso-database --template ORG/slidenet-template --private --clone
cd corso-database
```

**Passo 2. Collega gli strumenti** a una versione fissata. Il template contiene una copia iniziale di `tools/`: il comando la sostituisce con quella della sorgente, così potrai aggiornarla da un unico posto.

```bash
python tools/slidenet.py componente tools https://github.com/ORG/slidenet-tools.git v1.1.0 --si
```

**Passo 3. Collega il tema grafico.**

```bash
python tools/slidenet.py componente common https://github.com/ORG/tema-presentazioni.git v1.0.0
```

I due comandi usano un *tag* (`v1.1.0`, `v1.0.0`): il tuo modulo resta fermo a quella versione finché non decidi di passare a un’altra (caso 12).

**Passo 4. Collega la rete.** Importa l’elenco delle altre repository da una che lo conosce già:

```bash
python tools/slidenet.py peer import https://github.com/ORG/modulo-a.git
python tools/slidenet.py peer ls
```

**Passo 5. Descrivi la presentazione** in `modulo.json`:

```json
{
  "titolo": "Introduzione ai database",
  "sottotitolo": "Concetti di base",
  "autore": "Maria Rossi",
  "data": "marzo 2026",
  "logo": "",
  "chiusura": "",
  "sezioni": []
}
```

Se il tema offre un logo o una slide di chiusura, indica i loro nomi in `logo` e `chiusura`; altrimenti lasciali vuoti. L’elenco delle sezioni si riempirà nei prossimi casi.

**Passo 6. Controlla e invia.**

```bash
python tools/slidenet.py status
git push
```

Se tutto è a posto vedi:

```text
SEZIONE                    TIPO       STATO
common                     tema       allineata
tools                      strumenti  allineata
```

*Facoltativo, per usare Overleaf:* in Overleaf crea un progetto dalla repository GitHub e compila `main.tex`.

### Caso 2. Creare una nuova sezione

**Passo 1. Crea la sezione.**

```bash
python tools/slidenet.py new-section metodologia --titolo "La metodologia" --usa
```

Il nome usa solo minuscole, numeri e `_`. Con `--usa` la sezione viene aggiunta anche a `modulo.json`. Lo strumento crea:

```text
sezioni/metodologia/
  metodologia.tex     # i tuoi frame
  standalone.tex      # per compilarla da sola
  pics/               # le sue immagini
```

**Passo 2. Scrivi i contenuti** in `sezioni/metodologia/metodologia.tex`:

```latex
\section{La metodologia}

\begin{frame}{Obiettivi}
  \begin{itemize}
    \item Primo obiettivo
    \item Secondo obiettivo
  \end{itemize}
\end{frame}

\begin{frame}{Lo schema}
  \includegraphics[width=0.6\textwidth]{schema.png}
\end{frame}
```

Regole per scrivere una sezione:

- il file inizia con `\section{...}` e **non contiene preambolo** né `\usepackage`: pacchetti e macro sono nel tema;
- le immagini stanno in `sezioni/metodologia/pics/` e si citano **per nome semplice** (`schema.png`, non `pics/schema.png`);
- due sezioni dello stesso modulo non devono avere immagini con lo stesso nome;
- maiuscole e minuscole contano: `Schema.PNG` e `schema.png` sono file diversi.

**Passo 3. Provala da sola**, senza compilare tutto il modulo:

```bash
python tools/slidenet.py build sezioni/metodologia/standalone.tex
```

Il PDF è in `sezioni/metodologia/dist/standalone.pdf`.

**Passo 4. Salva e invia.**

```bash
git add -A
git commit -m "Scrivo la sezione metodologia"
git push
```

Per renderla disponibile agli altri moduli vedi il caso 3.

### Caso 3. Condividere gli aggiornamenti di una sezione propria

Hai scritto o modificato una tua sezione e vuoi che gli altri moduli possano usare la versione nuova.

```bash
git add -A
git commit -m "Aggiorno la sezione metodologia"
python tools/slidenet.py publish metodologia
git push
```

`publish` aggiorna il branch pubblico della sezione (`sezione/metodologia`) e lo invia alla repository. Senza nome pubblica tutte le tue sezioni modificate. Controlla l’esito:

```bash
python tools/slidenet.py status
```

```text
SEZIONE                    TIPO       STATO
metodologia                propria    pubblicata
```

Cosa succede agli altri: chi usa la tua sezione vedrà nel proprio `status` «origine aggiornata» e deciderà quando recepire le novità. Nella cronologia compare un commit «Split ‘sezioni/…’ into commit …»: è normale.

*Consiglio:* se il tuo gruppo usa le pull request, pubblica **dopo** l’approvazione (vedi caso 5), così non diffondi versioni non riviste.

### Caso 4. Includere in un modulo una sezione esistente di un altro modulo

**Passo 1. Cerca cosa c’è.**

```bash
python tools/slidenet.py list
```

```text
SEZIONE                      REPOSITORY         QUI
metodologia                  modulo-a           disponibile
risultati                    modulo-b           disponibile
```

Se non vedi il modulo che cerchi, aggiungilo alla rete: `python tools/slidenet.py peer add modulo-c https://github.com/ORG/modulo-c.git`.

**Passo 2. Includila.**

```bash
python tools/slidenet.py derive modulo-a metodologia --usa
```

La sezione compare in `sezioni/metodologia/` come copia collegata a `modulo-a`, ed è aggiunta in coda a `modulo.json`.

**Passo 3. Sistema l’ordine, ricomponi e controlla.**

```bash
# in modulo.json cambia l'ordine dell'elenco "sezioni"
python tools/slidenet.py compose
python tools/slidenet.py build
git add -A && git commit -m "Aggiungo la sezione metodologia" && git push
```

Note:

- I **nomi delle sezioni sono unici**: se nel tuo modulo ne esiste già una con lo stesso nome il comando si ferma e te lo dice.
- Per fissare la sezione a una versione precisa pubblicata dall’origine puoi indicare un tag: `derive modulo-a metodologia --ref v2 --usa`.
- La copia può essere modificata nel tuo modulo; se la modifica vale anche per gli altri, proponila (caso 6).

### Caso 5. Contribuire a un modulo esistente

Il modulo esiste già (lo gestisce il gruppo) e devi migliorarlo o aggiungere materiale. Si lavora su un branch e si chiede la revisione.

**Passo 1. Clona il modulo e crea il tuo branch.**

```bash
git clone https://github.com/ORG/modulo-a.git
cd modulo-a
git switch -c aggiorno-risultati
python tools/slidenet.py status
```

**Passo 2. Lavora.** Secondo cosa devi fare:

| Cosa | Come |
| --- | --- |
| modificare una sezione propria del modulo | cambia i file in `sezioni/<nome>/` |
| aggiungere una sezione nuova | caso 2 |
| aggiungere una sezione di un altro modulo | caso 4 |
| cambiare l’ordine delle sezioni | modifica `modulo.json`, poi `compose` |
| correggere una sezione ricevuta da altri | modifica i file, poi caso 6 |

**Passo 3. Controlla.**

```bash
python tools/slidenet.py check
python tools/slidenet.py compose
python tools/slidenet.py build
```

**Passo 4. Salva e chiedi la revisione.**

```bash
git add -A
git commit -m "Aggiorno la sezione risultati"
git push -u origin aggiorno-risultati
```

Su GitHub apri una *pull request* dal tuo branch verso `main` e attendi la revisione.

**Passo 5. Dopo l’approvazione, condividi le sezioni proprie che hai modificato.**

```bash
git switch main
git pull
python tools/slidenet.py publish
git push
```

Se nel gruppo si lavora direttamente su `main`, salta il branch e la pull request: la sequenza modifica, commit, `publish`, `git push` resta la stessa.

### Caso 6. Correggere una sezione ricevuta da altri e proporre la correzione

Ti accorgi di un errore in una sezione che hai ricevuto da un altro modulo.

**Passo 1. Correggila nel tuo modulo**, modificando i file in `sezioni/<nome>/`, e salva:

```bash
git add -A && git commit -m "Correggo un errore nella sezione metodologia"
```

Per te la correzione vale subito. Per vedere che lo strumento se n’è accorto:

```bash
python tools/slidenet.py status
```

```text
metodologia                derivata   modifiche locali (proponile con contribute metodologia)
```

**Passo 2. Proponila all’origine.**

```bash
python tools/slidenet.py contribute metodologia --pr
```

(Senza `--pr`, o se la GitHub CLI non è installata, lo strumento stampa il link per aprire la pull request.)

```text
Proposta inviata sul branch 'proposta/maria-rossi/metodologia' dell'origine.
Apri la pull request da qui:
  https://github.com/ORG/modulo-a/compare/sezione/metodologia...proposta/maria-rossi/metodologia?expand=1
```

**Passo 3. Attendi la revisione.** Quando l’origine accetta, `status` mostra:

```text
metodologia                derivata   allineata (l'origine ha accolto le tue modifiche: usa update metodologia per registrarlo)
```

Allora lancia `python tools/slidenet.py update metodologia` e è fatta.

Se la modifica serve solo a te e non vuoi proporla, scollega la sezione (caso 11): altrimenti, al prossimo `update`, la tua modifica e quella dell’origine potrebbero entrare in conflitto.

### Caso 7. Ricevere le novità delle sezioni che usi

Se `status` dice «origine aggiornata», qualcuno ha migliorato una sezione che usi. Aggiorna quando ti conviene, non automaticamente:

```bash
python tools/slidenet.py status
python tools/slidenet.py update metodologia     # una sola sezione
python tools/slidenet.py update                 # tutte, dopo conferma
```

Poi ricomponi e controlla il risultato:

```bash
python tools/slidenet.py compose
python tools/slidenet.py build
git push
```

Prima di aggiornare conviene leggere cosa è cambiato (nella cronologia della repository d’origine). Non aggiornare a ridosso di una lezione.

### Caso 8. Rivedere e accettare le proposte ricevute (per i proprietari di una sezione)

Se sei l’origine di una sezione, `status` ti avvisa delle proposte:

```text
metodologia                propria    pubblicata; proposte da rivedere: 1 (proposta/maria-rossi/metodologia)
```

**Passo 1. Rivedi su GitHub.** Apri la pull request dal branch `proposta/...` verso `sezione/metodologia`, leggi le modifiche, commenta e, se vanno bene, accetta con **Merge**. Se non vanno bene, chiudi la pull request spiegando il perché.

**Passo 2. Porta la modifica nella tua cartella e ripubblica.**

```bash
python tools/slidenet.py integrate metodologia
python tools/slidenet.py publish metodologia
git push
```

**Passo 3.** Cancella da GitHub il branch di proposta ormai integrato.

### Caso 9. Comporre e compilare il modulo

```bash
python tools/slidenet.py compose     # genera main.tex da modulo.json
python tools/slidenet.py check       # controlla la coerenza
python tools/slidenet.py build       # compila: il PDF è in dist/main.pdf
```

Durante la compilazione vedi solo una finestra di poche righe che scorrono; alla fine l’esito:

```text
[OK] main.tex compilato in 14.2 s (3 avvisi) -> dist/main.pdf
Output completo: dist/main.build.log
```

Se c’è un errore trovi `[ERRORE]` con le righe principali, e il dettaglio nei log in `dist/`. Opzioni utili: `--righe 20` allarga la finestra, `--completo` mostra tutto l’output.

Fai commit di `main.tex` dopo ogni `compose`: serve a Overleaf e a chi clona la repository. Per compilare una sola sezione: `python tools/slidenet.py build sezioni/<nome>/standalone.tex`.

### Caso 10. Trasformare una presentazione esistente in un modulo a sezioni

Hai un unico file `.tex` lungo e vuoi ricavarne un modulo.

1. **Crea il modulo** (caso 1).
2. **Una sezione per ogni blocco** della presentazione (di solito ogni `\section`): `new-section introduzione --usa`, `new-section metodologia --usa`, e così via, nell’ordine in cui compaiono.
3. **Copia il codice di ogni blocco** nel file `<nome>.tex` corrispondente, a partire dalla sua riga `\section{...}` e **senza preambolo**.
4. **Sposta le immagini** nella cartella `pics/` della sezione che le cita. Se un’immagine serve a più sezioni, copiala in ognuna. Nelle citazioni usa il solo nome del file: `pics/schema.png` e `./pics/schema.png` diventano `schema.png`.
5. **Pacchetti o macro particolari** del vecchio preambolo: se servono, vanno proposti al tema (vedi il documento sulla contribuzione del tema).
6. **Controlla e confronta con l’originale:** `compose`, `check`, `build`, e confronta il numero di pagine e qualche slide.

Errori comuni da correggere in questa fase:

| Sintomo | Causa | Correzione |
| --- | --- | --- |
| immagine non trovata su Docker o Overleaf | maiuscole diverse nel nome (`foto.PNG` citata come `foto.png`) | cita il nome esatto del file |
| errore su un testo con `#` | in LaTeX `#` va scritto `\#` | `\#1` invece di `#1` |
| «Lonely \\item» | un `\item` fuori da una lista | metti il testo dentro `\begin{itemize}...\end{itemize}` |
| «Environment items undefined» | `\begin{items}` al posto di `\begin{itemize}` | correggi il nome |

### Caso 11. Rendere autonoma una sezione, o toglierla

**Scollegare una sezione dall’origine** (le tue esigenze sono ormai diverse): la copia diventa una tua sezione propria, con un nuovo nome.

```bash
python tools/slidenet.py detach metodologia metodologia_avanzata
python tools/slidenet.py publish metodologia_avanzata
git push
```

Il nome originale resta all’origine: i nomi sono unici nella rete, per questo serve un nome nuovo.

**Togliere una sezione dal modulo:**

```bash
python tools/slidenet.py remove metodologia
git push
```

Elimina la cartella e le voci in `modulo.json` e `slidenet.json`. Se la sezione era tua, il suo branch pubblico resta su GitHub finché non lo cancelli.

### Caso 12. Passare a nuove versioni di strumenti e tema

Ogni modulo è fissato a una versione di strumenti e tema, e passa alla successiva quando decide chi lo gestisce. Quando esce una versione nuova (leggi il suo `CHANGELOG.md`):

```bash
# in slidenet.json, nella voce "tools" (o "common"), cambia "ref" con il nuovo tag, ad esempio "v1.2.0"
git commit -am "Passo agli strumenti v1.2.0"
python tools/slidenet.py update tools
python tools/slidenet.py --version
python tools/slidenet.py compose
python tools/slidenet.py check
```

Il commit prima di `update` è necessario: il comando richiede che non ci siano modifiche non salvate. **Non modificare mai a mano** `tools/` e `common/`: le correzioni si fanno nelle loro repository.

### Caso 13. Risolvere un conflitto

Un *conflitto* significa che tu e l’origine avete modificato le stesse righe di un file: lo strumento si ferma e ti chiede di scegliere. Succede durante `update` o `integrate`.

```bash
git status        # elenca i file in conflitto
```

Apri ciascun file: troverai dei marcatori come questi.

```text
<<<<<<< HEAD
Il testo della tua versione.
=======
Il testo dell'origine.
>>>>>>> branch-dell-origine
```

Scegli il testo giusto (o scrivine uno che unisca i due) e **cancella le tre righe di marcatori**. Poi:

```bash
git add -A
git commit                          # conferma la risoluzione
python tools/slidenet.py update     # rilancia per registrare l'aggiornamento
```

Se vuoi lasciar perdere e tornare indietro: `git merge --abort`.

### Caso 14. Prima di una lezione

- [ ] `python tools/slidenet.py status`: nessuna sorpresa, niente aggiornamenti dell’ultimo minuto.
- [ ] `python tools/slidenet.py check`, `compose` e `build`: il PDF si genera senza errori. Guardalo.
- [ ] Tutto salvato e inviato: `git status` pulito, `git push` fatto, `main.tex` aggiornato.
- [ ] Un *tag* per ricordare la versione usata, se vuoi poterla ritrovare:

```bash
git tag -a lezione-2026-03 -m "Versione usata per la lezione di marzo 2026"
git push origin lezione-2026-03
```

## 5. Le regole d’oro

1. **Fai commit prima di ogni comando di slidenet che modifica la repository.** Se ci sono modifiche non salvate, lo strumento si ferma e te lo dice.
2. **Non aggiornare a sorpresa.** Usa `status`, poi `update`. Un modulo pronto per una lezione non si aggiorna.
3. **Le correzioni alle sezioni altrui passano da `contribute`**, non restano solo nel tuo modulo.
4. **Non modificare a mano** `main.tex`, `slidenet.json`, `tools/` e `common/`, né i branch `sezione/*`.
5. **Non rinominare né spostare a mano** le cartelle in `sezioni/`: usa `detach` o `remove`.
6. **Riusa sempre dall’origine.** Se una sezione nasce nel modulo A, derivala da A, anche se la trovi in un altro modulo.
7. **Pacchetti e macro nuovi** si propongono al tema, con una revisione: le sezioni devono compilare in qualunque modulo.
8. **Una sezione, un argomento.** Sezioni piccole e coerenti si riusano più facilmente.

## 6. Problemi frequenti

| Messaggio o sintomo | Cosa fare |
| --- | --- |
| «Ci sono modifiche non salvate» | `git add -A && git commit -m "..."` e rilancia il comando |
| `update` segnala un conflitto | caso 13 |
| `publish` rifiuta l’invio | qualcuno ha scritto sul branch della sezione: lancia `integrate <nome>` e poi `publish` |
| `derive` dice che il branch non esiste | l’origine non ha pubblicato la sezione, o il nome è sbagliato: controlla con `list` |
| «Esiste già una sezione chiamata …» | il nome è già in uso nel modulo: scegline un altro o usa `detach` o `remove` |
| Manca `common/preamble.tex` | il tema non è collegato: `python tools/slidenet.py componente common <url> <tag>` |
| Un’immagine non compare o è sbagliata | probabile nome duplicato tra sezioni o maiuscole diverse: `python tools/slidenet.py check` |
| Docker non è installato | installa Docker oppure compila su Overleaf |
| Nella cronologia compaiono commit «Split ‘sezioni/…’» | è normale: li crea `publish` |
| Richiesta di password per una repository privata | verifica di avere accesso alla repository dell’origine con le tue credenziali Git |

Se qualcosa non è chiaro, il dettaglio di ogni comando è nel *Manuale dei comandi*; per proporre modifiche al tema o allo strumento, vedi i due documenti sulla contribuzione.
