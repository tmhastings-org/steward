"""Wise (wise.com) importer — balance statements with FX documentation.

Pulls balance statements from the Wise API and captures, for every
conversion, the exchange rate and fee — the ASC 830 documentation the books
must keep for each foreign-currency payment.

The API token is a secret: store it in the Steward config file, never in a
repository. Statement access is read-only; Steward never initiates
transfers.

API shapes follow https://docs.wise.com/api-docs (balance statements,
``type=COMPACT``). Monetary values arrive as JSON numbers; they are routed
through ``str`` into ``Decimal`` so float artifacts never reach the ledger.
"""

from __future__ import annotations

import datetime
from decimal import Decimal

import httpx

from steward.importers.model import FxDetail, ImportedTransaction

SOURCE = "wise"
API_BASE = "https://api.transferwise.com"


class WiseClient:
    """Minimal read-only Wise API client."""

    def __init__(self, api_token: str, *, base_url: str = API_BASE, timeout: float = 60.0):
        self._headers = {"Authorization": f"Bearer {api_token}"}
        self._base = base_url.rstrip("/")
        self._timeout = timeout

    def _get(self, path: str, params: dict | None = None) -> dict | list:
        response = httpx.get(
            self._base + path, params=params, headers=self._headers, timeout=self._timeout
        )
        response.raise_for_status()
        return response.json()

    def profiles(self) -> list:
        return self._get("/v2/profiles")

    def balances(self, profile_id: int) -> list:
        return self._get(f"/v4/profiles/{profile_id}/balances", {"types": "STANDARD"})

    def balance_statement(
        self,
        profile_id: int,
        balance_id: int,
        currency: str,
        start: datetime.date,
        end: datetime.date,
    ) -> dict:
        return self._get(
            f"/v1/profiles/{profile_id}/balance-statements/{balance_id}/statement.json",
            {
                "currency": currency,
                "intervalStart": f"{start.isoformat()}T00:00:00.000Z",
                "intervalEnd": f"{end.isoformat()}T23:59:59.999Z",
                "type": "COMPACT",
            },
        )


def _decimal(value) -> Decimal:
    return Decimal(str(value))


def normalize_statement(statement: dict, account: str) -> list[ImportedTransaction]:
    """Convert a Wise balance statement to normalized transactions."""
    transactions: list[ImportedTransaction] = []

    for entry in statement.get("transactions", []):
        amount = _decimal(entry["amount"]["value"])
        currency = entry["amount"]["currency"]
        date = datetime.datetime.fromisoformat(
            entry["date"].replace("Z", "+00:00")
        ).date()
        details = entry.get("details", {})

        fx = None
        exchange = entry.get("exchangeDetails")
        if exchange:
            from_amount = exchange.get("fromAmount", {})
            fees = entry.get("totalFees", {})
            fx = FxDetail(
                source_amount=_decimal(from_amount.get("value", "0")),
                source_currency=from_amount.get("currency", ""),
                rate=_decimal(exchange.get("rate", "0")),
                fee=_decimal(fees.get("value", "0")),
                fee_currency=fees.get("currency", currency),
            )

        transactions.append(
            ImportedTransaction(
                source=SOURCE,
                external_id=str(entry.get("referenceNumber", "")),
                date=date,
                amount=amount,
                currency=currency,
                account=account,
                payee=details.get("senderName", "") or details.get("recipient", {}).get("name", ""),
                memo=details.get("description", ""),
                fx=fx,
            )
        )
    return transactions
