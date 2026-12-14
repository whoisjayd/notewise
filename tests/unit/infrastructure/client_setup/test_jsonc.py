import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from notewise.infrastructure.client_setup import jsonc


SETTINGS = """// Zed settings
{
  "theme": "dark", // keep
  "context_servers": {
    /* mine */
    "other": { "command": "x", "args": ["//not a comment", "a,]"] },
  },
}
"""


def test_insert_keeps_comments_and_trailing_commas():
    result = jsonc.insert(SETTINGS, ("context_servers",), "notewise", {"command": "n"})

    assert jsonc.parse(result)["context_servers"]["notewise"] == {"command": "n"}
    for line in SETTINGS.splitlines():
        assert line in result


def test_insert_then_remove_restores_the_text():
    added = jsonc.insert(SETTINGS, ("context_servers",), "notewise", {"command": "n"})

    assert jsonc.remove(added, ("context_servers",), "notewise") == SETTINGS


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize(
    "text", ["", "{}", "{\n}\n", '{"a": 1}', '{\n    "a": {}\n}\n', '{"m": {"z": 1}}']
)
def test_insert_into_any_shape(text, newline):
    text = text.replace("\n", newline)

    result = jsonc.insert(text, ("m", "s"), "notewise", [1])

    assert jsonc.parse(result)["m"]["s"]["notewise"] == [1]
    assert result.count("\r\n") == (result.count("\n") if newline == "\r\n" else 0) or (
        "\n" not in text
    )


@pytest.mark.parametrize(
    "text",
    [
        '{"s": {"notewise": 1}}',
        '{"s": {"a": 1, "notewise": 2}}',
        '{"s": {"notewise": 1, "a": 2}}',
        '{\n  "s": {\n    "a": 1,\n    "notewise": 2\n  }\n}\n',
        '{"s": {"a": 1, /* c */ "notewise": 2,},}',
    ],
)
def test_remove_from_any_position(text):
    expected = jsonc.parse(text)
    del expected["s"]["notewise"]

    assert jsonc.parse(jsonc.remove(text, ("s",), "notewise")) == expected


@pytest.mark.parametrize("text", ['{"s": {"a": 1}}', "{}"])
def test_remove_what_is_not_there(text):
    assert jsonc.remove(text, ("s",), "notewise") == text


@pytest.mark.parametrize("text", ["[1]", '{"s": []}', "{ nope }"])
def test_refuses_what_it_cannot_edit(text):
    with pytest.raises(ValueError):  # noqa: PT011
        jsonc.insert(text, ("s",), "notewise", 1)


json_values = st.recursive(
    st.none() | st.booleans() | st.integers() | st.text(),
    lambda inner: st.lists(inner) | st.dictionaries(st.text(), inner),
    max_leaves=10,
)


@given(st.dictionaries(st.text(), json_values), st.sampled_from([None, 2, "\t"]))
def test_insert_and_remove_change_only_the_member(document, indent):
    document.pop("servers", None)
    text = json.dumps(document, indent=indent)

    added = jsonc.insert(text, ("servers",), "notewise", {"a": "b"})

    assert jsonc.parse(added) == document | {"servers": {"notewise": {"a": "b"}}}
    removed = jsonc.remove(added, ("servers",), "notewise")
    assert jsonc.parse(removed) == document | {"servers": {}}
