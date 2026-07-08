"""Importers: bank and payment-platform data into the staging ledger.

Design rules every importer follows:

1. **Read-only credentials only.**  SimpleFIN access URLs and Wise API tokens
   grant read access to transaction data; nothing in Steward can move money.
2. **Credentials never enter a repository.**  They live in the Steward config
   file (outside both the code repo and the ledger repo) — see
   :mod:`steward.config`.
3. **Imports land in staging, not the ledger.**  Imported entries are written
   to ``staging.beancount`` (flagged ``!``, balanced against
   ``Equity:Uncategorized``) and enter the real books only when a human
   categorizes them with the required fund/function/donor/region tags.
4. **Every entry carries an ``import-id``** so re-running an import is
   idempotent — already-seen transactions are skipped, never duplicated.
"""

from steward.importers.model import FxDetail, ImportedTransaction

__all__ = ["FxDetail", "ImportedTransaction"]
