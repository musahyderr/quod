#!/bin/sh
# usage: sh run.sh script.py  -- runs one checking script of the SymPy arm with a time limit
# (the original run also waited for a lock file so that only one heavy process ran at a time)
cd "$(dirname "$0")"
timeout ${T:-600} python "$1"
