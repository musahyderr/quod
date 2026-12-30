#!/bin/bash
# Build the checker and replay every certificate in corpus/ and tampered/.
# Default: summary counts. With --list: one line per file, "<dir>/<file> <VERDICT>".
cd "$(dirname "$0")"
g++ -std=c++17 -O2 -o check check.cpp -lgmpxx -lgmp || exit 3
for d in corpus tampered; do
  [ -d $d ] || continue
  for f in $d/*.json; do printf '%s %s\n' "$f" "$(ulimit -s 8192; timeout 60 ./check < "$f" | head -c 200)"; done
done | if [ "$1" = "--list" ]; then awk '{print $1, ($2 == "" ? "CRASH" : $2)}'; else awk '{split($1, a, "/"); print a[1], ($2 == "" ? "CRASH" : $2)}' | sort | uniq -c; fi
