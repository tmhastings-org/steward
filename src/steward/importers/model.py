"""Common normalized transaction model shared by all importers."""

from __future__ import annotations

import dataclasses
import datetime
from decimal import Decimal


@dataclasses.dataclass(frozen=True)
class FxDetail:
    """Currency-conversion documentation attached to a payment.

    Captures the audit trail ASC 830 bookkeeping needs: what was converted,
    at what rate, and what it cost.
    """

    source_amount: Decimal
    source_currency: str
    rate: Decimal
    fee: Decimal = Decimal("0")
    fee_currency: str = ""


@dataclasses.dataclass(frozen=True)
class ImportedTransaction:
    """One bank/platform transaction, normalized.

    ``amount`` is signed from the account's perspective: positive = money in.
    ``external_id`` must be stable across re-fetches of the same data — it is
    the deduplication key.
    """

    source: str  # "simplefin" | "wise" | "chase-csv"
    external_id: str
    date: datetime.date
    amount: Decimal
    currency: str
    account: str  # target Beancount account, e.g. Assets:Bank:Checking
    payee: str = ""
    memo: str = ""
    fx: FxDetail | None = None

    @property
    def import_id(self) -> str:
        return f"{self.source}:{self.external_id}"
