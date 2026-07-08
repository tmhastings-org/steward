"""SimpleFIN Bridge importer — read-only bank transaction sync.

SimpleFIN (https://www.simplefin.org/) is an open protocol for read-only
access to bank data. SimpleFIN Bridge connects to thousands of US
institutions (including Chase) through its aggregator; the bank credentials
live at the Bridge, never here.

Flow:

1. User creates a SimpleFIN Bridge account and connects their bank there.
2. Bridge issues a one-time *setup token* (a base64-encoded claim URL).
3. ``steward claim <token>`` POSTs to the claim URL exactly once and
   receives the permanent *access URL* (contains basic-auth credentials).
   The user stores it in the Steward config file — never in a repository.
4. ``steward import simplefin`` GETs ``<access url>/accounts`` and
   normalizes the transactions.

The access URL is a read-only credential: treat it like a password.
"""

from __future__ import annotations

import base64
import datetime
from decimal import Decimal
from urllib.parse import urlsplit, urlunsplit

import httpx

from steward.importers.model import ImportedTransaction

SOURCE = "simplefin"


def claim_access_url(setup_token: str, *, timeout: float = 30.0) -> str:
    """Exchange a one-time setup token for the permanent access URL."""
    claim_url = base64.b64decode(setup_token.strip()).decode("utf-8")
    if not claim_url.startswith("https://"):
        raise ValueError("setup token did not decode to an https claim URL")
    response = httpx.post(claim_url, timeout=timeout)
    response.raise_for_status()
    return response.text.strip()


def split_credentials(access_url: str) -> tuple[str, tuple[str, str] | None]:
    """Split ``https://user:pass@host/path`` into (bare URL, (user, pass)).

    Credentials are passed to httpx explicitly rather than left in the URL,
    so they can never leak into logs via a printed request URL.
    """
    parts = urlsplit(access_url)
    if parts.username is None:
        return access_url, None
    host = parts.hostname or ""
    if parts.port:
        host = f"{host}:{parts.port}"
    bare = urlunsplit((parts.scheme, host, parts.path, parts.query, parts.fragment))
    return bare, (parts.username or "", parts.password or "")


def fetch_accounts(
    access_url: str,
    *,
    start_date: datetime.date | None = None,
    timeout: float = 60.0,
) -> dict:
    """GET /accounts from the bridge; returns the raw SimpleFIN payload."""
    bare_url, auth = split_credentials(access_url)
    params: dict[str, int] = {}
    if start_date is not None:
        epoch = datetime.datetime.combine(
            start_date, datetime.time.min, tzinfo=datetime.timezone.utc
        )
        params["start-date"] = int(epoch.timestamp())
    response = httpx.get(
        bare_url.rstrip("/") + "/accounts", params=params, auth=auth, timeout=timeout
    )
    response.raise_for_status()
    return response.json()


def normalize(
    payload: dict, account_map: dict[str, str]
) -> tuple[list[ImportedTransaction], list[str]]:
    """Convert a SimpleFIN payload to normalized transactions.

    ``account_map`` maps SimpleFIN account ids to Beancount accounts.
    Returns (transactions, unmapped_account_names) — unmapped accounts are
    skipped and reported so the user can extend their config.
    """
    transactions: list[ImportedTransaction] = []
    unmapped: list[str] = []

    for account in payload.get("accounts", []):
        target = account_map.get(account.get("id", ""))
        if target is None:
            unmapped.append(f'{account.get("name", "?")} (id: {account.get("id", "?")})')
            continue
        currency = account.get("currency", "USD")
        for txn in account.get("transactions", []):
            posted = datetime.datetime.fromtimestamp(
                int(txn["posted"]), tz=datetime.timezone.utc
            ).date()
            transactions.append(
                ImportedTransaction(
                    source=SOURCE,
                    external_id=f'{account["id"]}:{txn["id"]}',
                    date=posted,
                    amount=Decimal(str(txn["amount"])),
                    currency=currency,
                    account=target,
                    payee=txn.get("payee", ""),
                    memo=txn.get("description", ""),
                )
            )
    return transactions, unmapped
