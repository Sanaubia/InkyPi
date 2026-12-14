from unittest.mock import Mock, patch

from plugins.yle_teletext.yle_teletext import YleTeletext, get_page_102_lines


def page(subpages):
    return {"teletext": {"page": {"subpage": subpages}}}


def test_page_102_selects_numbered_text_lines_across_subpages():
    data = page([
        {"content": [
            {"type": "image", "line": [{"number": "5", "Text": " 999 Image"}]},
            {"type": "text", "line": [
                {"number": "1"},
                {"number": "5", "Text": " 103 First"},
                {"number": "21", "Text": " 112 Last"},
                {"number": "22"},
                {"number": "23", "Text": " 130 Navigation"},
            ]},
        ]},
        {"content": {"type": "text", "line": [
            {"number": "0", "Text": " 998 Before"},
            {"number": "2", "Text": " 104 Second"},
        ]}},
    ])

    assert [line.get("Text") for line in get_page_102_lines(data)] == [
        None, " 103 First", " 112 Last", None, " 104 Second"
    ]


def test_rotation_includes_page_102_headlines_without_duplicates():
    first_page = page({"content": {"line": [
        {"number": "1", "Text": " 103 First"},
        {"number": "2", "Text": " 104 Second"},
    ]}})
    second_page = page({"content": [
        {"type": "text", "line": [
            {"number": "5", "Text": " 104 Second"},
            {"number": "21", "Text": " 112 Additional"},
            {"number": "23", "Text": " 130 Navigation"},
        ]},
    ]})
    config = Mock()
    config.load_env_key.return_value = "configured"
    settings = {}

    with patch("plugins.yle_teletext.yle_teletext.fetch_page", side_effect=lambda p, *_: {
        "100": first_page, "102": second_page,
    }[p]) as fetch_page, patch(
        "plugins.yle_teletext.yle_teletext.fetch_image",
        side_effect=lambda image_id, *_: image_id,
    ):
        plugin = YleTeletext.__new__(YleTeletext)
        assert [plugin.generate_image(settings, config) for _ in range(4)] == [
            "103", "104", "112", "103"
        ]
        assert [call.args[0] for call in fetch_page.call_args_list] == [
            "100", "102", "100", "102", "100", "102", "100", "102"
        ]
