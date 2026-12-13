import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from notewise.domain.errors import AppError, ErrorCode
from notewise.domain.models import Segment
from notewise.domain.subtitle_parsing import parse_json3, parse_subtitles


def texts(segments):
    return [segment.text for segment in segments]


def test_srt_cues_keep_times_and_join_lines():
    srt = (
        "﻿1\r\n00:00:01,500 --> 00:00:03,000\r\n<i>Hello</i>\r\nworld\r\n\r\n"
        "2\r\n01:00:00,000 --> 01:00:02,250\r\n{\\an8}Bye\r\n"
    )
    assert parse_subtitles(srt) == (
        Segment(1.5, 1.5, "Hello world"),
        Segment(3600.0, 2.25, "Bye"),
    )


def test_srt_without_blank_separators_drops_cue_numbers():
    srt = "1\n00:00:01,000 --> 00:00:02,000\nA\n2\n00:00:02,000 --> 00:00:03,000\nB\n"
    assert texts(parse_subtitles(srt)) == ["A", "B"]


def test_tags_are_stripped_before_entities_are_decoded():
    srt = (
        "1\n00:00:01,000 --> 00:00:02,000\n"
        "<b>if a &lt; b and c &gt; d</b> use List&lt;String&gt; or List<String>\n"
    )
    assert texts(parse_subtitles(srt)) == [
        "if a < b and c > d use List<String> or List<String>"
    ]


def test_vtt_skips_headers_notes_and_cue_settings():
    vtt = (
        "WEBVTT\nKind: captions\n\nSTYLE\n::cue { color: red }\n\nNOTE hidden\n\n"
        "intro\n00:01.000 --> 00:02.000 align:start position:0%\n<v Ann>Hi&nbsp;there\n"
    )
    assert parse_subtitles(vtt) == (Segment(1.0, 1.0, "Hi there"),)


def test_rolling_automatic_captions_are_not_repeated():
    vtt = (
        "WEBVTT\n\n"
        "00:00:00.000 --> 00:00:02.000\n \nhello<00:00:00.500><c> world</c>\n\n"
        "00:00:02.000 --> 00:00:02.010\nhello world\n \n\n"
        "00:00:02.010 --> 00:00:04.000\nhello world\nnext<00:00:03.000><c> line</c>\n\n"
        "00:00:04.000 --> 00:00:04.010\nnext line\n \n\n"
        "00:00:04.010 --> 00:00:06.000\nnext line\nnext<00:00:05.000><c> line</c>\n"
    )
    assert texts(parse_subtitles(vtt)) == ["hello world", "next line", "next line"]


def test_manual_captions_keep_genuine_repeats():
    vtt = "WEBVTT\n\n00:01.000 --> 00:02.000\nNo\n\n00:02.000 --> 00:03.000\nNo\n"
    assert texts(parse_subtitles(vtt)) == ["No", "No"]


def test_plain_text_is_one_untimed_segment_per_line():
    assert parse_subtitles("First  line\n\nList<b> &amp; more\n") == (
        Segment(0.0, 0.0, "First line"),
        Segment(0.0, 0.0, "List<b> & more"),
    )


@pytest.mark.parametrize(
    "text",
    ["", "  \n \n", "WEBVTT\n\n", "1\n00:00:01,000 --> 00:00:02,000\n<i></i>\n"],
)
def test_input_without_speech_is_rejected(text):
    with pytest.raises(AppError) as caught:
        parse_subtitles(text)
    assert caught.value.code is ErrorCode.INVALID_INPUT


def test_oversized_character_reference_is_rejected():
    with pytest.raises(AppError):
        parse_subtitles("&#" + "9" * 5000 + ";")


def test_json3_events_become_segments():
    payload = json.dumps(
        {
            "events": [
                {"tStartMs": 0, "wWinId": 1},
                {
                    "tStartMs": 1200,
                    "dDurationMs": 800,
                    "segs": [{"utf8": "a &lt; b"}, {"utf8": " now"}],
                },
                {"tStartMs": 2000, "aAppend": 1, "segs": [{"utf8": "\n"}]},
                {"segs": [{"utf8": "\ud800end"}]},
                "junk",
            ]
        }
    )
    assert parse_json3(payload) == (
        Segment(1.2, 0.8, "a < b now"),
        Segment(0.0, 0.0, "?end"),
    )


@pytest.mark.parametrize(
    "payload",
    [
        "",
        "not json",
        "[]",
        '{"events": 3}',
        '{"events": []}',
        "[" * 100_000,
        '{"events": [{"tStartMs": 1' + "0" * 400 + ', "segs": [{"utf8": "x"}]}]}',
    ],
)
def test_unusable_json3_is_rejected(payload):
    with pytest.raises(AppError) as caught:
        parse_json3(payload)
    assert caught.value.code is ErrorCode.INVALID_INPUT


@given(st.text())
def test_parsers_only_ever_raise_app_errors(text):
    for parse in (parse_subtitles, parse_json3):
        code = ErrorCode.INVALID_INPUT
        segments: tuple[Segment, ...] = ()
        try:
            segments = parse(text)
        except AppError as error:
            code = error.code
        assert code is ErrorCode.INVALID_INPUT
        assert all(segment.text for segment in segments)
