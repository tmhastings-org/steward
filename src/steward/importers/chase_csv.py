"""Chase business checking CSV fallback importer.

The primary Chase path is SimpleFIN sync; this importer exists for gap-fill
(history predating the SimpleFIN connection) and as a no-dependency fallback.

Chase business checking exports use the column layout::

    Details,Posting Date,Description,Amount,Type,Balance,Check or Slip #

Chase CSVs carry no stable transaction id, so the dedupe key is a hash of
(date, amount, description, balance). Caveat documented in docs/importers.md:
two *identical* same-day transactions with an identical running balance would
collide — vanishingly rare, and the staging review step catches it.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import io
from decimal import Decimal

from steward.importers.model import ImportedTransaction

SOURCE = "chase-csv"
EXPECTED_COLUMNS = {"Details", "Posting Date", "Description", "Amount"}


def parse(text: str, account: str) -> list[ImportedTransaction]:
    """Parse Chase business checking CSV text into normalized transactions."""
    reader = csv.DictReader(io.StringIO(text))
    fields = set(reader.fieldnames or [])
    missing = EXPECTED_COLUMNS - fields
    if missing:
        raise ValueError(
            f"not a Chase business checking CSV — missing columns: {sorted(missing)}"
        )

    transactions: list[ImportedTransaction] = []
    for row in reader:
        if not row.get("Posting Date"):
            continue
        date = datetime.datetime.strptime(row["Posting Date"].strip(), "%m/%d/%Y").date()
        amount = Decimal(row["Amount"].replace(",", "").strip())
        description = row.get("Description", "").strip()
        fingerprint = hashlib.sha256(
            f'{date.isoformat()}|{amount}|{description}|{row.get("Balance", "")}'.encode()
        ).hexdigest()[:16]
        transactions.append(
            ImportedTransaction(
                source=SOURCE,
                external_id=fingerprint,
                date=date,
                amount=amount,
                currency="USD",
                account=account,
                memo=description,
            )
        )
    return transactions
