"""Report K1 marks in a trusted run.py JSONL archive. Does not invoke K1."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod.k1status import coverage
from quod.program import parse_program


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('program', type=Path)
    parser.add_argument('results', type=Path)
    args = parser.parse_args()
    try:
        shared, questions = parse_program(args.program.read_text(encoding='utf8'), args.program.name)
        rows = [json.loads(line) for line in args.results.read_text(encoding='utf-8-sig').splitlines()]
        print(json.dumps(coverage(shared, questions, rows), sort_keys=True))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print('invalid coverage input:', exc, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
