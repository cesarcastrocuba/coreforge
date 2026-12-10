import hashlib
import json

from coreforge.buildinfo import (
    BUILD_INFO_SCHEMA,
    BuildInfo,
    collect_artifacts,
    lock_entry,
    parse_checksums,
    verify_checksums,
    write_build_info,
)


def test_build_info_and_checksums(tmp_path):
    out = tmp_path / "dist"
    (out / "sub").mkdir(parents=True)
    (out / "book.pdf").write_bytes(b"pdf")
    (out / "sub" / "site.zip").write_bytes(b"zip")
    (tmp_path / "requirements.txt").write_text("x @ git+https://example/x@abc\n")
    info = BuildInfo(
        "demo",
        "1.2.3",
        commit="a" * 40,
        source_date_epoch=0,
        tools={"quarto": "1.8.25"},
        lock=lock_entry(tmp_path, tmp_path / "requirements.txt"),
        artifacts=collect_artifacts(out),
    )
    write_build_info(out, info)
    doc = json.loads((out / "build-info.json").read_text())
    assert doc["schema"] == BUILD_INFO_SCHEMA
    assert [a["path"] for a in doc["artifacts"]] == ["book.pdf", "sub/site.zip"]
    assert doc["artifacts"][0]["sha256"] == hashlib.sha256(b"pdf").hexdigest()
    assert doc["lock"]["file"] == "requirements.txt"
    assert BuildInfo.from_dict(doc).to_json() == info.to_json()
    sums = parse_checksums((out / "SHA256SUMS").read_text())
    assert set(sums) == {"book.pdf", "sub/site.zip"}
    # Re-collecting skips the metadata files themselves.
    assert [a.path for a in collect_artifacts(out)] == ["book.pdf", "sub/site.zip"]
    assert verify_checksums(out).ok


def test_verify_reports_changed_and_missing(tmp_path):
    (tmp_path / "a").write_bytes(b"1")
    (tmp_path / "b").write_bytes(b"2")
    write_build_info(tmp_path, BuildInfo("demo", "1.0.0", artifacts=collect_artifacts(tmp_path)))
    (tmp_path / "a").write_bytes(b"changed")
    (tmp_path / "b").unlink()
    result = verify_checksums(tmp_path)
    assert sorted(p.code for p in result.problems) == ["artifact-changed", "artifact-missing"]


def test_verify_without_sums(tmp_path):
    assert [p.code for p in verify_checksums(tmp_path).problems] == ["checksums-missing"]
