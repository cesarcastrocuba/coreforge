import os
import subprocess

import pytest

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


def _tree(root):
    (root / "b").mkdir(parents=True)
    (root / "b" / "two.txt").write_text("two", encoding="utf-8")
    (root / "one.txt").write_text("one", encoding="utf-8")
    return root


def test_zip_tree_is_reproducible(tmp_path):
    import zipfile

    from coreforge.reproducible import zip_tree

    source = _tree(tmp_path / "src")
    first, second = tmp_path / "a.zip", tmp_path / "b.zip"
    zip_tree(source, first, 1_700_000_000)
    (source / "one.txt").touch()  # a newer file time must not change the archive
    zip_tree(source, second, 1_700_000_000)
    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as archive:
        infos = archive.infolist()
    assert [info.filename for info in infos] == ["b/two.txt", "one.txt"]
    assert {info.date_time for info in infos} == {(2023, 11, 14, 22, 13, 20)}
    assert {info.external_attr >> 16 for info in infos} == {0o100644}


def test_zip_tree_clamps_to_the_zip_epoch(tmp_path):
    import zipfile

    from coreforge.reproducible import zip_tree

    output = tmp_path / "old.zip"
    zip_tree(_tree(tmp_path / "src"), output, 0)
    with zipfile.ZipFile(output) as archive:
        assert archive.infolist()[0].date_time == (1980, 1, 1, 0, 0, 0)


def test_zip_tree_refuses_bad_inputs(tmp_path):
    from coreforge.reproducible import zip_tree

    source = _tree(tmp_path / "src")
    for output, epoch in ((source / "inside.zip", 1), (tmp_path / "x.zip", -1)):
        with pytest.raises(ValueError):
            zip_tree(source, output, epoch)
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError, match="empty"):
        zip_tree(empty, tmp_path / "e.zip", 1)
    (source / "link").symlink_to(source / "one.txt")
    with pytest.raises(ValueError, match="symlinks"):
        zip_tree(source, tmp_path / "l.zip", 1)
    done = tmp_path / "done.zip"
    done.write_bytes(b"")
    with pytest.raises(FileExistsError):
        zip_tree(_tree(tmp_path / "s2"), done, 1)
