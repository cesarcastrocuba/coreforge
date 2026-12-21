"""coreforge.quartosite: one section gives a menu and its sidebar section (CF-DEC-017)."""

from __future__ import annotations

import json

from coreforge import quartosite as qs

GET_STARTED = qs.Section(
    "Get started",
    "rocket-takeoff",
    (
        qs.Group("", (qs.Link("getting-started.md", "Overview", "signpost"),)),
        qs.Group("First steps", (qs.Link("install.md", "Install", "download"), qs.Link("quick.md", "Quickstart"))),
    ),
)


def test_a_menu_and_its_sidebar_list_the_same_pages_in_the_same_order():
    menu = qs.menu(GET_STARTED)
    assert menu["menu"] == [
        {"text": "Overview", "href": "getting-started.md", "icon": "signpost"},
        {"text": "---"},
        {"text": "First steps"},
        {"text": "Install", "href": "install.md", "icon": "download"},
        {"text": "Quickstart", "href": "quick.md"},
    ]
    side = qs.sidebar(GET_STARTED)
    assert side == {
        "section": "Get started",
        "contents": [
            {"href": "getting-started.md", "text": "Overview"},
            {
                "section": "First steps",
                "contents": [{"href": "install.md", "text": "Install"}, {"href": "quick.md", "text": "Quickstart"}],
            },
        ],
    }
    hrefs = [i["href"] for i in menu["menu"] if "href" in i]
    flat = [side["contents"][0]["href"]] + [i["href"] for i in side["contents"][1]["contents"]]
    assert hrefs == flat


def test_a_link_with_children_is_a_sidebar_section_and_a_plain_menu_link():
    section = qs.Section(
        "Examples",
        "collection",
        (
            qs.Group(
                "", (qs.Link("samples/index.qmd", "Samples", "images", ({"section": "Core", "contents": ["a.qmd"]},)),)
            ),
        ),
    )
    assert qs.menu(section)["menu"] == [{"text": "Samples", "href": "samples/index.qmd", "icon": "images"}]
    assert qs.sidebar(section)["contents"] == [
        {"section": "Samples", "contents": [{"section": "Core", "contents": ["a.qmd"]}], "href": "samples/index.qmd"}
    ]


def test_project_has_the_four_groups_and_leaves_out_a_missing_page():
    section = qs.project_section(lambda p: None if p == "onboarding.md" else p)
    menu = qs.menu(section)["menu"]
    headings = [i["text"] for i in menu if set(i) == {"text"} and i["text"] != "---"]
    assert headings == ["Status", "Changes", "Contribute", "Policies"]
    texts = [i["text"] for i in menu if "href" in i]
    assert texts == [
        "Status",
        "Roadmap",
        "Releases",
        "Changelog",
        "Decisions",
        "Contributing",
        "Architecture",
        "Codebase guide",
        "Security",
        "Licences",
    ]


def test_the_config_puts_menus_then_extras_in_the_bar_and_is_yaml():
    site = qs.Site(
        "Forge",
        url="https://x.example/forge/",
        description="A forge.",
        favicon="_theme/favicon.svg",
        social_image="_theme/og.png",
        footer="<b>Forge</b>",
        post_render=("forge site chrome",),
    )
    config = qs.quarto_config(
        site,
        [GET_STARTED, qs.project_section()],
        html={"css": ["a.css"]},
        after=[{"text": "Source", "href": "https://github.com/o/forge"}],
        resources=["x/**"],
    )
    right = config["website"]["navbar"]["right"]
    assert [i["text"] for i in right] == ["Get started", "Project", "Source"]
    assert [s["section"] for s in config["website"]["sidebar"]["contents"]] == ["Get started", "Project"]
    assert config["format"]["html"]["css"] == ["a.css"] and config["format"]["html"]["toc"] is True
    assert config["project"]["post-render"] == ["forge site chrome"]
    assert config["website"]["open-graph"]["image-alt"] == "Forge: A forge."
    assert json.loads(qs.to_yaml(config)) == config


def test_a_section_may_give_its_own_sidebar():
    section = qs.Section(
        "Guides",
        "book",
        (qs.Group("", (qs.Link("guides/index.qmd", "All guides"),)),),
        sidebar_contents=("guides/index.qmd", {"section": "Writing", "contents": ["a.md"]}),
    )
    assert qs.sidebar(section)["contents"] == ["guides/index.qmd", {"section": "Writing", "contents": ["a.md"]}]
