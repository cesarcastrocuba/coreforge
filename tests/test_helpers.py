import os
import subprocess

from coreforge.licenses import PackageLicense, check_licenses, is_copyleft_only
from coreforge.prcomment import marker, upsert_comment
from coreforge.reproducible import epoch_datetime, reproducible_env, source_date_epoch


def test_epoch_from_env_and_git(tmp_path, monkeypatch):
    assert source_date_epoch(environ={"SOURCE_DATE_EPOCH": "42"}) == 42
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    env = {**os.environ, "GIT_COMMITTER_DATE": "@1700000000 +0000", "GIT_AUTHOR_DATE": "@1700000000 +0000"}
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.com",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "chore: init",
        ],
        check=True,
        env=env,
    )
    assert source_date_epoch(tmp_path, environ={}) == 1700000000
    assert epoch_datetime(0).isoformat() == "1970-01-01T00:00:00+00:00"


def test_reproducible_env_restores(monkeypatch):
    monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    monkeypatch.setenv("TZ", "Europe/Madrid")
    with reproducible_env(7) as values:
        assert os.environ["SOURCE_DATE_EPOCH"] == "7" and os.environ["TZ"] == "UTC"
        assert values == {"SOURCE_DATE_EPOCH": "7", "TZ": "UTC"}
    assert "SOURCE_DATE_EPOCH" not in os.environ
    assert os.environ["TZ"] == "Europe/Madrid"


def test_copyleft_rules():
    assert is_copyleft_only("GPL-3.0-only")
    assert is_copyleft_only("GNU Affero General Public License v3")
    assert not is_copyleft_only("LGPL-2.1-or-later")
    assert not is_copyleft_only("GNU Lesser General Public License v3 (LGPLv3)")
    assert not is_copyleft_only("MIT OR GPL-3.0")
    assert not is_copyleft_only("Apache-2.0")


def test_check_licenses():
    packages = [
        PackageLicense("ok", "1", "MIT", "License-Expression"),
        PackageLicense("bad", "1", "AGPL-3.0", "License-Expression"),
        PackageLicense("unknown", "1", None, "none"),
        PackageLicense("reviewed", "1", "GPL-2.0", "classifier"),
    ]
    result = check_licenses(packages, exceptions={"Reviewed": "used only as a CLI tool, not imported"})
    assert sorted((p.code, p.severity.value) for p in result.problems) == [
        ("license-copyleft", "error"),
        ("license-exception", "info"),
        ("license-unknown", "warning"),
    ]
    strict = check_licenses(packages[2:3], strict=True)
    assert not strict.ok


def test_installed_licenses_are_readable():
    result = check_licenses()
    assert result.data["packages"]


def test_upsert_comment_updates_then_creates():
    calls = []
    existing = [{"id": 1, "body": "other"}, {"id": 2, "body": f"{marker('ci')}\nold"}]

    def http(method, url, payload):
        calls.append((method, url.split("/repos/")[1], payload))
        if method == "GET":
            return existing
        return {"id": 3}

    assert upsert_comment("o/r", 5, "ci", "new body", http=http) == ("updated", 2)
    assert calls[-1] == ("PATCH", "o/r/issues/comments/2", {"body": f"{marker('ci')}\nnew body\n"})
    existing.pop()
    assert upsert_comment("o/r", 5, "ci", "again", http=http) == ("created", 3)
    assert calls[-1][0] == "POST"
