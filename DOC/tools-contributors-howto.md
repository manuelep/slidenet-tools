# Slidenet: contribuire agli strumenti di gestione

*Per chi sviluppa o corregge lo script `slidenet.py` e l’ambiente Docker. Valido per slidenet 1.1.0.*

## 1. Cosa sono gli strumenti

Gli strumenti vivono in una repository propria (`slidenet-tools`) e contengono tutto ciò che serve a gestire sezioni e moduli:

```text
slidenet.py     # lo script a riga di comando
docker/         # Dockerfile, build-tex.sh, check-filenames.sh, compose.yaml
README.md       # uso e regole di rilascio
CHANGELOG.md    # cosa cambia in ogni versione
```

In ogni modulo la cartella `tools/` è una copia collegata a questa repository con `git subtree`, fissata a un tag e aggiornabile con `python tools/slidenet.py update tools`. Nei moduli `tools/` è in **sola lettura**: le modifiche si fanno qui e arrivano ai moduli con una nuova versione.

## 2. Principi di sviluppo

- **Solo libreria standard di Python (3.8 o successivo).** Nessuna dipendenza da installare.
- **Multipiattaforma:** Windows, macOS e Linux. Percorsi con `pathlib` o con `/`, mai `shell=True`, nessun comando specifico di una shell. Domanda di controllo: funziona in PowerShell e in Git Bash?
- **Dipendenze esterne ammesse:** Git (con `git subtree`) e, solo per `build`, Docker.
- **Messaggi in italiano**, chiari e con il passo successivo («usa `publish`»).
- **Errori previsti = `Errore`** con un messaggio utile, senza traceback per chi usa lo strumento.
- **Niente di distruttivo senza conferma** (e un’opzione `--si` per saltarla), e controlli preliminari prima di toccare i file: se un’operazione fallisce a metà, lo stato iniziale va ripristinato (vedi `componente`).
- **Formati stabili.** `slidenet.json` e `modulo.json` non cambiano formato senza una versione maggiore e istruzioni di migrazione.
- **Sicurezza.** I moduli eseguono questo codice: niente `eval` o `exec`, nessun download di codice, nessuna chiamata di rete oltre a Git, argomenti dei comandi sempre passati come liste.

Per restare compatibili con Python 3.8 evita `match`, i tipi scritti come `X | Y`, `str.removeprefix` e l’unione di dizionari con `|` (arrivano con 3.9 e 3.10).

## 3. Ambiente di sviluppo

```bash
git clone https://github.com/ORG/slidenet-tools.git
cd slidenet-tools
python --version                  # 3.8 o successivo
git --version && git subtree -h   # git subtree deve essere disponibile
python -m py_compile slidenet.py  # controllo di sintassi
```

Docker serve solo per provare `build` con una compilazione vera.

## 4. Com’è fatto il codice

| Parte di `slidenet.py` | Contenuto |
| --- | --- |
| Costanti in testa | nomi dei file (`slidenet.json`, `modulo.json`), cartelle, `COMPONENTI`, `VERSIONE` |
| Utilità Git e file | `git()`, `out()`, `richiedi_pulito()`, `head_remoto()`, lettura e scrittura dei manifest |
| Modelli di file | `MODELLO_SEZIONE`, `MODELLO_STANDALONE`, `MODELLO_MAIN` |
| Sezioni proprie | `cmd_new_section`, `cmd_publish`, `cmd_integrate` |
| Sezioni derivate e componenti | `cmd_derive`, `cmd_componente`, `cmd_update`, `cmd_contribute`, `cmd_detach`, `cmd_remove` |
| Rete e stato | `cmd_peer`, `cmd_list`, `cmd_status` |
| Composizione e compilazione | `cmd_compose`, `cmd_check`, `compila` |
| Interfaccia a riga di comando | `costruisci_parser()`, `main()` |

**Idee di fondo dell’architettura**

- Una sezione è una cartella `sezioni/<nome>/` più un branch `sezione/<nome>` creato con `git subtree split --rejoin` e inviato a `origin`. Il collegamento (`--rejoin`) è necessario perché le proposte accettate si possano integrare di nuovo con `git subtree pull`: senza, Git rifiuta di unire storie scollegate.
- Una sezione derivata è una copia ottenuta con `git subtree add` dal branch dell’origine. La provenienza (origine, riferimento, ultimo commit recepito) è in `slidenet.json`.
- `status` confronta il commit registrato con quello remoto (`git ls-remote`) e il contenuto della cartella con l’albero di quel commit: da qui ricava «modifiche locali» e «origine aggiornata».
- `common/` e `tools/` sono derivati come le sezioni, ma protetti: `contribute`, `detach` e `remove` li rifiutano.

## 5. Aggiungere o modificare un comando

1. Scrivi la funzione `cmd_<nome>(a)`: usa `raise Errore(...)` per i casi previsti e restituisci `0`, `None` o un codice di uscita.
2. Registrala in `costruisci_parser()` con nome, descrizione breve in italiano e argomenti.
3. Se tocca la cronologia: `richiedi_subtree()` e `richiedi_pulito()` all’inizio, commit con messaggio chiaro, manifest aggiornato.
4. Aggiorna il *Manuale dei comandi* e, se è un caso d’uso nuovo, la *Guida per i docenti*.
5. Aggiorna `VERSIONE` e il `CHANGELOG.md`.
6. Prova con il banco di prova (paragrafo 6).

Scheletro minimo:

```python
def cmd_esempio(a):
    """Cosa fa, in una riga."""
    m = carica()
    if a.nome not in m["proprie"]:
        raise Errore("'%s' non e' una sezione propria." % a.nome)
    print("fatto")

# in costruisci_parser():
sp = nuovo("esempio", "descrizione breve", cmd_esempio)
sp.add_argument("nome")
```

## 6. Come si prova: il banco di prova

Oggi non c’è una suite di test automatici: si prova con un banco di prova manuale che crea in una cartella temporanea un tema, due moduli e i loro remoti locali, e percorre il ciclo completo. Lo script seguente (bash: Linux, macOS, Git Bash) lo fa in pochi secondi.

```bash
#!/usr/bin/env bash
# Banco di prova: tema, due moduli (A e B), derivazione, proposta, integrazione, aggiornamento.
set -e
TPL=/percorso/del/template     # cartella del template, con in tools/ il tuo slidenet.py modificato
S=$(mktemp -d); cd "$S"
git config --global protocol.file.allow always    # necessario per i remoti locali nelle versioni recenti di Git
export GIT_AUTHOR_NAME=Prova GIT_AUTHOR_EMAIL=prova@example.org
export GIT_COMMITTER_NAME=Prova GIT_COMMITTER_EMAIL=prova@example.org

# repository del tema, con un preambolo minimo
git init -q -b main tema_w
echo '\mode<presentation>' > tema_w/preamble.tex
( cd tema_w && git add . && git commit -qm tema )
git clone -q --bare tema_w tema.git

# due moduli creati dal template, ognuno con il proprio remoto
for X in A B; do
  git init -q --bare mod$X.git
  mkdir mod${X}_w
  ( cd "$TPL" && tar cf - --exclude=__pycache__ . ) | ( cd mod${X}_w && tar xf - )
  ( cd mod${X}_w && git init -q -b main && git add . && git commit -qm base \
      && git remote add origin "$S/mod$X.git" && git push -q origin main )
done
g() { python3 tools/slidenet.py "$@"; }

echo "== A: tema, nuova sezione, pubblicazione"
cd "$S/modA_w"
g tema "$S/tema.git"
g new-section intro --usa
cat > sezioni/intro/intro.tex <<'EOF'
\section{Intro}
\begin{frame}{Intro} Versione di A. \end{frame}
EOF
git add -A && git commit -qm "intro v1" && g publish

echo "== B: derivazione, modifica, proposta"
cd "$S/modB_w"
g tema "$S/tema.git"
g derive "$S/modA.git" intro --usa
cat > sezioni/intro/intro.tex <<'EOF'
\section{Intro}
\begin{frame}{Intro} Versione di A, con aggiunta di B. \end{frame}
EOF
git add -A && git commit -qm "B aggiunge" && g contribute intro --autore prova

echo "== Simulo l'accettazione della proposta sull'origine"
cd "$S" && git clone -q modA.git pr && cd pr
git checkout -q sezione/intro
git fetch -q origin proposta/prova/intro
git merge -q --ff-only FETCH_HEAD && git push -q origin sezione/intro

echo "== A integra e ripubblica; B si aggiorna"
cd "$S/modA_w" && g integrate intro && g publish && g status
cd "$S/modB_w" && g update --si && g status && g check
echo "Banco di prova completato in $S"
```

Alla fine entrambi i moduli devono risultare allineati e `check` deve dire «Controllo superato».

### Casi da provare quando la modifica li riguarda

| Caso | Come provarlo |
| --- | --- |
| Conflitto in `update` | modifica la stessa riga della stessa sezione in A (e pubblica) e in B, poi `update` in B |
| Merge non fast-forward | A pubblica una versione 2 mentre B propone da una versione 1; accetta la proposta con un merge normale invece di `--ff-only` |
| Collegamento di un componente | `componente tools <url> <tag> --si` su una cartella esistente; con un URL sbagliato e con un tag inesistente non deve cambiare nulla |
| Cambio di versione di un componente | cambia `ref` in `slidenet.json`, commit, `update <componente>` |
| Nomi non validi | `new-section Nome-Sbagliato`, `derive` di un nome già presente |
| Compilazione | vedi il finto Docker qui sotto |

### Provare `build` senza Docker

Un finto `docker` nel `PATH` permette di vedere la finestra scorrevole e l’esito senza compilare davvero:

```bash
mkdir -p /tmp/fakebin
cat > /tmp/fakebin/docker <<'EOF'
#!/bin/bash
# finto "docker compose run --rm [-T] latex <file.tex>"
for a in "$@"; do last="$a"; done
stem=$(basename "${last%.tex}"); dir=$(dirname "$last")
for i in $(seq 1 40); do echo "riga $i dell'output di compilazione"; sleep 0.03; done
[ -n "$FAKE_FAIL" ] && { echo "! Undefined control sequence."; exit 12; }
mkdir -p "$dir/dist" && echo pdf > "$dir/dist/$stem.pdf"
EOF
chmod +x /tmp/fakebin/docker

PATH=/tmp/fakebin:$PATH python3 tools/slidenet.py build               # esito [OK]
FAKE_FAIL=1 PATH=/tmp/fakebin:$PATH python3 tools/slidenet.py build  # esito [ERRORE]
```

Per una prova reale usa Docker su un modulo vero: `python tools/slidenet.py build`.

## 7. Versioni e rilascio

Si usano versioni `MAGGIORE.MINORE.PATCH`:

| Tipo | Quando | Esempio |
| --- | --- | --- |
| Maggiore | cambia un formato o la struttura e i moduli devono intervenire | 1.4.0 → 2.0.0 |
| Minore | nuove funzioni compatibili con i moduli esistenti | 1.0.0 → 1.1.0 |
| Patch | correzioni | 1.1.0 → 1.1.1 |

Passi del rilascio:

1. Lavora su un branch, prova con il banco di prova e apri una pull request.
2. Dopo la revisione, aggiorna `VERSIONE` in `slidenet.py` e aggiungi la voce al `CHANGELOG.md` (per una versione maggiore, con le istruzioni di migrazione e i comandi da lanciare nei moduli).
3. Unisci su `main`, poi pubblica il tag:

```bash
python slidenet.py --version          # deve mostrare la nuova versione
git commit -am "Versione 1.2.0"
git tag -a v1.2.0 -m "v1.2.0"
git push origin main v1.2.0
```

4. Aggiorna la copia di `tools/` nel **template**, così i moduli nuovi partono dalla versione corrente.
5. Avvisa chi lavora sui moduli. Non spostare e non cancellare mai un tag già pubblicato.

## 8. Come i moduli adottano la nuova versione

```bash
# in slidenet.json, voce tools: "ref": "v1.2.0"
git commit -am "Passo agli strumenti v1.2.0"
python tools/slidenet.py update tools
python tools/slidenet.py --version
python tools/slidenet.py check
```

Lo script viene sostituito durante `update`: la nuova versione è attiva dal comando successivo. Per questo nei moduli `tools/` non si modifica: un conflitto dentro `slidenet.py` renderebbe inutilizzabile lo strumento che serve a risolverlo.

## 9. Checklist per la pull request

- [ ] Il codice funziona con Python 3.8 e non aggiunge dipendenze.
- [ ] Percorsi e comandi validi su Windows, macOS e Linux.
- [ ] Banco di prova completato, più i casi particolari toccati dalla modifica.
- [ ] Messaggi in italiano, con il prossimo passo.
- [ ] Parser e `--help` aggiornati.
- [ ] *Manuale dei comandi* e, se serve, *Guida per i docenti* aggiornati.
- [ ] `VERSIONE` e `CHANGELOG.md` aggiornati.
- [ ] Nessun cambio ai formati di `slidenet.json` e `modulo.json`, oppure versione maggiore con migrazione.

## 10. La parte Docker

La cartella `docker/` contiene l’ambiente di compilazione:

| File | Ruolo |
| --- | --- |
| `Dockerfile` | immagine con TeX Live: l’elenco dei pacchetti `texlive-*` determina cosa si può compilare |
| `build-tex.sh` | entra nella cartella del file, controlla i nomi e lancia `latexmk` con l’output in `dist/` |
| `check-filenames.sh` | controllo dei nomi dei file (modalità `warn`, `error` o `off` con la variabile `NAME_CHECK`) |
| `compose.yaml` | servizio `latex`, che monta la radice del modulo in `/work` |

Quando il tema ottiene un pacchetto nuovo spesso va aggiunto anche il pacchetto `texlive-*` corrispondente nel `Dockerfile`: in quel caso la modifica agli strumenti e quella al tema vanno rilasciate insieme e in quest’ordine (prima gli strumenti). Per provare un cambio: `docker compose build` e `docker compose run --rm latex main.tex` in un modulo. Per fissare le versioni, la variabile `BASE_IMAGE` del `Dockerfile` può puntare a un’immagine con tag datato.

## 11. Limiti noti e possibili sviluppi

- `contribute` non è abilitato per `common` e `tools`, di proposito: si modificano nelle loro repository.
- `status` non segnala l’uscita di un tag più recente per i componenti fissati a una versione.
- Non ci sono test automatici: il banco di prova è manuale. Si può trasformare in test con `unittest` e repository temporanee.
- Non ci sono Action che eseguano `publish` e `integrate`: si lanciano a mano.
- La console di Windows e una compilazione Docker completa non sono state provate durante lo sviluppo iniziale.
