#!/usr/bin/env python3
"""
Convert the okfibi OKI-4 catch-up journal (config/oki/journal-2025-12_2026-11.json)
into a ledger-cli file that slow-ledg can serve.

The journal is the validated, reconciled OK IT Consulting ApS bookkeeping
(84 txns, 2025-12..2026-11, DKK; aggregates reconciled against the Billy
snapshot 2026-10-28 by okfibi's generator + CI drift check).

Posting conventions written here:
  - debits positive, credits negative, commodity DKK after the amount
  - every txn carries the cleared marker (*) — the catch-up journal is
    validated and reconciled, so slow-ledg derives status=cleared from it
  - txn code = the stable oki4-NNNN id (ledger %(code) → slow-ledg transaction id)
  - narration is a comment on the first posting (ledger %(note) → narration)
  - account names are '<TypeRoot>:<accountNo> <text>' so slow-ledg's
    account-type grouping and account regex filters work unchanged

Usage:
  python3 scripts/convert_okfibi_journal.py \
      [--journal /path/to/okfibi/config/oki/journal-2025-12_2026-11.json] \
      [--out data/production.ledger]

The converter hard-fails if any txn does not balance or if the generated
file's bank aggregates do not match the journal's own reconciliation
constants (bankNet5711 / bankNet5712).
"""

import argparse
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

# Danish chart (kontoplan) number -> ledger type root. Anything unlisted fails loudly.
def type_root(account_no: str, text: str) -> str:
    if account_no == "300000":
        return "Equity"
    if account_no == "3750":
        return "Liabilities"  # Momsafregning (VAT settlement)
    if account_no == "3000":
        return "Income"       # Salg
    if account_no in ("1490",):
        return "Assets"       # Ejerkonto (owner current account)
    if account_no.startswith("57") or account_no.startswith("13"):
        return "Assets"       # bank accounts + prepaid expenses
    if account_no.startswith(("51", "52", "6", "7", "8")):
        return "Expenses"
    raise SystemExit(f"unmapped account number {account_no!r} ({text!r}) — extend type_root()")

EXPECTED_BANK_NET = {"5711": Decimal("14.41"), "5712": Decimal("8732.18")}


def fmt_amount(d: Decimal) -> str:
    d = d.quantize(Decimal("0.01"))
    return f"{d:.2f}"


def convert(journal_path: Path, out_path: Path) -> None:
    data = json.loads(journal_path.read_text(encoding="utf-8"))
    txns = data["txns"]
    if not txns:
        raise SystemExit("journal contains no txns")

    out_lines = [
        "; OK IT Consulting ApS — catch-up journal 2025-12..2026-11 (DKK)",
        f"; generated from {journal_path} by scripts/convert_okfibi_journal.py",
        f"; source journal meta state: {data['meta'].get('state')}, txns: {len(txns)}",
        "",
    ]

    bank_net = {"5711": Decimal("0"), "5712": Decimal("0")}

    for t in txns:
        date = t["date"]
        payee = t["payee"]
        code = t.get("id", "")
        narration = t.get("description") or code
        out_lines.append(f"{date}" + (f" ({code})" if code else "") + f" * {payee}")

        total = Decimal("0")
        first = True
        for line in t["lines"]:
            acct_no = str(line["accountNo"])
            text = line.get("text", "").strip() or acct_no
            name = f"{type_root(acct_no, text)}:{acct_no} {text}"
            amt = Decimal(str(line["amount"]))
            signed = amt if line["side"] == "debit" else -amt
            total += signed
            if acct_no in bank_net:
                bank_net[acct_no] += signed
            suffix = f"    ; {narration}" if first else ""
            out_lines.append(f"    {name:<58} {fmt_amount(signed):>12} DKK{suffix}")
            first = False
        if total != 0:
            raise SystemExit(f"txn {t.get('id')} does not balance (delta {total})")
        out_lines.append("")

    for acct, expected in EXPECTED_BANK_NET.items():
        if bank_net[acct] != expected:
            raise SystemExit(
                f"reconciliation failed: bank {acct} net {bank_net[acct]} != expected {expected}"
            )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(out_lines), encoding="utf-8")
    print(f"wrote {out_path}: {len(txns)} txns; bank nets { {k: str(v) for k, v in bank_net.items()} }")


def main() -> None:
    here = Path(__file__).resolve().parent.parent
    default_journal = here.parent / "okfibi" / "config" / "oki" / "journal-2025-12_2026-11.json"
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--journal", type=Path, default=Path(os.environ.get("OKFIBI_JOURNAL", default_journal)))
    ap.add_argument("--out", type=Path, default=here / "data" / "production.ledger")
    a = ap.parse_args()
    if not a.journal.exists():
        raise SystemExit(f"journal not found: {a.journal} (pass --journal or set OKFIBI_JOURNAL)")
    convert(a.journal, a.out)


if __name__ == "__main__":
    main()
