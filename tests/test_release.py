from coreforge.release import changelog_section, is_semver, release_check

CHANGELOG = """# Changelog

## [Unreleased]

## [1.2.0] - 2026-12-10

### Added

- Thing.

## [1.1.0] - 2026-12-01

- Old.
"""


def test_semver():
    assert is_semver("1.2.3")
    assert not is_semver("1.2")
    assert not is_semver("01.2.3")
    assert not is_semver("1.2.3-rc.1")
    assert is_semver("1.2.3-rc.1", allow_prerelease=True)


def test_changelog_section():
    assert changelog_section(CHANGELOG, "1.2.0") == "### Added\n\n- Thing.\n"
    assert changelog_section(CHANGELOG, "Unreleased") is None
    assert changelog_section(CHANGELOG, "9.9.9") is None


def test_release_check(tmp_path):
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\nversion = "1.2.0"\n')
    (tmp_path / "__init__.py").write_text('__version__ = "1.1.0"\n')
    ok = release_check("1.2.0", root=tmp_path, version_files=["pyproject.toml"])
    assert ok.ok
    assert ok.data["notes"].startswith("### Added")
    bad = release_check(
        "1.2.0", root=tmp_path, version_files=["pyproject.toml", "__init__.py", "VERSION"], existing_tags=["v1.2.0"]
    )
    assert sorted(p.code for p in bad.problems) == ["tag-exists", "version-file-missing", "version-mismatch"]
    assert [p.code for p in release_check("1.3", root=tmp_path).problems] == [
        "version-invalid",
        "changelog-section-missing",
    ]
