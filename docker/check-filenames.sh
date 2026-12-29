#!/usr/bin/env bash
# Controllo compatibilità nomi file tra macOS / Windows / Linux.
# Uso:  check-filenames [cartella] [--rules regola1,regola2]
# Esce con 1 se trova problemi, 0 altrimenti. Ogni regola è una funzione
# rule_<nome> qui sotto: per aggiungerne o toglierne una basta modificare RULES.
# Bypass: NAME_CHECK=off (o build con --skip-name-check). Esclusioni: IGNORE_DIRS.
set -u

ROOT="."; RULES="spaces,special-chars,uppercase-ext,case-collision"
IGNORE_DIRS=".git dist __MACOSX node_modules .vscode .devcontainer"

while [ $# -gt 0 ]; do
  case "$1" in
    --rules) RULES="$2"; shift 2 ;;
    *)       ROOT="$1"; shift ;;
  esac
done

list_files() {   # percorsi relativi, uno per riga
  local prune="" d
  for d in $IGNORE_DIRS; do prune="$prune -name $d -o"; done
  ( cd "$ROOT" && find . \( ${prune% -o} \) -prune -o -type f ! -name .DS_Store -print | sed 's|^\./||' )
}

# --- regole: leggono i percorsi da stdin, stampano "<regola>: <percorso>" ---
rule_spaces()        { grep ' ' | sed 's/^/spaces: /'; }
rule_special_chars() { grep -E '[^A-Za-z0-9._/ -]' | sed 's/^/special-chars: /'; }
rule_uppercase_ext() { grep -E '\.[A-Za-z0-9]*[A-Z][A-Za-z0-9]*$' | sed 's/^/uppercase-ext: /'; }
rule_case_collision() {
  awk '{ k=tolower($0); c[k]++; p[k]=p[k] (p[k]?" | ":"") $0 } END { for (k in c) if (c[k]>1) print "case-collision: " p[k] }'
}

FILES="$(list_files)"
FOUND=0
for r in ${RULES//,/ }; do
  out="$(printf '%s\n' "$FILES" | "rule_${r//-/_}")"
  if [ -n "$out" ]; then
    [ "$FOUND" = 0 ] && echo "Nomi file potenzialmente problematici:" >&2
    printf '%s\n' "$out" | sed 's/^/  /' >&2
    FOUND=1
  fi
done
exit "$FOUND"