"""Tests for config loading and its safety rails."""

from pathlib import Path

import pytest

from steward.config import ConfigError, load_config, permission_warnings

GOOD_CONFIG = """\
ledger_dir = "/tmp/example-ledger"

[simplefin]
access_url = "https://user:pass@bridge.example.org/simplefin"

[simplefin.accounts]
"ACT-1001" = "Assets:Bank:Checking"

[wise]
api_token = "fake-token-for-tests"
profile_id = 42

[wise.balances]
USD = "Assets:Bank:Wise:USD"
"""


def write_config(directory: Path) -> Path:
    path = directory / "config.toml"
    path.write_text(GOOD_CONFIG)
    path.chmod(0o600)
    return path


def test_loads_and_exposes_fields(tmp_path: Path):
    config = load_config(write_config(tmp_path))
    assert config.simplefin_accounts == {"ACT-1001": "Assets:Bank:Checking"}
    assert config.wise_profile_id == 42
    assert config.wise_balance_accounts == {"USD": "Assets:Bank:Wise:USD"}
    assert str(config.ledger_dir) == "/tmp/example-ledger"


def test_missing_file_is_config_error(tmp_path: Path):
    with pytest.raises(ConfigError, match="No config at"):
        load_config(tmp_path / "nope.toml")


def test_refuses_config_inside_git_worktree(tmp_path: Path):
    (tmp_path / ".git").mkdir()
    path = write_config(tmp_path)
    with pytest.raises(ConfigError, match="git working tree"):
        load_config(path)


def test_permission_warning_on_group_readable(tmp_path: Path):
    path = write_config(tmp_path)
    path.chmod(0o644)
    warnings = permission_warnings(path)
    assert warnings and "chmod 600" in warnings[0]
    path.chmod(0o600)
    assert permission_warnings(path) == []


def test_missing_sections_raise_helpful_errors(tmp_path: Path):
    path = tmp_path / "config.toml"
    path.write_text('ledger_dir = "/tmp/x"\n')
    config = load_config(path)
    with pytest.raises(ConfigError, match="steward claim"):
        _ = config.simplefin_access_url
    with pytest.raises(ConfigError, match="api_token"):
        _ = config.wise_api_token
