"""Parser for KOLUNTHULOG KL-3 export files."""
from __future__ import annotations

import csv
import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from .checksum import kl3_checksum, split_body_and_checksum
from .models import FileResult, Record, Reject


def load_growers(path: str | Path) -> dict[str, str]:
    """Read growers.csv and return {grower_code: status}."""
    growers = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            growers[row["grower_code"].strip().upper()] = row["status"].strip()
    return growers


def parse_date(text: str) -> str:
    """Turn '14-11-2026' or '2026/11/14' into '2026-11-14'."""
    for fmt in ("%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise ValueError(f"bad date: {text!r}")


_NUMBER = re.compile(r"[0-9]+([.,][0-9]+)?")


def to_decimal(text: str) -> Decimal:
    """Turn '12.40' or '12,40' into Decimal('12.40')."""
    if not _NUMBER.fullmatch(text):
        raise ValueError(f"bad number: {text!r}")
    return Decimal(text.replace(",", "."))


# Field formats from spec section 3
_TOKEN = re.compile(r"[0-9]{4}")
_GROWER = re.compile(r"[Gg][0-9]{4}")
_TIME = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]")
_LEAF = {"C": "clonal", "S": "seedling"}

LB_TO_KG = Decimal("0.4536")
TWO_DP = Decimal("0.01")

# Ranges from spec section 7 (end points included)
QTY_MIN, QTY_MAX = Decimal("0.50"), Decimal("120.00")
FLC_RANGE = {"C": (Decimal("40.0"), Decimal("95.0")),
             "S": (Decimal("30.0"), Decimal("90.0"))}
MOIST_MIN, MOIST_MAX = Decimal("0.5"), Decimal("20.0")


def _check_fields(fields: list[str]):
    """Rule 3: return (qty, flc, moisture) or None if any field is malformed."""
    _, token, grower, time, qty, flc, moist, leaf, _ = fields
    if not (_TOKEN.fullmatch(token) and _GROWER.fullmatch(grower)
            and _TIME.fullmatch(time) and leaf in _LEAF):
        return None
    try:
        return to_decimal(qty), to_decimal(flc), to_decimal(moist)
    except ValueError:
        return None


def parse_file(path: str | Path, growers: dict[str, str]) -> FileResult:
    """Parse one .kl3 file and validate every record against the spec."""
    path = Path(path)
    result = FileResult(source_file=path.name)

    # Section 1: the BOM is removed by utf-8-sig; strip() removes CR from CRLF.
    text = path.read_text(encoding="utf-8-sig", errors="replace")

    end_count = None
    r_lines = 0
    seen_tokens = set()   # tokens of R lines that passed rules 1-3
    accepted = {}         # token -> (Record, raw line) for X cancellations

    for line_no, raw in enumerate(text.split("\n"), start=1):
        line = raw.strip()
        if not line:
            continue

        # Section 2: header lines
        if line.startswith("#"):
            parts = line.split()
            tag = parts[0].upper()
            if tag == "#CENTRE" and len(parts) > 1:
                result.centre_id = parts[1]
            elif tag == "#DATE" and len(parts) > 1:
                result.date = parse_date(parts[1])
            elif tag == "#SHIFT" and len(parts) > 1:
                result.shift = parts[1].upper()
            elif tag == "#UNIT" and len(parts) > 1:
                result.unit = parts[1].upper()
            elif tag == "#END":
                end_count = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else -1
            continue

        fields = line.split("|")
        kind = fields[0]

        # Section 6: cancellations
        if kind == "X":
            if len(fields) >= 2 and fields[1] in accepted:
                record, original = accepted.pop(fields[1])
                result.records.remove(record)
                result.rejects.append(
                    Reject(path.name, record.line_no, "cancelled", original))
            continue

        # Section 6: unknown line types (and anything else that is not R)
        if kind != "R":
            result.ignored_lines += 1
            continue

        # Section 7: the 9 rules, first failure wins
        r_lines += 1

        def reject(reason: str) -> None:
            result.rejects.append(Reject(path.name, line_no, reason, line))

        if len(fields) != 9:                                   # rule 1
            reject("malformed")
            continue
        body, checksum = split_body_and_checksum(line)
        if kl3_checksum(body) != checksum.upper():             # rule 2
            reject("bad_checksum")
            continue
        numbers = _check_fields(fields)
        if numbers is None:                                    # rule 3
            reject("malformed")
            continue
        token, grower, time, leaf = fields[1], fields[2].upper(), fields[3], fields[7]
        if token in seen_tokens:                               # rule 4
            reject("duplicate_token")
            continue
        seen_tokens.add(token)
        if grower not in growers:                              # rule 5
            reject("unknown_grower")
            continue
        if growers[grower] == "left":                          # rule 6
            reject("inactive_grower")
            continue

        qty, flc, moist = numbers
        if result.unit == "LB":                                # section 5
            kg = (qty * LB_TO_KG).quantize(TWO_DP, rounding=ROUND_HALF_UP)
        else:
            kg = qty
        if not QTY_MIN <= kg <= QTY_MAX:                       # rule 7
            reject("qty_out_of_range")
            continue
        low, high = FLC_RANGE[leaf]
        if not low <= flc <= high:                             # rule 8
            reject("flc_out_of_range")
            continue
        if not MOIST_MIN <= moist <= MOIST_MAX:                # rule 9
            reject("moisture_out_of_range")
            continue

        record = Record(
            centre_id=result.centre_id, date=result.date, shift=result.shift,
            token=token, grower_code=grower, time=time,
            kg=kg.quantize(TWO_DP, rounding=ROUND_HALF_UP),
            flc=flc, moisture=moist, leaf=_LEAF[leaf],
            source_file=path.name, line_no=line_no,
        )
        result.records.append(record)
        accepted[token] = (record, line)

    # Section 8: file-level warnings
    if end_count is None:
        result.truncated = True
    elif end_count != r_lines:
        result.count_mismatch = True

    result.rejects.sort(key=lambda r: r.line_no)
    return result
