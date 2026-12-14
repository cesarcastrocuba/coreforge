"""Input safety (PLAT-DEC-007): hostile paths, malformed files and property-based tests on parsers.

Each parser here reads text that a pull request, a release artifact or another repository can
control. Hypothesis feeds them arbitrary text: they either return a value or raise the documented
error, never another exception.
"""

import hashlib

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from coreforge.buildinfo import parse_checksums, verify_checksums
from coreforge.conventions import check_branch, check_header, commit_subject
from coreforge.prcomment import _http
from coreforge.release import changelog_section, is_semver

DIGEST = "a" * 64


def _codes(result):
    return [problem.code for problem in result.problems]


@pytest.mark.parametrize("name", ["../outside.txt", "sub/../../outside.txt", "/etc/hostname"])
def test_checksums_never_leave_the_folder(tmp_path, name):
    dist = tmp_path / "dist"
    dist.mkdir()
    (tmp_path / "outside.txt").write_text("secret")
    (dist / "SHA256SUMS").write_text(f"{DIGEST}  {name}\n")
    assert _codes(verify_checksums(dist)) == ["checksums-unsafe-path"]


def test_checksums_still_verify_files_in_subfolders(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.txt").write_bytes(b"a")
    digest = hashlib.sha256(b"a").hexdigest()
    (tmp_path / "SHA256SUMS").write_text(f"{digest}  sub/a.txt\n")
    result = verify_checksums(tmp_path)
    assert result.ok and result.data["verified"] == 1


def test_checksums_reject_a_digest_that_is_not_hex():
    with pytest.raises(ValueError):
        parse_checksums("z" * 64 + "  a.txt\n")


def test_pr_comments_refuse_a_url_that_is_not_https():
    with pytest.raises(ValueError):
        _http("token")("GET", "file:///etc/hostname", None)


@settings(max_examples=300, deadline=None)
@given(st.text())
def test_parse_checksums_returns_or_raises_value_error(text):
    try:
        entries = parse_checksums(text)
    except ValueError:
        return
    assert all(len(digest) == 64 for digest in entries.values())


@settings(max_examples=200, deadline=None)
@given(st.dictionaries(st.from_regex(r"[a-z0-9_.-]{1,12}(/[a-z0-9_.-]{1,12}){0,2}", fullmatch=True), st.just(DIGEST)))
def test_parse_checksums_round_trips(entries):
    text = "".join(f"{digest}  {name}\n" for name, digest in entries.items())
    assert parse_checksums(text) == entries


@settings(max_examples=300, deadline=None)
@given(st.text(), st.text(max_size=12))
def test_text_parsers_never_crash(text, version):
    changelog_section(text, version)
    is_semver(version)
    commit_subject(text)
    check_branch(text)
    check_header(text)
