# Task 2: Data File Parser Package and CLI

`klparse` reads the KOLUNTHULOG KL-3 leaf scale export files from the Devamalai Small Tea Growers' Co-operative (fictional), checks every bag line against `FORMAT-SPEC.md`, and writes one clean data file, a list of rejected lines with reasons, and a summary.

It uses only the Python standard library (Python 3.9 or newer).

## How to run it

From the repository folder:

```
python -m klparse exports --growers growers.csv --out out
```

It reads every `.kl3` file in `exports/` with one loop and writes three files into `out/`:

- `collections.jsonl`: one JSON object per accepted bag, sorted by centre, date, shift (morning first) and token.
- `rejects.csv`: one row per rejected or cancelled line, with its file name, line number, reason and the original text.
- `summary.json`: counts of accepted records and kilograms, one count per reject reason, ignored lines, and the truncated and count-mismatch files.

## What it checks

Each `R` line goes through the 9 rules of spec section 7 in order, and the first rule that fails is the reason:

1. exactly 9 fields (`malformed`)
2. the checksum matches (`bad_checksum`)
3. every field has the right format: 4-digit token, `G` + 4 digits, `HH:MM`, numbers with a dot or comma, leaf type `C` or `S` (`malformed`)
4. the token was not used earlier in the same file (`duplicate_token`)
5. the grower is in `growers.csv` (`unknown_grower`)
6. the grower is still active (`inactive_grower`)
7. 0.50 to 120.00 kg, after converting pounds for `#UNIT LB` files (`qty_out_of_range`)
8. FLC 40.0 to 95.0 for clonal, 30.0 to 90.0 for seedling (`flc_out_of_range`)
9. moisture 0.5 to 20.0 (`moisture_out_of_range`)

`X` lines move the earlier accepted bag to the rejects as `cancelled`. Other line types such as `H|...` are ignored and counted. A file with no `#END` line is reported as truncated, and an `#END` count that differs from the number of `R` lines is reported as a count mismatch.

## Summary from my run

```
> python -m klparse exports --growers growers.csv --out out
Read 32 files.
Accepted 1738 records, 39541.94 kg.
Rejected 61 lines:
  malformed: 6
  bad_checksum: 12
  duplicate_token: 8
  unknown_grower: 6
  inactive_grower: 4
  qty_out_of_range: 5
  flc_out_of_range: 5
  moisture_out_of_range: 4
  cancelled: 11
Ignored lines: 15
Truncated files: C07_2026-11-15_E.kl3
Count mismatch files: C03_2026-11-14_E.kl3
Output written to out
```

## Tests

```
> python -m unittest discover -s tests -v
test_one_changed_digit_changes_checksum (test_checksum.ChecksumTests.test_one_changed_digit_changes_checksum) ... ok
test_real_line_from_sample (test_checksum.ChecksumTests.test_real_line_from_sample) ... ok
test_spec_worked_example (test_checksum.ChecksumTests.test_spec_worked_example) ... ok
test_byte_order_mark_and_crlf (test_rules.RuleTests.test_byte_order_mark_and_crlf) ... ok
test_cancelled_bag_moves_to_rejects (test_rules.RuleTests.test_cancelled_bag_moves_to_rejects) ... ok
test_changed_digit_is_bad_checksum (test_rules.RuleTests.test_changed_digit_is_bad_checksum) ... ok
test_comma_decimals (test_rules.RuleTests.test_comma_decimals) ... ok
test_duplicate_token_keeps_first (test_rules.RuleTests.test_duplicate_token_keeps_first) ... ok
test_flc_end_points_and_seedling_limit (test_rules.RuleTests.test_flc_end_points_and_seedling_limit) ... ok
test_inactive_grower (test_rules.RuleTests.test_inactive_grower) ... ok
test_lb_file_converted_to_kg (test_rules.RuleTests.test_lb_file_converted_to_kg) ... ok
test_lb_range_checked_after_conversion (test_rules.RuleTests.test_lb_range_checked_after_conversion) ... ok
test_lower_case_grower_code (test_rules.RuleTests.test_lower_case_grower_code) ... ok
test_no_end_line_is_truncated (test_rules.RuleTests.test_no_end_line_is_truncated) ... ok
test_old_date_format (test_rules.RuleTests.test_old_date_format) ... ok
test_accepted_records_match_expected (test_sample.SampleFileTests.test_accepted_records_match_expected) ... ok
test_growers_loaded (test_sample.SampleFileTests.test_growers_loaded) ... ok
test_header (test_sample.SampleFileTests.test_header) ... ok
test_no_warnings_on_clean_file (test_sample.SampleFileTests.test_no_warnings_on_clean_file) ... ok
test_rejects_match_expected (test_sample.SampleFileTests.test_rejects_match_expected) ... ok

----------------------------------------------------------------------
Ran 20 tests in 0.061s

OK
```

`tests/test_rules.py` has 12 tests of my own. Each one builds its own small `.kl3` file in a temporary folder and checks one rule: comma decimals, an `LB` file (and that the range is checked after conversion), a byte order mark with CRLF line endings, the `YYYY/MM/DD` date, a lower-case grower code, a cancelled bag, a duplicate token, a file with no `#END`, FLC end points, a changed digit and an inactive grower.

## Output check

```
> python tools/check_output.py out
PASS  collections.jsonl exists
PASS  rejects.csv exists
PASS  summary.json exists
PASS  every line of collections.jsonl is valid JSON
PASS  every record has exactly the agreed keys, in order
PASS  dates are YYYY-MM-DD
PASS  shift is M or E
PASS  grower codes are upper case G + 4 digits
PASS  leaf is clonal or seedling
PASS  kg, flc and moisture are JSON numbers, not strings
PASS  all kg values are inside 0.50-120.00
PASS  no two records share centre + date + shift + token
PASS  records are sorted by centre, date, shift (M first), token
PASS  rejects.csv has the agreed header
PASS  every reject has a known reason code
PASS  summary.json has exactly the agreed keys
PASS  summary records_accepted equals lines in collections.jsonl
PASS  summary rejected counts add up to the rows in rejects.csv
PASS  summary kg_accepted equals the sum of kg in collections.jsonl

All shape checks passed.
```

## When the exports folder does not exist

```
> python -m klparse nofolder --growers growers.csv
Error: the exports folder 'nofolder' does not exist.
```

The exit code is 1 and there is no traceback.

## Problems I found in the files

- **Comma decimals:** C05 writes `13,86` instead of `13.86` (accepted), for example `C05_2026-11-14_M.kl3` line 26.
- **Damaged line, bad checksum:** `C02_2026-11-14_E.kl3` line 32.
- **Missing field:** the moisture field is gone, so the line has 8 fields, `C06_2026-11-14_E.kl3` line 46.
- **Line cut off by a power failure:** `C07_2026-11-15_E.kl3` line 57, and the file has no `#END` line.
- **Not a number:** `--` as the FLC, `C01_2026-11-15_M.kl3` line 56, and the letter O in `27.4O`, `C07_2026-11-14_M.kl3` line 54.
- **Bad time:** `17:7` instead of `17:07`, `C02_2026-11-15_E.kl3` line 50.
- **Bad leaf type:** `Q` instead of `C` or `S`, `C03_2026-11-14_M.kl3` line 77.
- **Bag sent twice after a power cut:** duplicate token, `C01_2026-11-14_E.kl3` line 30.
- **Grower not in the register:** `C03_2026-11-14_M.kl3` line 33.
- **Grower who has left:** `C02_2026-11-15_M.kl3` line 11.
- **Impossible weight:** 199.99 kg in `C01_2026-11-15_E.kl3` line 48, and 0.00 kg in `C08_2026-11-14_M.kl3` line 50.
- **FLC out of range:** clonal 96.5 in `C01_2026-11-15_E.kl3` line 26.
- **Probe not in the leaf:** moisture 0.3 in `C02_2026-11-14_M.kl3` line 22.
- **Bag cancelled by the operator:** `C01_2026-11-14_E.kl3` line 21.
- **Wrong `#END` count:** `C03_2026-11-14_E.kl3`.
- **Lower-case checksum:** `0d` instead of `0D` (accepted), `C02_2026-11-15_M.kl3` line 11.
