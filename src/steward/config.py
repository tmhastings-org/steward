"""Steward configuration — the one place credentials are allowed to live.

Config is a TOML file at ``~/.config/steward/config.toml`` (override with
``STEWARD_CONFIG``). It holds read-only credentials (SimpleFIN access URL,
Wise API token) and account mappings::

    ledger_dir = "/home/me/my-org-ledger"

    [simplefin]
    access_url = "https://user:pass@bridge.simplefin.org/simplefin"

    [simplefin.accounts]
    "ACT-123-checking" = "Assets:Bank:Checking"

    [wise]
    api_token = "..."
    profile_id = 12345

    [wise.balances]
    USD = "Assets:Bank:Wise:USD"

Safety rails enforced here:

- The config file must NOT live inside a git working tree (it would be one
  ``git add -A`` away from a public repo). Loading refuses if it does.
- World/group-readable config files produce a loud warning.
"""

from __future__ import annotations

import dataclasses
import os
import stat
import tomllib
from pathlib import Path

ENV_VAR = "STEWARD_CONFIG"
DEFAULT_PATH = Path.home() / ".config" / "steward" / "config.toml"


class ConfigError(Exception):
    """Configuration missing or unsafe."""


@dataclasses.dataclass(frozen=True)
class Config:
    path: Path
    raw: dict

    @property
    def ledger_dir(self) -> Path:
        value = self.raw.get("ledger_dir")
        if not value:
            raise ConfigError(f"'ledger_dir' not set in {self.path}")
        return Path(value).expanduser()

    @property
    def simplefin_access_url(self) -> str:
        url = self.raw.get("simplefin", {}).get("access_url", "")
        if not url:
            raise ConfigError(
                f"[simplefin].access_url not set in {self.path} — run 'steward claim' first"
            )
        return url

    @property
    def simplefin_accounts(self) -> dict[str, str]:
        return dict(self.raw.get("simplefin", {}).get("accounts", {}))

    @property
    def wise_api_token(self) -> str:
        token = self.raw.get("wise", {}).get("api_token", "")
        if not token:
            raise ConfigError(f"[wise].api_token not set in {self.path}")
        return token

    @property
    def wise_profile_id(self) -> int:
        value = self.raw.get("wise", {}).get("profile_id")
        if not value:
            raise ConfigError(f"[wise].profile_id not set in {self.path}")
        return int(value)

    @property
    def wise_balance_accounts(self) -> dict[str, str]:
        return dict(self.raw.get("wise", {}).get("balances", {}))


def _inside_git_worktree(path: Path) -> bool:
    for parent in [path.parent, *path.parent.parents]:
        if (parent / ".git").exists():
            return True
    return False


def permission_warnings(path: Path) -> list[str]:
    warnings = []
    mode = path.stat().st_mode
    if mode & (stat.S_IRGRP | stat.S_IROTH):
        warnings.append(
            f"WARNING: {path} is readable by other users — run: chmod 600 {path}"
        )
    return warnings


def load_config(path: Path | None = None) -> Config:
    config_path = path or Path(os.environ.get(ENV_VAR, "") or DEFAULT_PATH)
    if not config_path.exists():
        raise ConfigError(
            f"No config at {config_path}. Create it (chmod 600) — see docs/importers.md."
        )
    if _inside_git_worktree(config_path):
        raise ConfigError(
            f"Refusing to load {config_path}: it is inside a git working tree. "
            "Credentials must never live where a commit can reach them — move the "
            f"file to {DEFAULT_PATH} (outside any repository)."
        )
    with config_path.open("rb") as handle:
        raw = tomllib.load(handle)
    return Config(path=config_path, raw=raw)
