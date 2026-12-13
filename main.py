"""Analizza un CSV di produzione e salva il report per macchina."""

import argparse
import csv
import sys
from pathlib import Path

import analyzer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, default=Path("production.csv"),
                        help="file da analizzare (predefinito: production.csv)")
    parser.add_argument("-o", "--output", type=Path, default=Path("result.csv"),
                        help="report da generare (predefinito: result.csv)")
    args = parser.parse_args()
    rejected = 0

    def warn(line, reason):
        nonlocal rejected
        rejected += 1
        print(f"Riga {line} esclusa: {reason}", file=sys.stderr)

    try:
        if args.output.exists() and args.input.samefile(args.output):
            parser.error("scegli un file di output diverso dall’input")
        rows = analyzer.load_valid_rows(args.input, on_reject=warn)
        if not rows:
            parser.error("nessuna rilevazione valida, report non generato")
        analysis = analyzer.machines_analyzer(rows)
        analyzer.save_report(analysis, args.output)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))

    print(f"Righe valide: {len(rows)} | Escluse: {rejected} | Macchine: {len(analysis)}")
    analyzer.result(analysis)
    print(f"N/A = indicatore non calcolabile. Report salvato in {args.output}")


if __name__ == "__main__":
    main()
