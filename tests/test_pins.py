from coreforge.pins import check_pins, find_pins, latest_tag, resolve_tag

SHA = "73c5a5a8d934fc0f9daa504f94792b6b11746323"
TEXT = f"""
handbookforge @ git+https://github.com/cesarcastrocuba/handbookforge@{SHA} # v0.26.0
docforge @ git+https://github.com/cesarcastrocuba/docforge.git@main
    uses: cesarcastrocuba/coreforge/.github/workflows/reusable-hygiene.yml@{SHA} # v0.1.0
    uses: actions/checkout@{SHA}
"""


def test_find_and_check_pins():
    pins = find_pins("f", TEXT)
    assert [(p.repo, p.tag) for p in pins] == [
        ("cesarcastrocuba/handbookforge", "v0.26.0"),
        ("cesarcastrocuba/docforge", None),
        ("cesarcastrocuba/coreforge", "v0.1.0"),
        ("actions/checkout", None),
    ]
    result = check_pins(pins)
    assert sorted((p.code, p.line) for p in result.problems) == [("pin-not-exact", 3), ("pin-without-tag", 5)]
    only = find_pins("f", TEXT, repos=["cesarcastrocuba/coreforge"])
    assert [p.line for p in only] == [4]


def test_pin_inside_a_toml_string():
    text = f'dependencies = [\n  "coreforge @ git+https://github.com/cesarcastrocuba/coreforge@{SHA}", # v0.7.0\n]\n'
    pins = find_pins("pyproject.toml", text)
    assert [(p.ref, p.tag, p.exact) for p in pins] == [(SHA, "v0.7.0", True)]
    assert check_pins(pins).ok


LS_REMOTE = "\n".join(
    [
        "1" * 40 + "\trefs/tags/v0.1.0",
        "2" * 40 + "\trefs/tags/v0.10.0",
        "3" * 40 + "\trefs/tags/v0.10.0^{}",
        "4" * 40 + "\trefs/tags/v0.9.0",
        "5" * 40 + "\trefs/tags/v1.0.0-rc.1",
        "6" * 40 + "\trefs/tags/toolkit-v2.0.0",
    ]
)


def test_tags():
    def runner(argv):
        return LS_REMOTE

    assert latest_tag("url", runner=runner) == ("v0.10.0", "3" * 40)
    assert latest_tag("url", prefix="toolkit-v", runner=runner) == ("toolkit-v2.0.0", "6" * 40)
    assert resolve_tag("url", "v0.9.0", runner=runner) == "4" * 40
