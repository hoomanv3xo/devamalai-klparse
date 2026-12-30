"""Command-line entry point:  python -m klparse EXPORTS_DIR --growers growers.csv --out out

The argument parsing is done for you. Finish run().
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .models import REJECT_REASONS
from .parser import load_growers, parse_file


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="klparse", description="Parse KL-3 analyser export files.")
    p.add_argument("exports_dir", type=Path, help="folder that contains the .kl3 files")
    p.add_argument("--growers", type=Path, required=True, help="path to growers.csv")
    p.add_argument("--out", type=Path, default=Path("out"), help="output folder (created if missing)")
    return p


def run(exports_dir: Path, growers_path: Path, out_dir: Path) -> int:
    """Parse every .kl3 file in exports_dir (sorted by name) and write:

      out/collections.jsonl   one JSON object per accepted record, sorted by
                              centre_id, date, shift (M before E), token
      out/rejects.csv         header: source_file,line_no,reason,raw_line
                              sorted by source_file, then line_no
      out/summary.json        see README.md for the exact keys

    Print a short human-readable summary too. Return 0 on success.
    Return 1 (and print a clear message, no traceback) if exports_dir or
    the growers file does not exist.
    """
    if not exports_dir.is_dir():
        print(f"Error: the exports folder '{exports_dir}' does not exist.")
        return 1
    if not growers_path.is_file():
        print(f"Error: the growers file '{growers_path}' does not exist.")
        return 1

    growers = load_growers(growers_path)
    files = sorted(exports_dir.glob("*.kl3"))

    records = []
    rejects = []
    ignored = 0
    truncated_files = []
    count_mismatch_files = []
    for path in files:
        result = parse_file(path, growers)
        records.extend(result.records)
        rejects.extend(result.rejects)
        ignored += result.ignored_lines
        if result.truncated:
            truncated_files.append(path.name)
        if result.count_mismatch:
            count_mismatch_files.append(path.name)

    # Sort orders from README.md
    shift_order = {"M": 0, "E": 1}
    records.sort(key=lambda r: (r.centre_id, r.date, shift_order.get(r.shift, 2), r.token))
    rejects.sort(key=lambda r: (r.source_file, r.line_no))

    out_dir.mkdir(parents=True, exist_ok=True)

    with open(out_dir / "collections.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r.to_json_dict()) + "\n")

    with open(out_dir / "rejects.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["source_file", "line_no", "reason", "raw_line"])
        for r in rejects:
            writer.writerow(r.to_row())

    counts = {reason: 0 for reason in REJECT_REASONS}
    for r in rejects:
        counts[r.reason] += 1
    total_kg = sum((r.kg for r in records), Decimal("0"))
    summary = {
        "files_read": len(files),
        "records_accepted": len(records),
        "kg_accepted": float(total_kg.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "rejected": counts,
        "ignored_lines": ignored,
        "truncated_files": truncated_files,
        "count_mismatch_files": count_mismatch_files,
    }
    with open(out_dir / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")

    print(f"Read {summary['files_read']} files.")
    print(f"Accepted {summary['records_accepted']} records, {summary['kg_accepted']} kg.")
    print(f"Rejected {len(rejects)} lines:")
    for reason, n in counts.items():
        if n:
            print(f"  {reason}: {n}")
    print(f"Ignored lines: {ignored}")
    print(f"Truncated files: {', '.join(truncated_files) or 'none'}")
    print(f"Count mismatch files: {', '.join(count_mismatch_files) or 'none'}")
    print(f"Output written to {out_dir}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    return run(args.exports_dir, args.growers, args.out)


if __name__ == "__main__":
    sys.exit(main())
