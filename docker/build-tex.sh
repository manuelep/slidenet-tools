#!/usr/bin/env bash
# Eseguito DENTRO il container. Compila un .tex in <cartella del tex>/dist.
# Uso: build-tex <percorso/relativo/file.tex> [--clean] [--skip-name-check]
set -uo pipefail

WORK="${WORK_DIR:-/work}"
NAME_CHECK="${NAME_CHECK:-warn}"
TEX="" CLEAN=0

for a in "$@"; do
  case "$a" in
    --clean)           CLEAN=1 ;;
    --skip-name-check) NAME_CHECK=off ;;
    -h|--help)         sed -n '2,3p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*)                echo "Opzione sconosciuta: $a" >&2; exit 2 ;;
    *)                 TEX="$a" ;;
  esac
done
[ -n "$TEX" ] || { echo "Indica il file .tex da compilare" >&2; exit 2; }

# Normalizza il percorso (accetta anche backslash da Windows e ./ iniziale)
TEX="${TEX//\\//}"; TEX="${TEX#./}"; TEX="${TEX#"$WORK"/}"
[ -f "$WORK/$TEX" ]  || { echo "File non trovato: $TEX (relativo alla radice del progetto)" >&2; exit 1; }
case "$TEX" in *.tex) ;; *) echo "Il file deve essere un .tex" >&2; exit 1 ;; esac

# Controllo nomi file (logica isolata in check-filenames; bypassabile)
if [ "$NAME_CHECK" != off ]; then
  CHECK="$(command -v check-filenames || echo "$(dirname "$0")/check-filenames.sh")"
  "$CHECK" "$WORK"; CRC=$?
  if [ "$CRC" = 127 ]; then
    echo "check-filenames non trovato: controllo nomi saltato." >&2
  elif [ "$CRC" != 0 ]; then
    if [ "$NAME_CHECK" = error ]; then
      echo "Compilazione interrotta (NAME_CHECK=error). Usa --skip-name-check per ignorare." >&2
      exit 3
    fi
    echo ">> Procedo comunque (NAME_CHECK=warn)." >&2
  fi
fi

DIR="$(dirname "$TEX")"; FILE="$(basename "$TEX")"
OWNER="$(stat -c %u:%g "$WORK")"   # proprietario reale dei file sull'host

cd "$WORK/$DIR" || exit 1
[ "$CLEAN" = 1 ] && rm -rf dist
mkdir -p dist

echo ">> Compilo $TEX  ->  ${DIR#.}/dist/"
latexmk -pdf -interaction=nonstopmode -file-line-error -outdir=dist "$FILE"
RC=$?

chown -R "$OWNER" dist 2>/dev/null || true
[ "$RC" = 0 ] && echo ">> Fatto: ${DIR}/dist/${FILE%.tex}.pdf" || echo ">> Compilazione fallita (codice $RC)" >&2
exit "$RC"