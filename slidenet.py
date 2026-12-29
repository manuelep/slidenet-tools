#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slidenet.py - gestione di presentazioni beamer modulari, composte da sezioni riutilizzabili
e collegate fra repository diverse con git subtree.

Solo libreria standard di Python (3.8 o successivo) e git (con git subtree).
Uso:   python tools/slidenet.py <comando> [opzioni]      (su Windows anche:  py tools/slidenet.py ...)
Aiuto: python tools/slidenet.py --help      python tools/slidenet.py <comando> --help
Guida completa: README.md nella radice della repository.
"""
import argparse
import filecmp
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path

MANIFEST = "slidenet.json"      # gestito dallo script: provenienza delle sezioni e rete di repo
MODULO = "modulo.json"      # modificabile a mano: titolo e ordine delle sezioni del modulo
SEZ_DIR = "sezioni"
VERSIONE = "1.4.1"
TEMA_DIR = "common"
TOOLS_DIR = "tools"
COMPONENTI = (TEMA_DIR, TOOLS_DIR)   # cartelle condivise, collegate a una repository sorgente
ETICHETTE_COMPONENTI = {TEMA_DIR: "tema", TOOLS_DIR: "strumenti"}
NOME_RE = re.compile(r"^[a-z0-9][a-z0-9_]*$")
NOMI_RISERVATI = {"common", "tools"}
ESTENSIONI_IMMAGINI = {".png", ".jpg", ".jpeg", ".pdf", ".gif", ".svg", ".eps"}


class Errore(Exception):
    """Errore atteso, da mostrare all'utente senza traceback."""


# ----------------------------------------------------------------------------
# git e file di appoggio
# ----------------------------------------------------------------------------
def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        dettaglio = testo(r)
        raise Errore("git %s non riuscito:\n%s" % (" ".join(args), dettaglio))
    return r


def testo(r):
    return ("%s\n%s" % (r.stdout, r.stderr)).strip()


def out(*args, check=True):
    return git(*args, check=check).stdout.strip()


def vai_alla_radice():
    r = git("rev-parse", "--show-toplevel", check=False)
    if r.returncode != 0:
        raise Errore("Questa cartella non e' dentro una repository git.")
    os.chdir(r.stdout.strip())


def richiedi_subtree():
    r = git("subtree", "-h", check=False)
    if "git subtree" not in (r.stdout + r.stderr):
        raise Errore("git subtree non e' disponibile. Aggiorna git (e' incluso nelle versioni recenti).")


def richiedi_pulito():
    if out("status", "--porcelain", "--untracked-files=no"):
        raise Errore("Ci sono modifiche non salvate. Fai prima un commit (o uno stash) e riprova.")


def commit_se_serve(messaggio, *file):
    for f in file:
        if Path(f).exists():
            git("add", f)
    if git("diff", "--cached", "--quiet", check=False).returncode != 0:
        git("commit", "-m", messaggio)


def carica():
    p = Path(MANIFEST)
    if not p.exists():
        return {"versione": 1, "rete": [], "proprie": [], "derivati": {}}
    m = json.loads(p.read_text(encoding="utf-8"))
    m.setdefault("rete", [])
    m.setdefault("proprie", [])
    m.setdefault("derivati", {})
    return m


def salva(m):
    Path(MANIFEST).write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def carica_modulo():
    p = Path(MODULO)
    if not p.exists():
        return {"titolo": "Titolo della presentazione", "sottotitolo": "", "autore": "", "data": "auto",
                "logo": "", "chiusura": "", "sezioni": []}
    return json.loads(p.read_text(encoding="utf-8"))


def salva_modulo(mod):
    Path(MODULO).write_text(json.dumps(mod, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def aggiungi_al_modulo(nome):
    mod = carica_modulo()
    if nome not in mod["sezioni"]:
        mod["sezioni"].append(nome)
        salva_modulo(mod)


def valida_nome(nome):
    if nome in NOMI_RISERVATI or not NOME_RE.match(nome):
        raise Errore("Nome non valido: '%s'. Usa solo minuscole, numeri e _ (inizia con lettera o numero), "
                     "e non usare i nomi riservati: %s." % (nome, ", ".join(sorted(NOMI_RISERVATI))))


def slug(testo):
    return re.sub(r"[^a-z0-9]+", "-", testo.lower()).strip("-") or "autore"


def prefisso_sezione(nome):
    return "%s/%s" % (SEZ_DIR, nome)


def albero(rif):
    """Hash dell'albero di un riferimento (es. 'HEAD:sezioni/datum'); None se non esiste."""
    r = git("rev-parse", "--verify", "--quiet", rif, check=False)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def oggetto_presente(sha):
    return git("cat-file", "-e", "%s^{commit}" % sha, check=False).returncode == 0


def risolvi_url(valore, m):
    for p in m["rete"]:
        if p["nome"] == valore:
            return p["url"]
    return valore


def head_remoto(url, ref):
    """SHA della punta di un branch (o tag) remoto; None se non esiste."""
    r = git("ls-remote", url, "refs/heads/%s" % ref, "refs/tags/%s" % ref, check=False)
    if r.returncode != 0:
        raise Errore("Impossibile raggiungere %s:\n%s" % (url, r.stderr.strip()))
    righe = [l.split() for l in r.stdout.splitlines() if l.strip()]
    for sha, nome in righe:
        if nome.startswith("refs/heads/"):
            return sha
    return righe[0][0] if righe else None


def rami_remoti(url):
    r = git("ls-remote", "--heads", url, check=False)
    if r.returncode != 0:
        raise Errore("Impossibile raggiungere %s:\n%s" % (url, r.stderr.strip()))
    risultato = {}
    for l in r.stdout.splitlines():
        parti = l.split()
        if len(parti) == 2 and parti[1].startswith("refs/heads/"):
            risultato[parti[1][len("refs/heads/"):]] = parti[0]
    return risultato


def url_origin():
    r = git("remote", "get-url", "origin", check=False)
    return r.stdout.strip() if r.returncode == 0 else None


def repo_github(url):
    """('org', 'repo') se l'URL e' di GitHub, altrimenti None."""
    mm = re.search(r"github\.com[:/]+([^/]+)/([^/]+?)(?:\.git)?/?$", url)
    return (mm.group(1), mm.group(2)) if mm else None


def conferma(domanda, si):
    if si:
        return True
    if not sys.stdin.isatty():
        raise Errore("Serve una conferma: rilancia il comando con --si.")
    return input("%s [s/N] " % domanda).strip().lower() in ("s", "si", "y", "yes")


# ----------------------------------------------------------------------------
# modelli di file
# ----------------------------------------------------------------------------
MODELLO_SEZIONE = r"""\section{@TITOLO@}

\begin{frame}{Primo frame}
  Contenuto della sezione.
\end{frame}
"""

MODELLO_STANDALONE = r"""% Compila la sezione da sola:  python tools/slidenet.py build sezioni/@NOME@/standalone.tex
\documentclass{beamer}
\makeatletter\def\input@path{{../../common/}{./}}\makeatother
\input{preamble}
\graphicspath{{./pics/}{../../common/pics/}{./}}
\title{@TITOLO@}
\date{\today}
\begin{document}
\begin{frame}[plain]\titlepage\end{frame}
\input{@NOME@}
\end{document}
"""

MODELLO_MAIN = r"""% FILE GENERATO da "python tools/slidenet.py compose" a partire da modulo.json. Non modificarlo a mano.
\documentclass{beamer}
\makeatletter\def\input@path{{common/}{./}}\makeatother
\input{preamble}
\graphicspath{@GRAFICA@}

\title{@TITOLO@}
\subtitle{@SOTTOTITOLO@}
@AUTORE@\date{@DATA@}

\begin{document}
{
\addtocounter{framenumber}{-1}  % non conto la slide del titolo
\begin{frame}[plain]
  \titlepage
@LOGO@\end{frame}
}

{
@SEZIONI@
@CHIUSURA@}

\end{document}
"""


# ----------------------------------------------------------------------------
# sezioni proprie
# ----------------------------------------------------------------------------
def crea_file_sezione(nome, titolo):
    """Crea cartella, pics/, <nome>.tex (dal modello) e standalone.tex di una nuova sezione."""
    d = Path(prefisso_sezione(nome))
    (d / "pics").mkdir(parents=True)
    (d / "pics" / ".gitkeep").write_text("", encoding="utf-8")
    (d / ("%s.tex" % nome)).write_text(MODELLO_SEZIONE.replace("@TITOLO@", titolo), encoding="utf-8")
    (d / "standalone.tex").write_text(
        MODELLO_STANDALONE.replace("@NOME@", nome).replace("@TITOLO@", titolo), encoding="utf-8")


def cmd_new_section(a):
    richiedi_subtree()
    nome = a.nome
    valida_nome(nome)
    m = carica()
    pref = prefisso_sezione(nome)
    if nome in m["proprie"] or nome in m["derivati"] or Path(pref).exists():
        raise Errore("Esiste gia' una sezione chiamata '%s' in questa repository." % nome)
    if not Path(TEMA_DIR).exists():
        print("Attenzione: manca la cartella %s/ (collega il tema con il comando 'tema')." % TEMA_DIR)
    titolo = (a.titolo or nome.replace("_", " ")).strip()
    titolo = titolo[:1].upper() + titolo[1:]
    crea_file_sezione(nome, titolo)
    m["proprie"].append(nome)
    salva(m)
    if a.usa:
        aggiungi_al_modulo(nome)
    git("add", pref)
    commit_se_serve("Nuova sezione %s" % nome, MANIFEST, MODULO)
    print("Creata la sezione '%s' in %s/" % (nome, pref))
    pubblica_sezioni([nome], solo_locale=a.solo_locale)
    print("Scrivi i contenuti in %s/%s.tex, poi 'publish' per renderli disponibili agli altri." % (pref, nome))


def pubblica_sezioni(nomi, solo_locale=False):
    origin = None if solo_locale else url_origin()
    for nome in nomi:
        pref = prefisso_sezione(nome)
        if not Path(pref).exists():
            raise Errore("La cartella %s non esiste." % pref)
        ramo = "sezione/%s" % nome
        esistente = albero("refs/heads/%s^{tree}" % ramo)
        attuale = albero("HEAD:%s" % pref)
        if esistente is None or esistente != attuale:
            richiedi_pulito()
            # --rejoin collega la storia del branch a quella della repository: serve per poter
            # integrare in seguito le modifiche arrivate sul branch (git subtree pull)
            r = git("subtree", "split", "--prefix", pref, "-b", ramo, "--rejoin", check=False)
            if r.returncode != 0:
                raise Errore("Impossibile aggiornare il branch %s:\n%s\n"
                             "Se il branch locale e' rimasto indietro rispetto a quello remoto, esegui prima "
                             "'integrate %s'." % (ramo, testo(r), nome))
            print("  %s: branch %s aggiornato" % (nome, ramo))
        else:
            print("  %s: branch %s gia' allineato" % (nome, ramo))
        if origin:
            r = git("push", "origin", "%s:refs/heads/%s" % (ramo, ramo), check=False)
            if r.returncode != 0:
                raise Errore("Push del branch %s non riuscito:\n%s\n"
                             "Se qualcuno ha inviato modifiche a quel branch, esegui prima 'integrate %s'."
                             % (ramo, r.stderr.strip(), nome))
            print("  %s: pubblicato su origin" % nome)
        elif not solo_locale:
            print("  %s: nessun remote 'origin' configurato; il branch esiste solo in locale." % nome)


def cmd_publish(a):
    richiedi_subtree()
    m = carica()
    nomi = a.nomi or list(m["proprie"])
    for n in nomi:
        if n not in m["proprie"]:
            raise Errore("'%s' non e' una sezione propria (le derivate si pubblicano dall'origine)." % n)
    if not nomi:
        print("Nessuna sezione propria da pubblicare.")
        return
    pubblica_sezioni(nomi)


def cmd_integrate(a):
    """Per i proprietari: porta nella cartella della sezione le modifiche arrivate sul branch sezione/<nome>."""
    richiedi_subtree()
    richiedi_pulito()
    m = carica()
    if not url_origin():
        raise Errore("Serve un remote 'origin' per recuperare il branch della sezione.")
    nomi = a.nomi or list(m["proprie"])
    for nome in nomi:
        if nome not in m["proprie"]:
            raise Errore("'%s' non e' una sezione propria." % nome)
        pref = prefisso_sezione(nome)
        ramo = "sezione/%s" % nome
        if head_remoto(url_origin(), ramo) is None:
            print("  %s: il branch %s non e' ancora stato pubblicato" % (nome, ramo))
            continue
        git("fetch", "origin", "+refs/heads/%s:refs/remotes/origin/%s" % (ramo, ramo))
        t_remoto = albero("refs/remotes/origin/%s^{tree}" % ramo)
        if t_remoto == albero("HEAD:%s" % pref):
            print("  %s: nessuna novita'" % nome)
        else:
            r = git("subtree", "pull", "--prefix", pref, "origin", ramo, "-m",
                    "Integra le modifiche arrivate su %s" % ramo, check=False)
            if r.returncode != 0:
                raise Errore("Conflitto o errore durante l'integrazione di '%s':\n%s\n"
                             "Risolvi i conflitti, fai il commit e rilancia 'integrate %s'."
                             % (nome, testo(r), nome))
            print("  %s: modifiche integrate" % nome)
        # riallinea il branch locale alla punta remota se e' un antenato (fast-forward)
        loc = albero("refs/heads/%s^{commit}" % ramo)
        rem = albero("refs/remotes/origin/%s^{commit}" % ramo)
        if rem and (loc is None or git("merge-base", "--is-ancestor", loc, rem, check=False).returncode == 0):
            git("branch", "-f", ramo, rem)
    print("Ora esegui 'publish' per riallineare i branch delle sezioni.")


# ----------------------------------------------------------------------------
# sezioni derivate e tema
# ----------------------------------------------------------------------------
def aggiungi_derivato(m, nome, pref, url, ref):
    sha = head_remoto(url, ref)
    if not sha:
        raise Errore("Il branch '%s' non esiste in %s. Usa 'list' per vedere cosa e' disponibile." % (ref, url))
    r = git("subtree", "add", "--prefix", pref, url, ref, "-m",
            "Deriva %s da %s (%s)" % (nome, url, ref), check=False)
    if r.returncode != 0:
        raise Errore("git subtree add non riuscito:\n%s" % testo(r))
    m["derivati"][nome] = {"prefisso": pref, "origine": url, "ref": ref, "commit": sha}


def cmd_derive(a):
    richiedi_subtree()
    richiedi_pulito()
    m = carica()
    nome = a.nome
    valida_nome(nome)
    pref = prefisso_sezione(nome)
    if nome in m["proprie"] or nome in m["derivati"] or Path(pref).exists():
        raise Errore("Esiste gia' una sezione chiamata '%s'. Il nome deve essere unico nella rete." % nome)
    url = risolvi_url(a.origine, m)
    ref = a.ref or "sezione/%s" % nome
    aggiungi_derivato(m, nome, pref, url, ref)
    salva(m)
    if a.usa:
        aggiungi_al_modulo(nome)
    commit_se_serve("Registra la provenienza di %s" % nome, MANIFEST, MODULO)
    print("Sezione '%s' derivata da %s (%s)." % (nome, url, ref))
    print("Per correggerla usa 'contribute %s'; per riceverne le novita' usa 'update %s'." % (nome, nome))


def cmd_componente(a):
    """Collega common/ (tema) o tools/ (strumenti) a una repository sorgente."""
    richiedi_subtree()
    richiedi_pulito()
    m = carica()
    nome = a.cartella
    if nome in m["derivati"]:
        raise Errore("%s/ e' gia' collegata a %s (%s).\nPer aggiornarla usa 'update %s'; per passare a un'altra versione "
                     "cambia il campo \"ref\" in %s e lancia 'update'."
                     % (nome, m["derivati"][nome]["origine"], m["derivati"][nome]["ref"], nome, MANIFEST))
    url = risolvi_url(a.origine, m)
    ref = a.ref or "main"
    # controlli preliminari, prima di toccare qualsiasi file
    if head_remoto(url, ref) is None:
        raise Errore("Il branch o tag '%s' non esiste in %s." % (ref, url))
    prima = out("rev-parse", "HEAD")
    sostituita = False
    if Path(nome).exists():
        residui = [f for f in out("ls-files", "--others", "--exclude-standard", nome).splitlines()
                   if "__pycache__" not in f]
        if residui:
            raise Errore("In %s/ ci sono file non tracciati che andrebbero persi:\n  %s\nSpostali o aggiungili a git "
                         "e riprova." % (nome, "\n  ".join(residui[:10])))
        if not conferma("La cartella %s/ esiste gia': la sostituisco con quella della sorgente? "
                        "Eventuali modifiche locali andranno perse." % nome, a.si):
            print("Annullato.")
            return
        git("rm", "-r", "-q", "--", nome)
        if Path(nome).exists():          # resti non tracciati (es. __pycache__)
            shutil.rmtree(nome, ignore_errors=True)
        git("commit", "-m", "Rimuove la copia locale di %s (sostituita dalla sorgente)" % nome)
        sostituita = True
    try:
        aggiungi_derivato(m, nome, nome, url, ref)
    except Errore:
        if sostituita:               # ripristina lo stato iniziale se il collegamento non riesce
            git("reset", "--hard", prima)
            print("Collegamento non riuscito: ripristinata la situazione precedente.", file=sys.stderr)
        raise
    salva(m)
    commit_se_serve("Registra la provenienza di %s" % nome, MANIFEST)
    print("%s/ collegata a %s (%s)." % (nome, url, ref))
    print("Per recepire le novita' della sorgente: 'update %s'. Non modificare %s/ in questa repository."
          % (nome, nome))
    if nome == TOOLS_DIR and sostituita:
        print("Da ora lo script in uso e' quello della sorgente: controllane la versione con --version.")


def cmd_tema(a):
    """Scorciatoia: collega common/ alla repository sorgente del tema."""
    a.cartella = TEMA_DIR
    a.si = getattr(a, "si", False)
    cmd_componente(a)


def cmd_update(a):
    """Aggiorna una o piu' sezioni derivate (tutte, e il tema, se non si indica il nome)."""
    richiedi_subtree()
    richiedi_pulito()
    m = carica()
    tutte = not a.nomi
    nomi = a.nomi or list(m["derivati"])
    for n in nomi:
        if n not in m["derivati"]:
            raise Errore("'%s' non e' una sezione derivata ne' un componente collegato (common, tools)." % n)
    da_fare = []
    for n in nomi:
        e = m["derivati"][n]
        nuovo = head_remoto(e["origine"], e["ref"])
        if nuovo is None:
            print("  %s: il branch %s non esiste piu' in origine" % (n, e["ref"]))
        elif nuovo == e["commit"]:
            print("  %s: gia' aggiornata" % n)
        else:
            da_fare.append((n, nuovo))
    if not da_fare:
        print("Niente da aggiornare.")
        return
    if tutte and not conferma("Aggiorno %d elementi (%s)?" % (len(da_fare), ", ".join(n for n, _ in da_fare)), a.si):
        print("Annullato.")
        return
    for n, nuovo in da_fare:
        e = m["derivati"][n]
        r = git("subtree", "pull", "--prefix", e["prefisso"], e["origine"], e["ref"], "-m",
                "Aggiorna %s da %s" % (n, e["ref"]), check=False)
        if r.returncode != 0:
            salva(m)
            raise Errore("Conflitto o errore aggiornando '%s':\n%s\nRisolvi i conflitti, fai il commit e rilancia "
                         "'update'." % (n, testo(r)))
        e["commit"] = nuovo
        print("  %s: aggiornata" % n)
    salva(m)
    commit_se_serve("Aggiorna la provenienza delle sezioni", MANIFEST)


def cmd_contribute(a):
    """Invia le modifiche locali a una sezione derivata come proposta all'origine."""
    richiedi_subtree()
    m = carica()
    nome = a.nome
    e = m["derivati"].get(nome)
    if not e or nome in COMPONENTI:
        raise Errore("'%s' non e' una sezione derivata. Tema e strumenti si modificano nella loro repository." % nome)
    git("fetch", e["origine"], e["ref"])
    if albero("FETCH_HEAD^{tree}") == albero("HEAD:%s" % e["prefisso"]):
        print("La sezione '%s' e' identica all'origine: non c'e' niente da proporre." % nome)
        return
    autore = slug(a.autore or os.environ.get("SLIDENET_AUTORE") or out("config", "user.name", check=False))
    ramo = "proposta/%s/%s" % (autore, nome)
    r = git("subtree", "push", "--prefix", e["prefisso"], e["origine"], ramo, check=False)
    if r.returncode != 0:
        raise Errore("Invio non riuscito:\n%s" % testo(r))
    print("Proposta inviata sul branch '%s' dell'origine." % ramo)
    gh = repo_github(e["origine"])
    if gh and a.pr and shutil.which("gh"):
        subprocess.run(
            ["gh", "pr", "create", "--repo", "%s/%s" % gh, "--base", e["ref"], "--head", ramo,
             "--title", "Proposta di modifica alla sezione %s" % nome,
             "--body", "Modifiche proposte alla sezione %s da %s." % (nome, autore)])
    elif gh:
        print("Apri la pull request da qui:\n  https://github.com/%s/%s/compare/%s...%s?expand=1"
              % (gh[0], gh[1], e["ref"], ramo))
    else:
        print("Avvisa chi gestisce l'origine: dovra' rivedere il branch '%s'." % ramo)


def cmd_detach(a):
    """Trasforma una sezione derivata in una sezione propria con un nuovo nome."""
    richiedi_subtree()
    richiedi_pulito()
    m = carica()
    nome, nuovo = a.nome, a.nuovo_nome
    if nome not in m["derivati"] or nome in COMPONENTI:
        raise Errore("'%s' non e' una sezione derivata." % nome)
    valida_nome(nuovo)
    if nuovo == nome:
        raise Errore("Il nuovo nome deve essere diverso: i nomi sono unici nella rete, e '%s' appartiene all'origine."
                     % nome)
    if nuovo in m["proprie"] or nuovo in m["derivati"] or Path(prefisso_sezione(nuovo)).exists():
        raise Errore("Esiste gia' una sezione chiamata '%s'." % nuovo)
    vecchio_p, nuovo_p = prefisso_sezione(nome), prefisso_sezione(nuovo)
    git("mv", vecchio_p, nuovo_p)
    tex_vecchio, tex_nuovo = Path(nuovo_p) / ("%s.tex" % nome), Path(nuovo_p) / ("%s.tex" % nuovo)
    if tex_vecchio.exists():
        git("mv", str(tex_vecchio), str(tex_nuovo))
    sa = Path(nuovo_p) / "standalone.tex"
    if sa.exists():
        sa.write_text(sa.read_text(encoding="utf-8").replace("\\input{%s}" % nome, "\\input{%s}" % nuovo),
                      encoding="utf-8")
        git("add", str(sa))
    del m["derivati"][nome]
    m["proprie"].append(nuovo)
    salva(m)
    mod = carica_modulo()
    if nome in mod["sezioni"]:
        mod["sezioni"] = [nuovo if x == nome else x for x in mod["sezioni"]]
        salva_modulo(mod)
    commit_se_serve("Scollega %s dall'origine e la rinomina %s" % (nome, nuovo), MANIFEST, MODULO)
    print("'%s' ora e' una sezione propria chiamata '%s'. Usa 'publish %s' per renderla disponibile." % (nome, nuovo, nuovo))


def cmd_remove(a):
    richiedi_pulito()
    m = carica()
    nome = a.nome
    if nome in m["derivati"] and nome not in COMPONENTI:
        pref = m["derivati"].pop(nome)["prefisso"]
    elif nome in m["proprie"]:
        if not conferma("'%s' e' una sezione propria: la elimino da questa repository?" % nome, a.si):
            print("Annullato.")
            return
        m["proprie"].remove(nome)
        pref = prefisso_sezione(nome)
    else:
        raise Errore("'%s' non e' una sezione di questa repository." % nome)
    git("rm", "-r", "-q", pref)
    salva(m)
    mod = carica_modulo()
    if nome in mod["sezioni"]:
        mod["sezioni"].remove(nome)
        salva_modulo(mod)
    commit_se_serve("Rimuove la sezione %s" % nome, MANIFEST, MODULO)
    print("Sezione '%s' rimossa. Se era propria, il branch sezione/%s resta nel remoto finche' non lo cancelli."
          % (nome, nome))


# ----------------------------------------------------------------------------
# rete di repository, elenco, stato
# ----------------------------------------------------------------------------
def cmd_peer(a):
    m = carica()
    if a.azione == "ls":
        if not m["rete"]:
            print("Nessun peer. Aggiungine uno con: peer add <nome> <url>")
        for p in m["rete"]:
            print("%-20s %s" % (p["nome"], p["url"]))
        return
    if a.azione == "add":
        if not a.nome or not a.url:
            raise Errore("Uso: peer add <nome> <url>")
        if any(p["nome"] == a.nome for p in m["rete"]):
            raise Errore("Esiste gia' un peer chiamato '%s'." % a.nome)
        m["rete"].append({"nome": a.nome, "url": a.url})
        salva(m)
        commit_se_serve("Aggiunge il peer %s" % a.nome, MANIFEST)
        print("Peer '%s' aggiunto." % a.nome)
    elif a.azione == "rm":
        if not a.nome:
            raise Errore("Uso: peer rm <nome>")
        m["rete"] = [p for p in m["rete"] if p["nome"] != a.nome]
        salva(m)
        commit_se_serve("Rimuove il peer %s" % a.nome, MANIFEST)
        print("Peer '%s' rimosso." % a.nome)
    elif a.azione == "import":
        url = a.nome
        if not url:
            raise Errore("Uso: peer import <url>  (importa l'elenco dei peer di un'altra repository)")
        url = risolvi_url(url, m)
        git("fetch", "--depth", "1", url, "main")
        r = git("show", "FETCH_HEAD:%s" % MANIFEST, check=False)
        if r.returncode != 0:
            raise Errore("La repository %s non ha un file %s sul branch main." % (url, MANIFEST))
        altri = json.loads(r.stdout).get("rete", [])
        nuovi = [{"nome": slug(url.rstrip("/").split("/")[-1].replace(".git", "")), "url": url}] + altri
        noti = {p["url"] for p in m["rete"]} | ({url_origin()} if url_origin() else set())
        nomi = {p["nome"] for p in m["rete"]}
        agg = 0
        for p in nuovi:
            if p["url"] in noti or p["nome"] in nomi:
                continue
            m["rete"].append(p)
            noti.add(p["url"])
            nomi.add(p["nome"])
            agg += 1
        salva(m)
        commit_se_serve("Importa i peer da %s" % url, MANIFEST)
        print("Importati %d peer." % agg)


def cmd_list(a):
    """Elenca le sezioni disponibili nelle altre repository della rete."""
    m = carica()
    peers = [{"nome": a.origine, "url": risolvi_url(a.origine, m)}] if a.origine else list(m["rete"])
    if not peers:
        raise Errore("Nessun peer configurato. Usa 'peer add <nome> <url>' oppure 'list <url>'.")
    mie = set(m["proprie"]) | set(m["derivati"])
    trovate = 0
    print("%-28s %-18s %s" % ("SEZIONE", "REPOSITORY", "QUI"))
    for p in peers:
        try:
            rami = rami_remoti(p["url"])
        except Errore as e:
            print("  ! %s non raggiungibile: %s" % (p["nome"], str(e).splitlines()[-1]))
            continue
        for r in sorted(rami):
            if r.startswith("sezione/"):
                n = r[len("sezione/"):]
                stato = "gia' presente" if n in mie else "disponibile"
                print("%-28s %-18s %s" % (n, p["nome"], stato))
                trovate += 1
    if not trovate:
        print("(nessuna sezione trovata)")
    else:
        print("\nPer riusare una sezione: python tools/slidenet.py derive <repository> <sezione> --usa")


def cmd_status(a):
    m = carica()
    righe = []
    origin = url_origin()
    rami_origin = {}
    if origin:
        try:
            rami_origin = rami_remoti(origin)
        except Errore:
            rami_origin = {}
    for nome in m["proprie"]:
        pref = prefisso_sezione(nome)
        ramo = "sezione/%s" % nome
        if not Path(pref).exists():
            stato = "MANCANTE (la cartella non esiste)"
        else:
            t_loc = albero("refs/heads/%s^{tree}" % ramo)
            if t_loc is None:
                stato = "non pubblicata (usa publish)"
            elif t_loc != albero("HEAD:%s" % pref):
                stato = "modifiche da pubblicare (usa publish)"
            else:
                stato = "pubblicata"
                sha_loc = albero("refs/heads/%s^{commit}" % ramo)
                sha_rem = rami_origin.get(ramo)
                if origin and sha_rem is None:
                    stato = "branch non ancora inviato a origin (usa publish)"
                elif sha_rem and sha_rem != sha_loc:
                    stato = ("novita' sul branch remoto, forse proposte accettate (usa integrate)"
                             if not oggetto_presente(sha_rem) else "push mancante (usa publish)")
            punta = albero("refs/heads/%s^{commit}" % ramo)
            proposte = []
            for r, sha in rami_origin.items():
                if r.startswith("proposta/") and r.endswith("/%s" % nome):
                    gia_integrata = (punta and oggetto_presente(sha) and
                                     git("merge-base", "--is-ancestor", sha, punta, check=False).returncode == 0)
                    if not gia_integrata:
                        proposte.append(r)
            if proposte:
                stato += "; proposte da rivedere: %d (%s)" % (len(proposte), ", ".join(sorted(proposte)))
        righe.append((nome, "propria", stato))
    for nome, e in m["derivati"].items():
        try:
            sha_origine = head_remoto(e["origine"], e["ref"])
        except Errore:
            sha_origine = False
        t_loc = albero("HEAD:%s" % e["prefisso"])
        t_base = albero("%s^{tree}" % e["commit"]) if oggetto_presente(e["commit"]) else None
        modificata = (t_base is not None and t_loc != t_base)
        if sha_origine is False:
            stato = "origine non raggiungibile"
        elif sha_origine is None:
            stato = "il branch d'origine non esiste piu'"
        else:
            nuova = sha_origine != e["commit"]
            if nuova and modificata:
                git("fetch", e["origine"], e["ref"], check=False)
                if albero("FETCH_HEAD^{tree}") == t_loc:
                    stato = "allineata (l'origine ha accolto le tue modifiche: usa update %s per registrarlo)" % nome
                else:
                    stato = "origine aggiornata E modifiche locali (usa update, poi controlla i conflitti)"
            elif nuova:
                stato = "origine aggiornata (usa update %s)" % nome
            elif modificata:
                stato = "modifiche locali (proponile con contribute %s)" % nome
            else:
                stato = "allineata"
        righe.append((nome, ETICHETTE_COMPONENTI.get(nome, "derivata"), stato))
    # cartelle non registrate
    sez = Path(SEZ_DIR)
    if sez.exists():
        note = set(m["proprie"]) | set(m["derivati"])
        for d in sorted(p.name for p in sez.iterdir() if p.is_dir()):
            if d not in note:
                righe.append((d, "?", "cartella non registrata in %s (usa 'check')" % MANIFEST))
    if not righe:
        print("Nessuna sezione. Crea la prima con 'new-section' oppure riusane una con 'derive'.")
        return
    print("%-26s %-10s %s" % ("SEZIONE", "TIPO", "STATO"))
    for r in righe:
        print("%-26s %-10s %s" % r)


# ----------------------------------------------------------------------------
# composizione, controllo, compilazione
# ----------------------------------------------------------------------------
def immagini_duplicate(nomi):
    visti = {}
    dup = []
    cartelle = [(TEMA_DIR, Path(TEMA_DIR) / "pics")] + [(n, Path(prefisso_sezione(n)) / "pics") for n in nomi]
    for nome, cartella in cartelle:
        if not cartella.exists():
            continue
        for f in cartella.iterdir():
            if f.is_file() and f.suffix.lower() in ESTENSIONI_IMMAGINI:
                chiave = f.name.lower()
                if chiave in visti and visti[chiave] != nome:
                    dup.append((f.name, visti[chiave], nome))
                else:
                    visti[chiave] = nome
    return dup


def cmd_compose(a):
    mod = carica_modulo()
    sez = mod.get("sezioni", [])
    if not sez:
        raise Errore("modulo.json non elenca nessuna sezione (campo \"sezioni\").")
    if not (Path(TEMA_DIR) / "preamble.tex").exists():
        raise Errore("Manca %s/preamble.tex. Collega il tema con: python tools/slidenet.py tema <url>" % TEMA_DIR)
    for n in sez:
        if not (Path(prefisso_sezione(n)) / ("%s.tex" % n)).exists():
            raise Errore("La sezione '%s' non esiste in %s/ (manca %s/%s.tex)." % (n, SEZ_DIR, prefisso_sezione(n), n))
    dup = immagini_duplicate(sez)
    for nome_file, a1, a2 in dup:
        print("Attenzione: l'immagine '%s' esiste sia in '%s' sia in '%s': LaTeX ne usera' una sola." % (nome_file, a1, a2))
    grafica = "{%s/pics/}%s{./}" % (TEMA_DIR, "".join("{%s/pics/}" % prefisso_sezione(n) for n in sez))
    righe = []
    for n in sez:
        righe.append("%% --- %s" % n)
        righe.append("\\input{%s/%s}" % (prefisso_sezione(n), n))
        righe.append("")
    autore = mod.get("autore", "").strip()
    data = mod.get("data", "auto").strip()
    logo = mod.get("logo", "").strip()
    chiusura = mod.get("chiusura", "").strip()
    testo = (MODELLO_MAIN
             .replace("@GRAFICA@", grafica)
             .replace("@TITOLO@", mod.get("titolo", ""))
             .replace("@SOTTOTITOLO@", mod.get("sottotitolo", ""))
             .replace("@AUTORE@", ("\\author{%s}\n" % autore) if autore else "")
             .replace("@DATA@", "\\today" if data in ("", "auto") else data)
             .replace("@LOGO@", ("  \\begin{center}\n    \\includegraphics[height=1 cm]{%s}\n  \\end{center}\n" % logo) if logo else "")
             .replace("@CHIUSURA@", ("\\input{%s}\n" % chiusura) if chiusura else "")
             .replace("@SEZIONI@", "\n".join(righe)))
    Path("main.tex").write_text(testo, encoding="utf-8")
    print("Generato main.tex con %d sezioni. Compilalo con: python tools/slidenet.py build" % len(sez))


def cmd_check(a):
    m = carica()
    errori, avvisi = [], []
    for n in m["proprie"] + [x for x in m["derivati"] if x not in COMPONENTI]:
        pref = Path(prefisso_sezione(n))
        if not pref.exists():
            errori.append("%s: la cartella %s non esiste" % (n, pref))
            continue
        if not (pref / ("%s.tex" % n)).exists():
            errori.append("%s: manca %s/%s.tex" % (n, pref, n))
        if not (pref / "standalone.tex").exists():
            avvisi.append("%s: manca standalone.tex (non si puo' compilare da sola)" % n)
    if Path(SEZ_DIR).exists():
        note = set(m["proprie"]) | set(m["derivati"])
        for d in sorted(p.name for p in Path(SEZ_DIR).iterdir() if p.is_dir()):
            if d not in note:
                avvisi.append("%s/%s non e' registrata in %s" % (SEZ_DIR, d, MANIFEST))
    if not (Path(TEMA_DIR) / "preamble.tex").exists():
        errori.append("manca %s/preamble.tex (collega il tema con 'tema')" % TEMA_DIR)
    mod = carica_modulo()
    for n in mod.get("sezioni", []):
        if n not in m["proprie"] and n not in m["derivati"]:
            errori.append("modulo.json cita '%s', che non e' una sezione di questa repository" % n)
    for nome_file, a1, a2 in immagini_duplicate(mod.get("sezioni", [])):
        errori.append("immagine '%s' presente sia in '%s' sia in '%s'" % (nome_file, a1, a2))
    for e in errori:
        print("ERRORE   " + e)
    for v in avvisi:
        print("avviso   " + v)
    if a.compila and not errori:
        obiettivi = ["%s/standalone.tex" % prefisso_sezione(n) for n in m["proprie"] + [x for x in m["derivati"] if x not in COMPONENTI]
                     if (Path(prefisso_sezione(n)) / "standalone.tex").exists()]
        for t in obiettivi:
            if compila(t) != 0:
                errori.append("compilazione fallita: %s" % t)
    if errori:
        print("\nControllo NON superato (%d errori)." % len(errori))
        return 1
    print("Controllo superato%s." % (" con %d avvisi" % len(avvisi) if avvisi else ""))
    return 0


# ----------------------------------------------------------------------------
# importazione di un file .tex esistente
# ----------------------------------------------------------------------------
# commenti e testo verbatim: vanno ignorati quando si cercano i comandi
DA_IGNORARE_RE = re.compile(
    r"(?P<tieni>\\\\|\\%)"
    r"|\\verb\*?(?P<d>[^A-Za-z*\s]).*?(?P=d)"
    r"|\\begin\{(?P<v>verbatim\*?|Verbatim|lstlisting|minted|comment)\}(?s:.*?)\\end\{(?P=v)\}"
    r"|%[^\n]*")
INCLUSIONE_RE = re.compile(r"\\(?:input|include)\s*\{([^{}\\#]+)\}")
SEZIONE_RE = re.compile(r"\\section(?![A-Za-z@])\s*(?:<[^<>]*>)?\s*\*?\s*(?:\[[^\]]*\]\s*)?(?=\{)")
IMMAGINE_RE = re.compile(r"\\(?:includegraphics|pgfimage)(?![A-Za-z@])\*?\s*(?:<[^<>]*>\s*)?"
                         r"(?:\[[^\]]*\]\s*){0,2}\{(?P<percorso>[^{}]+)\}")
ORDINE_ESTENSIONI = (".pdf", ".png", ".jpg", ".jpeg", ".eps", ".gif", ".svg")   # se il .tex la omette


def maschera(tex):
    """Copia di tex, lunga uguale, con commenti e verbatim sostituiti da spazi."""
    def bianco(mm):
        if mm.group("tieni"):
            return mm.group(0)
        return re.sub(r"[^\n]", " ", mm.group(0))
    return DA_IGNORARE_RE.sub(bianco, tex)


def leggi_tex(p):
    try:
        return p.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        print("Attenzione: %s non e' in UTF-8, lo leggo come Latin-1." % p)
        return p.read_text(encoding="latin-1")


def espandi_inclusioni(p, base, aperti=()):
    """Testo di p con i file richiamati da \\input e \\include inseriti al loro posto."""
    tex = leggi_tex(p)
    pezzi, fine = [], 0
    for mm in INCLUSIONE_RE.finditer(maschera(tex)):
        nome = mm.group(1).strip()
        f = base / nome
        if not f.is_file():
            f = base / (nome + ".tex")
        if not f.is_file() or f.suffix.lower() != ".tex" or f.resolve() in (*aperti, p.resolve()):
            continue
        pezzi += [tex[fine:mm.start()], espandi_inclusioni(f, base, (*aperti, p.resolve()))]
        fine = mm.end()
    return "".join(pezzi) + tex[fine:]


def argomento(tex, mascherato, i):
    """Contenuto del gruppo {...} che inizia in posizione i (graffe annidate comprese)."""
    livello = 0
    for mm in re.finditer(r"\\.|[{}]", mascherato[i:], re.S):
        if mm.group(0) == "{":
            livello += 1
        elif mm.group(0) == "}":
            livello -= 1
            if livello == 0:
                return tex[i + 1:i + mm.start()]
    raise Errore("Graffe non bilanciate vicino a: %s" % tex[i:i + 60])


def dividi_in_sezioni(tex):
    """(testo prima della prima section, [(titolo, codice)]) del corpo del documento."""
    mask = maschera(tex)
    inizio = mask.find("\\begin{document}")
    inizio = 0 if inizio < 0 else inizio + len("\\begin{document}")
    fine = mask.find("\\end{document}", inizio)
    fine = len(tex) if fine < 0 else fine
    trovate = list(SEZIONE_RE.finditer(mask, inizio, fine))
    if not trovate:
        return tex[inizio:fine], []
    limiti = [mm.start() for mm in trovate] + [fine]
    sezioni = [(" ".join(argomento(tex, mask, mm.end()).split()), tex[limiti[i]:limiti[i + 1]].rstrip() + "\n")
               for i, mm in enumerate(trovate)]
    return tex[inizio:limiti[0]], sezioni


def nome_da_titolo(titolo):
    t = re.sub(r"\\[`'^\"~=.]", "", titolo)          # accenti scritti come \'e
    t = re.sub(r"\\[A-Za-z@]+\*?", " ", t)           # altri comandi LaTeX
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")[:40].rstrip("_") or "sezione"


def cartelle_grafiche(tex, base):
    cartelle = [base]
    mm = re.search(r"\\graphicspath\s*\{((?:\s*\{[^{}]*\})+)\s*\}", maschera(tex))
    if mm:
        cartelle += [base / c for c in re.findall(r"\{([^{}]*)\}", tex[mm.start(1):mm.end(1)])]
    return cartelle


def trova_immagine(rif, cartelle):
    for c in cartelle:
        p = c / rif
        if p.is_file():
            return p
        for est in ORDINE_ESTENSIONI:
            for e in (est, est.upper()):
                q = p.parent / (p.name + e)
                if q.is_file():
                    return q
    return None


def importa_immagini(codice, nome, cartelle, occupati, avvisi, extra=()):
    """Copia in sezioni/<nome>/pics le immagini citate nel codice e toglie il percorso dai riferimenti.
    'occupati' (nome senza estensione -> sezione) evita omonimie: tutte le pics sono nei percorsi di ricerca."""
    pics = Path(prefisso_sezione(nome)) / "pics"
    fatte, sostituzioni = {}, []
    for mm in IMMAGINE_RE.finditer(maschera(codice)):
        a, b = mm.span("percorso")
        rif = codice[a:b].strip().strip('"')
        if "\\" in rif or "#" in rif:
            avvisi.append("%s: percorso costruito con macro, da sistemare a mano: %s" % (nome, rif))
            continue
        origine = trova_immagine(rif, cartelle)
        base_rif = Path(rif).name
        if origine is None:      # cartelle indicate con --immagini: percorso intero, poi solo il nome
            origine = trova_immagine(rif, extra) or trova_immagine(base_rif, extra)
        if origine is None:
            if trova_immagine(base_rif, [Path(TEMA_DIR) / "pics"]):
                sostituzioni.append((a, b, base_rif))        # e' un'immagine del tema
            else:
                avvisi.append("%s: immagine non trovata, riferimento lasciato invariato: %s (cercata in %s)"
                              % (nome, rif, cartelle[0] / rif))
            continue
        chiave = str(origine.resolve())
        if chiave not in fatte:
            tema = Path(TEMA_DIR) / "pics" / origine.name
            if tema.is_file() and filecmp.cmp(str(tema), str(origine), shallow=False):
                fatte[chiave] = origine.name                 # identica a quella del tema: non la copio
            else:
                stem, n = origine.stem, 1
                while stem.lower() in occupati:
                    n += 1
                    stem = "%s_%s%s" % (origine.stem, nome, "" if n == 2 else "_%d" % (n - 1))
                occupati[stem.lower()] = nome
                fatte[chiave] = stem + origine.suffix
                shutil.copy2(str(origine), str(pics / fatte[chiave]))
                if stem != origine.stem:
                    avvisi.append("%s: %s copiata come %s per evitare omonimie" % (nome, origine.name, fatte[chiave]))
        copiata = Path(fatte[chiave])
        con_estensione = base_rif.lower().endswith(origine.suffix.lower()) or "." in copiata.stem
        sostituzioni.append((a, b, copiata.name if con_estensione else copiata.stem))
    for a, b, nuovo in reversed(sostituzioni):
        codice = codice[:a] + nuovo + codice[b:]
    return codice


def dati_presentazione(tex):
    """Titolo, sottotitolo, autore e data dichiarati nel file importato."""
    mask, dati = maschera(tex), {}
    for comando, campo in (("title", "titolo"), ("subtitle", "sottotitolo"), ("author", "autore"), ("date", "data")):
        mm = re.search(r"\\%s\s*(?:\[[^\]]*\]\s*)?(?=\{)" % comando, mask)
        if mm:
            valore = " ".join(argomento(tex, mask, mm.end()).split())
            dati[campo] = "auto" if valore == "\\today" else valore
    return dati


def stessa_sezione(esistente, importato, nome):
    """True se i due codici differiscono solo per spazi, commenti e percorsi o rinomine delle immagini."""
    def normale(codice):
        codice = maschera(codice)
        for mm in reversed(list(IMMAGINE_RE.finditer(codice))):
            a, b = mm.span("percorso")
            f = Path(codice[a:b].strip().strip('"'))
            stem = f.stem if f.suffix.lower() in ESTENSIONI_IMMAGINI else f.name
            codice = codice[:a] + re.sub(r"_%s(_\d+)?$" % re.escape(nome), "", stem) + codice[b:]
        return "".join(codice.split())
    return normale(esistente) == normale(importato)


def cmd_import_tex(a):
    """Crea una sezione propria per ogni \\section di un file .tex e rigenera main.tex."""
    richiedi_subtree()
    richiedi_pulito()
    sorgente = a.file
    if not sorgente.is_file():
        raise Errore("Il file %s non esiste." % sorgente)
    principale = Path("main.tex")
    if principale.exists():
        if sorgente.resolve() == principale.resolve():
            raise Errore("main.tex viene rigenerato dallo script: rinomina il file da importare.")
        if "FILE GENERATO" not in leggi_tex(principale)[:200]:
            raise Errore("main.tex non e' stato generato dallo script e verrebbe sovrascritto: rinominalo e riprova.")

    tex = espandi_inclusioni(sorgente, sorgente.parent)
    prima, sezioni = dividi_in_sezioni(tex)
    if not sezioni:
        raise Errore("Nessun comando \\section trovato in %s." % sorgente)

    # tutti i controlli prima di creare qualsiasi file
    m, mod = carica(), carica_modulo()
    for n in mod.get("sezioni", []):
        if not (Path(prefisso_sezione(n)) / ("%s.tex" % n)).exists():
            raise Errore("modulo.json elenca la sezione '%s', che non esiste: correggilo e riprova." % n)
    piano, presi, ordine, riusate = [], set(), [], []
    for titolo, codice in sezioni:
        base = a.prefisso + nome_da_titolo(titolo)
        nome, n = base, 1
        while nome in presi or nome in NOMI_RISERVATI:
            n += 1
            nome = "%s_%d" % (base, n)
        valida_nome(nome)
        presi.add(nome)
        ordine.append(nome)
        registrata = nome in m["proprie"] or nome in m["derivati"]
        if a.riusa and registrata and (Path(prefisso_sezione(nome)) / ("%s.tex" % nome)).exists():
            riusate.append((nome, codice))
            continue
        if registrata or Path(prefisso_sezione(nome)).exists() or albero("refs/heads/sezione/%s" % nome):
            raise Errore("Esiste gia' una sezione, una cartella o un branch '%s'. Non ho creato nulla. %s"
                         "Con --prefisso puoi distinguere i nomi." % (nome, "" if a.riusa else
                         "Con --riusa mantieni le sezioni esistenti. "))
        piano.append((nome, titolo, codice))

    avvisi = []
    if "\\begin{frame}" in maschera(prima).replace("\\titlepage", ""):
        avvisi.append("il contenuto prima della prima \\section non e' stato importato (controlla se ci sono frame utili)")
    occupati = {f.stem.lower(): f.parent.parent.name
                for f in [*Path(SEZ_DIR).glob("*/pics/*"), *(Path(TEMA_DIR) / "pics").glob("*")]
                if f.suffix.lower() in ESTENSIONI_IMMAGINI}
    cartelle = cartelle_grafiche(tex, sorgente.parent)
    if sorgente.resolve().parent != sorgente.parent.resolve():     # il .tex e' un collegamento simbolico
        cartelle += cartelle_grafiche(tex, sorgente.resolve().parent)

    for nome, titolo, codice in piano:
        crea_file_sezione(nome, titolo)
        d = Path(prefisso_sezione(nome))
        codice = importa_immagini(codice, nome, cartelle, occupati, avvisi, a.immagini)
        graffe = re.findall(r"\\.|[{}]", maschera(codice), re.S)
        if graffe.count("{") != graffe.count("}"):
            avvisi.append("%s: graffe non bilanciate, controlla %s/%s.tex" % (nome, d.as_posix(), nome))
        (d / ("%s.tex" % nome)).write_text(codice, encoding="utf-8")
        m["proprie"].append(nome)
        git("add", "-f", str(d))             # -f: le immagini .pdf sono spesso in .gitignore
        print("Creata la sezione '%s' in %s/" % (nome, d.as_posix()))

    for nome, codice in riusate:
        attuale = leggi_tex(Path(prefisso_sezione(nome)) / ("%s.tex" % nome))
        if stessa_sezione(attuale, codice, nome):
            print("Riusata la sezione '%s' (codice equivalente a quello del file)." % nome)
        elif "Contenuto della sezione." in attuale:
            avvisi.append("%s: riusata, ma contiene ancora il testo del modello: il codice del file NON e' stato copiato"
                          % nome)
        else:
            avvisi.append("%s: riusata senza modifiche, ma e' diversa dal file importato" % nome)

    salva(m)
    if not Path(MODULO).exists():
        mod.update(dati_presentazione(tex))
    if a.riusa:      # ordine del file importato; le altre sezioni del modulo restano in coda
        mod["sezioni"] = ordine + [x for x in mod.get("sezioni", []) if x not in ordine]
    else:
        mod.setdefault("sezioni", []).extend(ordine)
    salva_modulo(mod)
    commit_se_serve("Importa %d sezioni da %s" % (len(piano), sorgente.name), MANIFEST, MODULO)
    pubblica_sezioni([nome for nome, _, _ in piano], solo_locale=a.solo_locale)

    if (Path(TEMA_DIR) / "preamble.tex").exists():
        cmd_compose(a)
    else:
        avvisi.append("manca %s/preamble.tex: collega il tema con 'tema', poi esegui 'compose'" % TEMA_DIR)
    for v in avvisi:
        print("Attenzione: %s" % v)


RIGHE_FINESTRA = 8     # righe dell'output di compilazione mostrate in modo scorrevole


def _ansi_ok():
    """True se il terminale accetta le sequenze di controllo (cursore, colori)."""
    if not sys.stdout.isatty() or os.environ.get("TERM") == "dumb":
        return False
    if os.name == "nt":
        os.system("")       # abilita le sequenze ANSI nelle console di Windows 10 o successivo
    return True


def _pulisci(riga):
    riga = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", riga)           # codici colore/cursore del contenitore
    riga = riga.replace("\t", "    ")
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", riga).rstrip()


def _errori_latex(righe, massimo=8):
    """Estrae dall'output le righe che indicano errori LaTeX (file:riga: o '! ...')."""
    trovati = []
    for r in righe:
        if (r.startswith("! ") or re.match(r"^\S+\.(tex|sty|cls):\d+:", r)) and r not in trovati:
            trovati.append(r)
    return trovati[:massimo]


def compila(tex, righe=RIGHE_FINESTRA, completo=False):
    """Compila con Docker. Di default mostra solo una finestra scorrevole di poche righe e l'esito;
    l'output integrale viene salvato in <cartella del file>/dist/<nome>.build.log."""
    if not shutil.which("docker"):
        raise Errore("Docker non e' installato o non e' nel PATH: serve per compilare (vedi README).")
    if completo:
        return subprocess.call(["docker", "compose", "run", "--rm", "latex", tex])
    return _compila_compatto(["docker", "compose", "run", "--rm", "-T", "latex", tex], tex, max(1, righe))


def _compila_compatto(cmd, tex, righe):
    p = Path(tex)
    dist = p.parent / "dist"
    dist.mkdir(parents=True, exist_ok=True)
    log_console = dist / ("%s.build.log" % p.stem)
    tty = _ansi_ok()
    colori = tty and "NO_COLOR" not in os.environ
    DIM, VERDE, ROSSO, FINE = ("\033[2m", "\033[32m", "\033[31m", "\033[0m") if colori else ("", "", "", "")
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    coda = queue.Queue()

    def lettore():
        for grezza in iter(proc.stdout.readline, b""):          # binario: \r non viene trasformato in a capo
            raw = grezza.decode("utf-8", errors="replace")
            segmenti = [x for x in raw.rstrip("\r\n").split("\r") if x.strip()]   # barre di avanzamento con \r
            coda.put(_pulisci(segmenti[-1]) if segmenti else "")
        coda.put(None)
    threading.Thread(target=lettore, daemon=True).start()

    finestra, tutte = [], []
    altezza = 0
    ultimo = 0.0

    def disegna(forza=False):
        nonlocal altezza, ultimo
        if not tty or (not forza and time.time() - ultimo < 0.08):
            return
        ultimo = time.time()
        colonne = max(20, shutil.get_terminal_size((80, 24)).columns - 1)
        giro = "|/-\\"[int(time.time() * 8) % 4]
        blocco = ["%s Compilazione di %s... %d s" % (giro, tex, int(time.time() - t0))] + finestra
        out_s = ("\033[%dA" % altezza) if altezza else ""
        for i, riga in enumerate(blocco):
            out_s += "\033[2K\r" + (riga[:colonne] if i == 0 else DIM + riga[:colonne] + FINE) + "\n"
        altezza = len(blocco)
        sys.stdout.write(out_s)
        sys.stdout.flush()

    if not tty:
        print("Compilazione di %s (output completo in %s)..." % (tex, log_console))
    try:
        with open(log_console, "w", encoding="utf-8") as logf:
            while True:
                try:
                    riga = coda.get(timeout=0.1)
                except queue.Empty:
                    disegna()
                    continue
                if riga is None:
                    break
                logf.write(riga + "\n")
                tutte.append(riga)
                finestra.append(riga)
                del finestra[:-righe]
                disegna()
        rc = proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        if tty and altezza:
            sys.stdout.write("\r\033[%dA\033[J" % altezza)
        raise
    if tty and altezza:
        sys.stdout.write("\r\033[%dA\033[J" % altezza)      # cancella la finestra: resta solo l'esito
        sys.stdout.flush()
    durata = time.time() - t0
    pdf = dist / ("%s.pdf" % p.stem)
    avvisi = sum(1 for r in tutte if "Warning:" in r)
    if rc == 0:
        print("%s[OK]%s %s compilato in %.1f s%s -> %s" % (VERDE, FINE, tex, durata,
              (" (%d avvisi)" % avvisi) if avvisi else "", pdf))
    else:
        print("%s[ERRORE]%s compilazione di %s fallita (codice %s, %.1f s)" % (ROSSO, FINE, tex, rc, durata))
        err = _errori_latex(tutte)
        for e in (err or tutte[-10:]):
            print("  " + e[:200])
        log_latex = dist / ("%s.log" % p.stem)
        if log_latex.exists():
            print("Log LaTeX: %s" % log_latex)
    print("Output completo: %s" % log_console)
    return rc


def cmd_build(a):
    return compila(a.file or "main.tex", righe=a.righe, completo=a.completo)


# ----------------------------------------------------------------------------
# interfaccia a riga di comando
# ----------------------------------------------------------------------------
def costruisci_parser():
    p = argparse.ArgumentParser(prog="slidenet", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version="slidenet %s" % VERSIONE)
    sub = p.add_subparsers(dest="comando", metavar="<comando>")

    def nuovo(nome, aiuto, funzione):
        sp = sub.add_parser(nome, help=aiuto, description=aiuto)
        sp.set_defaults(funzione=funzione)
        return sp

    sp = nuovo("new-section", "crea una nuova sezione propria (cartella + branch per la derivazione)", cmd_new_section)
    sp.add_argument("nome")
    sp.add_argument("--titolo", help="titolo della sezione (default: dal nome)")
    sp.add_argument("--usa", action="store_true", help="aggiungila anche a modulo.json")
    sp.add_argument("--solo-locale", action="store_true", help="non inviare il branch a origin")

    sp = nuovo("import-tex", "crea una sezione per ogni \\section di un file .tex e rigenera main.tex", cmd_import_tex)
    sp.add_argument("file", type=lambda v: Path(v).absolute())    # risolto prima di spostarsi nella radice
    sp.add_argument("--immagini", action="append", default=[], type=lambda v: Path(v).resolve(),
                    help="cartella in cui cercare le immagini non trovate (ripetibile)")
    sp.add_argument("--riusa", action="store_true",
                    help="mantieni le sezioni gia' presenti con lo stesso nome e crea solo le mancanti")
    sp.add_argument("--prefisso", default="", help="prefisso per i nomi delle sezioni (es. corso1_)")
    sp.add_argument("--solo-locale", action="store_true", help="non inviare i branch a origin")

    sp = nuovo("publish", "aggiorna e invia i branch delle sezioni proprie", cmd_publish)
    sp.add_argument("nomi", nargs="*")

    sp = nuovo("integrate", "porta nella cartella le modifiche arrivate sul branch di una sezione propria", cmd_integrate)
    sp.add_argument("nomi", nargs="*")

    sp = nuovo("derive", "riusa una sezione di un'altra repository (origine = nome del peer o URL)", cmd_derive)
    sp.add_argument("origine")
    sp.add_argument("nome")
    sp.add_argument("--ref", help="branch o tag (default: sezione/<nome>)")
    sp.add_argument("--usa", action="store_true", help="aggiungila anche a modulo.json")

    sp = nuovo("componente", "collega common/ (tema) o tools/ (strumenti) a una repository sorgente", cmd_componente)
    sp.add_argument("cartella", choices=COMPONENTI)
    sp.add_argument("origine", help="URL della repository sorgente (o nome di un peer)")
    sp.add_argument("ref", nargs="?", help="branch o tag (default: main; per gli strumenti consigliato un tag)")
    sp.add_argument("--si", action="store_true", help="non chiedere conferma se la cartella esiste gia'")

    sp = nuovo("tema", "scorciatoia di 'componente common': collega il tema alla sua repository sorgente", cmd_tema)
    sp.add_argument("origine")
    sp.add_argument("ref", nargs="?")
    sp.add_argument("--si", action="store_true")

    sp = nuovo("update", "aggiorna le sezioni derivate (tutte, e il tema, se non indichi il nome)", cmd_update)
    sp.add_argument("nomi", nargs="*")
    sp.add_argument("--si", action="store_true", help="non chiedere conferma")

    sp = nuovo("contribute", "invia le tue modifiche a una sezione derivata come proposta all'origine", cmd_contribute)
    sp.add_argument("nome")
    sp.add_argument("--autore", help="nome per il branch di proposta (default: git config user.name)")
    sp.add_argument("--pr", action="store_true", help="apri la pull request con la GitHub CLI (gh)")

    sp = nuovo("detach", "scollega una sezione derivata dall'origine e la rende propria con un nuovo nome", cmd_detach)
    sp.add_argument("nome")
    sp.add_argument("nuovo_nome")

    sp = nuovo("remove", "rimuove una sezione da questa repository", cmd_remove)
    sp.add_argument("nome")
    sp.add_argument("--si", action="store_true")

    sp = nuovo("list", "elenca le sezioni disponibili nelle altre repository della rete", cmd_list)
    sp.add_argument("origine", nargs="?", help="nome di un peer o URL (default: tutti i peer)")

    sp = nuovo("peer", "gestisce l'elenco delle repository della rete (ls, add, rm, import)", cmd_peer)
    sp.add_argument("azione", choices=["ls", "add", "rm", "import"])
    sp.add_argument("nome", nargs="?")
    sp.add_argument("url", nargs="?")

    nuovo("status", "mostra lo stato di tutte le sezioni", cmd_status)

    nuovo("compose", "genera main.tex da modulo.json", cmd_compose)

    sp = nuovo("check", "controlla la coerenza della repository", cmd_check)
    sp.add_argument("--compila", action="store_true", help="compila anche ogni sezione da sola (richiede Docker)")

    sp = nuovo("build", "compila un file .tex con Docker (default: main.tex)", cmd_build)
    sp.add_argument("file", nargs="?")
    sp.add_argument("--righe", type=int, default=RIGHE_FINESTRA,
                    help="righe di output mostrate durante la compilazione (default: %d)" % RIGHE_FINESTRA)
    sp.add_argument("--completo", action="store_true", help="mostra tutto l'output, senza finestra scorrevole")
    return p


def main(argv=None):
    parser = costruisci_parser()
    a = parser.parse_args(argv)
    if not getattr(a, "funzione", None):
        parser.print_help()
        return 0
    try:
        vai_alla_radice()
        rc = a.funzione(a)
        return rc or 0
    except Errore as e:
        print("Errore: %s" % e, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrotto.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())